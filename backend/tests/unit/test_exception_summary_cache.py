from concurrent.futures import ThreadPoolExecutor

import pytest

from app.pipeline.exceptions.workflow_database import (
    ExceptionWorkflowDatabase,
)

from app.pipeline.exceptions.workflow_queries import (
    ExceptionWorkflowQueries,
)


@pytest.fixture
def database(tmp_path):
    return ExceptionWorkflowDatabase(
        path=tmp_path / "summary_cache.sqlite3"
    )


def publish(database, run_id, case_id=None):

    with database.transaction(write=True) as db:

        db.execute("""
            INSERT INTO exception_runs
            VALUES (?, ?, ?, ?)
        """, (
            run_id,
            "a" * 64,
            '{"publication": {}, "summary": {}}',
            "2026-11-28T00:00:00Z",
        ))

        if case_id is None:
            return

        db.execute("""
            INSERT INTO exception_cases (
                exception_id, group_id, source,
                signal, sku, region, priority,
                status, owner, version,
                first_seen_at, last_seen_at,
                first_run_id, latest_run_id,
                observation_count,
                recurrence_pending, updated_at
            )
            VALUES (
                ?, ?, 'lifecycle',
                'master_data_conflict',
                'SKU-001', 'India', 'high',
                'open', NULL, 1,
                '2026-11-28', '2026-11-28',
                ?, ?, 1, 0, '2026-11-28'
            )
        """, (
            case_id,
            "group-001",
            run_id,
            run_id,
        ))

        db.execute("""
            INSERT INTO exception_events (
                exception_id, event_type, actor,
                new_status, case_version,
                run_id, details_json, created_at
            )
            VALUES (
                ?, 'created', 'system:collector',
                'open', 1, ?, '{}', '2026-11-28'
            )
        """, (case_id, run_id))


def mutate(database, case_id, status, recurrence=0):

    with database.transaction(write=True) as db:

        db.execute("""
            UPDATE exception_cases
            SET status = ?,
                recurrence_pending = ?,
                version = version + 1
            WHERE exception_id = ?
        """, (status, recurrence, case_id))

        db.execute("""
            INSERT INTO exception_events (
                exception_id, event_type, actor,
                new_status, case_version,
                details_json, created_at
            )
            SELECT exception_id, 'status_changed',
                   'test-planner', status, version,
                   '{}', '2026-11-28'
            FROM exception_cases
            WHERE exception_id = ?
        """, (case_id,))


def test_exception_cache_empty_database(database):

    queries = ExceptionWorkflowQueries(database)

    result = queries.summary()

    assert result["total_cases"] == 0
    assert result["publication_available"] is False
    assert queries.summary() == result


def test_exception_cache_publication_invalidation(database):

    queries = ExceptionWorkflowQueries(database)

    assert queries.summary()["total_cases"] == 0

    publish(database, "run-001", "case-001")

    result = queries.summary()

    assert result["total_cases"] == 1
    assert result["active_high"] == 1
    assert result["publication_available"] is True


def test_exception_cache_empty_publication_invalidation(database):

    queries = ExceptionWorkflowQueries(database)

    publish(database, "run-001", "case-001")

    assert queries.summary()["latest_publication_cases"] == 1

    publish(database, "run-002")

    result = queries.summary()

    assert result["latest_publication_id"] == "run-002"
    assert result["latest_publication_cases"] == 0
    assert result["historical_only_cases"] == 1


def test_exception_cache_status_invalidation(database):

    publish(database, "run-001", "case-001")

    queries = ExceptionWorkflowQueries(database)

    assert queries.summary()["active_high"] == 1

    mutate(database, "case-001", "resolved")

    result = queries.summary()

    assert result["active_high"] == 0
    assert result["active_cases"] == 0
    assert result["status_counts"]["resolved"] == 1


def test_exception_cache_recurrence_invalidation(database):

    publish(database, "run-001", "case-001")

    queries = ExceptionWorkflowQueries(database)

    mutate(database, "case-001", "resolved")

    assert queries.summary()["recurrence_pending"] == 0

    mutate(database, "case-001", "resolved", recurrence=1)

    assert queries.summary()["recurrence_pending"] == 1


def test_exception_cache_rollback(database):

    publish(database, "run-001", "case-001")

    queries = ExceptionWorkflowQueries(database)

    before = queries.summary()

    with pytest.raises(RuntimeError):

        with database.transaction(write=True) as db:

            db.execute("""
                UPDATE exception_cases
                SET status = 'resolved'
            """)

            raise RuntimeError("Rollback test")

    assert queries.summary() == before


def test_exception_cache_defensive_copy(database):

    publish(database, "run-001", "case-001")

    queries = ExceptionWorkflowQueries(database)

    before = queries.summary()
    modified = queries.summary()

    modified["total_cases"] = -999
    modified["status_counts"]["open"] = -999
    modified["source_counts"].clear()

    assert queries.summary() == before


def test_exception_cache_separate_instances(database):

    publish(database, "run-001", "case-001")

    first = ExceptionWorkflowQueries(database)

    second = ExceptionWorkflowQueries(
        ExceptionWorkflowDatabase(path=database.path)
    )

    assert first.summary() == second.summary()

    mutate(second.database, "case-001", "resolved")

    assert first.summary()["active_cases"] == 0
    assert first.summary() == second.summary()


def test_exception_cache_concurrent_readers(database):

    publish(database, "run-001", "case-001")

    queries = ExceptionWorkflowQueries(database)

    expected = queries.summary()

    with ThreadPoolExecutor(max_workers=8) as executor:

        results = list(executor.map(
            lambda _: queries.summary(),
            range(100),
        ))

    assert all(
        result == expected for result in results
    )

