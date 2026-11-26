
import json
import re

from app.pipeline.forecasting.model_store import (
    ModelStore,
)

from app.pipeline.anomalies.contracts import (
    safe_path,
    verify_fingerprint,
)


class FrozenModelRegistry:

    VERSION = 1

    @classmethod
    def persist(
        cls,
        store,
        engine,
        forecast_run_id,
    ):

        if not engine.fitted:
            raise RuntimeError(
                "Fitted ML engine required"
            )

        model_root = store.resolve(
            "models"
        )

        model_root.mkdir(
            parents=True,
            exist_ok=True,
        )

        package = ModelStore(
            model_root
        ).save(engine)

        model_id = package["run_id"]

        names = [
            "manifest.json",
            *package["artifacts"].keys(),
        ]

        registered = []

        for name in names:

            relative = (
                f"models/{model_id}/{name}"
            )

            path = store.resolve(
                relative
            )

            store.register(
                relative,
                path,
            )

            registered.append(
                relative
            )

        registry = {
            "format_version":
                cls.VERSION,

            "forecast_run_id":
                forecast_run_id,

            "model_run_id":
                model_id,

            "training_cutoff":
                package["training_cutoff"],

            "lightgbm_version":
                package["lightgbm_version"],

            "models": [
                "lightgbm_tweedie",
                "lightgbm_hurdle",
                "coldstart",
            ],

            "model_artifacts":
                sorted(registered),

            "production_ready":
                False,
        }

        store.write_json(
            "models/registry.json",
            registry,
        )

        return registry

    @staticmethod
    def verified_path(
        root,
        manifest,
        name,
    ):

        metadata = manifest.get(
            "artifacts", {}
        ).get(name)

        if metadata is None:
            raise ValueError(
                f"Missing registered artifact: {name}"
            )

        path = safe_path(
            root,
            metadata["path"],
        )

        verify_fingerprint(
            path,
            metadata,
        )

        return path

    @classmethod
    def restore(
        cls,
        root,
        manifest,
    ):

        registry_path = cls.verified_path(
            root,
            manifest,
            "models/registry.json",
        )

        registry = json.loads(
            registry_path.read_text(
                encoding="utf-8"
            )
        )

        if (
            registry["format_version"]
            != cls.VERSION
        ):

            raise ValueError(
                "Unsupported model registry version"
            )

        if (
            registry["forecast_run_id"]
            != manifest["run_id"]
        ):

            raise ValueError(
                "Forecast-model lineage mismatch"
            )

        model_id = registry["model_run_id"]

        if not re.fullmatch(
            r"[a-f0-9]{32}",
            model_id,
        ):

            raise ValueError(
                "Invalid model package identifier"
            )

        package_name = (
            f"models/{model_id}/manifest.json"
        )

        package_path = cls.verified_path(
            root,
            manifest,
            package_name,
        )

        package = json.loads(
            package_path.read_text(
                encoding="utf-8"
            )
        )

        expected = {
            package_name,

            *{
                f"models/{model_id}/{name}"

                for name in package[
                    "artifacts"
                ]
            },
        }

        if expected != set(
            registry["model_artifacts"]
        ):

            raise ValueError(
                "Model artifact inventory mismatch"
            )

        for name in expected:

            path = cls.verified_path(
                root,
                manifest,
                name,
            )

            if (
                path.resolve().parent
                != package_path.resolve().parent
            ):

                raise ValueError(
                    "Model artifact directory mismatch"
                )

        model_root = (
            package_path.parent.parent
        )

        engine = ModelStore(
            model_root
        ).load(model_id)

        if str(
            engine.training_cutoff.date()
        ) != registry["training_cutoff"]:

            raise ValueError(
                "Model cutoff mismatch"
            )

        # Recheck package integrity after loading.
        for name in expected:

            cls.verified_path(
                root,
                manifest,
                name,
            )

        return engine, registry
