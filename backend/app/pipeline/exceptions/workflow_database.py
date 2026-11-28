import sqlite3

from contextlib import contextmanager
from pathlib import Path

from app.core.config import settings


SCHEMA_VERSION = 1


SCHEMA = """
CREATE TABLE IF NOT EXISTS exception_runs (

    run_id TEXT PRIMARY KEY,

    payload_sha256 TEXT NOT NULL,

    metadata_json TEXT NOT NULL,

    created_at TEXT NOT NULL
);


CREATE TABLE IF NOT EXISTS exception_cases (

    exception_id TEXT PRIMARY KEY,

    group_id TEXT NOT NULL,

    source TEXT NOT NULL,

    signal TEXT NOT NULL,

    sku TEXT,

    region TEXT,

    priority TEXT NOT NULL,

    status TEXT NOT NULL
        CHECK (
            status IN (
                'open',
                'acknowledged',
                'investigating',
                'resolved'
            )
        ),

    owner TEXT,

    version INTEGER NOT NULL
        CHECK (version >= 1),

    first_seen_at TEXT NOT NULL,

    last_seen_at TEXT NOT NULL,

    first_run_id TEXT NOT NULL,

    latest_run_id TEXT NOT NULL,

    observation_count INTEGER NOT NULL
        CHECK (observation_count >= 1),

    recurrence_pending INTEGER NOT NULL
        DEFAULT 0
        CHECK (recurrence_pending IN (0, 1)),

    updated_at TEXT NOT NULL,

    FOREIGN KEY (first_run_id)
        REFERENCES exception_runs(run_id),

    FOREIGN KEY (latest_run_id)
        REFERENCES exception_runs(run_id)
);


CREATE TABLE IF NOT EXISTS exception_observations (

    run_id TEXT NOT NULL,

    exception_id TEXT NOT NULL,

    evidence_sha256 TEXT NOT NULL,

    payload_json TEXT NOT NULL,

    observed_at TEXT NOT NULL,

    PRIMARY KEY (
        run_id,
        exception_id
    ),

    FOREIGN KEY (run_id)
        REFERENCES exception_runs(run_id),

    FOREIGN KEY (exception_id)
        REFERENCES exception_cases(exception_id)
);


CREATE TABLE IF NOT EXISTS exception_events (

    event_id INTEGER PRIMARY KEY AUTOINCREMENT,

    exception_id TEXT NOT NULL,

    event_type TEXT NOT NULL,

    actor TEXT NOT NULL,

    previous_status TEXT,

    new_status TEXT,

    case_version INTEGER NOT NULL,

    run_id TEXT,

    details_json TEXT NOT NULL,

    created_at TEXT NOT NULL,

    FOREIGN KEY (exception_id)
        REFERENCES exception_cases(exception_id),

    FOREIGN KEY (run_id)
        REFERENCES exception_runs(run_id)
);


CREATE TABLE IF NOT EXISTS exception_notes (

    note_id INTEGER PRIMARY KEY AUTOINCREMENT,

    exception_id TEXT NOT NULL,

    actor TEXT NOT NULL,

    text TEXT NOT NULL,

    case_version INTEGER NOT NULL,

    created_at TEXT NOT NULL,

    FOREIGN KEY (exception_id)
        REFERENCES exception_cases(exception_id)
);


CREATE INDEX IF NOT EXISTS idx_cases_status
ON exception_cases(status, priority);


CREATE INDEX IF NOT EXISTS idx_cases_source
ON exception_cases(source);

CREATE INDEX IF NOT EXISTS idx_cases_priority_id
ON exception_cases(priority, exception_id);

CREATE INDEX IF NOT EXISTS idx_cases_rank_id
ON exception_cases((CASE priority WHEN 'critical' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END), exception_id);

CREATE INDEX IF NOT EXISTS idx_cases_source_rank_id
ON exception_cases(source, (CASE priority WHEN 'critical' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END), exception_id);


CREATE INDEX IF NOT EXISTS idx_cases_series
ON exception_cases(sku, region);


CREATE INDEX IF NOT EXISTS idx_cases_group
ON exception_cases(group_id);


CREATE INDEX IF NOT EXISTS idx_observations_case
ON exception_observations(exception_id);


CREATE INDEX IF NOT EXISTS idx_events_case
ON exception_events(exception_id, event_id);


CREATE INDEX IF NOT EXISTS idx_notes_case
ON exception_notes(exception_id, note_id);


CREATE TRIGGER IF NOT EXISTS immutable_runs_update
BEFORE UPDATE ON exception_runs
BEGIN
    SELECT RAISE(ABORT, 'Immutable exception run');
END;


CREATE TRIGGER IF NOT EXISTS immutable_runs_delete
BEFORE DELETE ON exception_runs
BEGIN
    SELECT RAISE(ABORT, 'Immutable exception run');
END;


CREATE TRIGGER IF NOT EXISTS immutable_observations_update
BEFORE UPDATE ON exception_observations
BEGIN
    SELECT RAISE(ABORT, 'Immutable observation');
END;


CREATE TRIGGER IF NOT EXISTS immutable_observations_delete
BEFORE DELETE ON exception_observations
BEGIN
    SELECT RAISE(ABORT, 'Immutable observation');
END;


CREATE TRIGGER IF NOT EXISTS immutable_events_update
BEFORE UPDATE ON exception_events
BEGIN
    SELECT RAISE(ABORT, 'Immutable audit event');
END;


CREATE TRIGGER IF NOT EXISTS immutable_events_delete
BEFORE DELETE ON exception_events
BEGIN
    SELECT RAISE(ABORT, 'Immutable audit event');
END;


CREATE TRIGGER IF NOT EXISTS immutable_notes_update
BEFORE UPDATE ON exception_notes
BEGIN
    SELECT RAISE(ABORT, 'Immutable planner note');
END;


CREATE TRIGGER IF NOT EXISTS immutable_notes_delete
BEFORE DELETE ON exception_notes
BEGIN
    SELECT RAISE(ABORT, 'Immutable planner note');
END;
"""


class ExceptionWorkflowDatabase:

    def __init__(
        self,
        path=None,
        busy_timeout_ms=10000,
    ):

        self.path = Path(

            path

            or settings.OUTPUT_DIR

            / "exceptions"

            / "exception_workflow.sqlite3"
        )

        self.busy_timeout_ms = int(
            busy_timeout_ms
        )

        if self.busy_timeout_ms < 1:

            raise ValueError(
                "Invalid database timeout"
            )

        self.path.parent.mkdir(

            parents=True,

            exist_ok=True,
        )

        self.initialize()

    def connect(self):

        connection = sqlite3.connect(

            self.path,

            timeout=(
                self.busy_timeout_ms / 1000
            ),

            isolation_level=None,
        )

        connection.row_factory = sqlite3.Row

        connection.execute(
            "PRAGMA foreign_keys = ON"
        )

        connection.execute(

            f"PRAGMA busy_timeout = "
            f"{self.busy_timeout_ms}"
        )

        return connection

    def initialize(self):

        connection = self.connect()

        try:

            version = connection.execute(

                "PRAGMA user_version"

            ).fetchone()[0]

            if version not in (
                0,
                SCHEMA_VERSION,
            ):

                raise RuntimeError(

                    f"Unsupported exception workflow "

                    f"schema version: {version}"
                )

            connection.execute(
                "PRAGMA journal_mode = WAL"
            )

            connection.executescript(

                "BEGIN IMMEDIATE;\n"

                + SCHEMA

                + f"\nPRAGMA user_version = "
                  f"{SCHEMA_VERSION};\n"

                + "COMMIT;"
            )

        except BaseException:

            if connection.in_transaction:

                connection.rollback()

            raise

        finally:

            connection.close()

    @contextmanager
    def transaction(self, write=False):

        connection = self.connect()

        try:

            connection.execute(

                "BEGIN IMMEDIATE"

                if write

                else "BEGIN"
            )

            yield connection

            connection.commit()

        except BaseException:

            if connection.in_transaction:

                connection.rollback()

            raise

        finally:

            connection.close()
