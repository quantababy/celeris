
import json
import re
import shutil

from pathlib import Path
from uuid import uuid4

import lightgbm as lgb
import numpy as np

from app.core.config import settings

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.ingestion.runner import (
    atomic_write_json,
)

from app.pipeline.forecasting.contracts import (
    month_start,
)

from app.pipeline.forecasting.training import (
    MLForecastEngine,
)

from app.pipeline.forecasting.preprocessing import (
    FeaturePreprocessor,
)


class ModelStore:

    def __init__(self, root=None):

        self.root = Path(
            root or settings.MODELS_DIR
        ).resolve()

    @staticmethod
    def save_booster(model, path):

        if model is None:
            return None

        booster = (
            model.booster_
            if hasattr(model, "booster_")
            else model
        )

        booster.save_model(
            str(path)
        )

        return fingerprint_file(path)

    def save(self, engine):

        if not engine.fitted:

            raise RuntimeError(
                "Cannot save an unfitted model"
            )

        run_id = uuid4().hex

        self.root.mkdir(
            parents=True,
            exist_ok=True,
        )

        staging = (
            self.root / f".{run_id}.tmp"
        )

        final = self.root / run_id

        staging.mkdir(
            exist_ok=False
        )

        try:

            models = {
                "tweedie.txt":
                    engine.tweedie.model,

                "hurdle_classifier.txt":
                    engine.hurdle.classifier,

                "hurdle_regressor.txt":
                    engine.hurdle.regressor,
            }

            fingerprints = {}

            for name, model in models.items():

                metadata = self.save_booster(
                    model,
                    staging / name,
                )

                if metadata is not None:

                    fingerprints[name] = metadata

            manifest = {
                "format_version": 1,

                "run_id": run_id,

                "lightgbm_version":
                    lgb.__version__,

                "numpy_version":
                    np.__version__,

                "config": engine.config,

                "training_cutoff": str(
                    engine.training_cutoff.date()
                ),

                "summary": engine.summary,

                "preprocessing":
                    engine.preprocessor.export(),

                "constants": {
                    "tweedie":
                        engine.tweedie.constant,

                    "hurdle_probability":
                        engine.hurdle
                        .constant_probability,

                    "hurdle_size":
                        engine.hurdle
                        .constant_size,
                },

                "artifacts": fingerprints,

                # This package is experimental.
                "production_ready": False,
            }

            atomic_write_json(
                staging / "manifest.json",
                manifest,
            )

            staging.rename(final)

            return manifest

        except Exception:

            shutil.rmtree(
                staging,
                ignore_errors=True,
            )

            raise

    def load(self, run_id):

        if not re.fullmatch(
            r"[a-f0-9]{32}",
            run_id,
        ):

            raise ValueError(
                "Invalid model run identifier"
            )

        directory = (
            self.root / run_id
        ).resolve()

        if directory.parent != self.root:

            raise ValueError(
                "Unsafe model directory"
            )

        manifest = json.loads(
            (
                directory
                / "manifest.json"
            ).read_text(
                encoding="utf-8"
            )
        )

        if (
            manifest["format_version"] != 1
            or manifest["run_id"] != run_id
        ):

            raise ValueError(
                "Invalid model manifest"
            )

        if manifest["lightgbm_version"] != (
            lgb.__version__
        ):

            raise ValueError(
                "LightGBM version mismatch"
            )

        artifacts = manifest[
            "artifacts"
        ]

        expected_names = {
            "tweedie.txt",
            "hurdle_classifier.txt",
            "hurdle_regressor.txt",
        }

        if not set(artifacts).issubset(
            expected_names
        ):

            raise ValueError(
                "Unexpected model artifacts"
            )

        constants = manifest["constants"]

        def restore_model(name, constant):

            exists = name in artifacts

            if constant is not None:

                value = float(constant)

                if (
                    not np.isfinite(value)
                    or value < 0
                    or exists
                ):

                    raise ValueError(
                        "Invalid constant model state"
                    )

                return None

            if not exists:

                raise ValueError(
                    f"Missing model artifact: {name}"
                )

            path = (
                directory / name
            ).resolve()

            if path.parent != directory:

                raise ValueError(
                    "Unsafe model path"
                )

            actual = fingerprint_file(path)

            expected = artifacts[name]

            if (
                actual["sha256"]
                != expected["sha256"]

                or actual["size_bytes"]
                != expected["size_bytes"]
            ):

                raise ValueError(
                    f"Model checksum mismatch: {name}"
                )

            return lgb.Booster(
                model_file=str(path)
            )

        engine = MLForecastEngine(
            config=manifest["config"]
        )

        engine.preprocessor = (
            FeaturePreprocessor.restore(
                manifest["preprocessing"]
            )
        )

        count = len(
            engine.preprocessor.columns
        )

        engine.tweedie.constant = (
            constants["tweedie"]
        )

        engine.tweedie.model = restore_model(
            "tweedie.txt",
            constants["tweedie"],
        )

        engine.tweedie.n_features = count
        engine.tweedie.fitted = True

        engine.hurdle.constant_probability = (
            constants["hurdle_probability"]
        )

        engine.hurdle.constant_size = (
            constants["hurdle_size"]
        )

        if (
            engine.hurdle.constant_probability
            is not None

            and not 0 <= float(
                engine.hurdle.constant_probability
            ) <= 1
        ):

            raise ValueError(
                "Invalid constant probability"
            )

        engine.hurdle.classifier = (
            restore_model(
                "hurdle_classifier.txt",

                constants[
                    "hurdle_probability"
                ],
            )
        )

        engine.hurdle.regressor = (
            restore_model(
                "hurdle_regressor.txt",

                constants["hurdle_size"],
            )
        )

        engine.hurdle.n_features = count
        engine.hurdle.fitted = True

        for model in (
            engine.tweedie.model,
            engine.hurdle.classifier,
            engine.hurdle.regressor,
        ):

            if (
                model is not None
                and model.num_feature() != count
            ):

                raise ValueError(
                    "Stored model schema mismatch"
                )

        engine.training_cutoff = month_start(
            manifest["training_cutoff"]
        )

        engine.summary = manifest["summary"]

        engine.fitted = True

        return engine
