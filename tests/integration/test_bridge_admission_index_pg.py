"""PostgreSQL migration and ORM parity for historical Bridge admission lookups."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

import pytest
from alembic import command
from sqlalchemy import event, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.schema import CreateIndex, DropIndex

from lychd.db.models import Run, Session
from lychd.domain.cortex.ledger import DbRunLedger
from tests.integration import test_archive_migrations_pg as migrations

if TYPE_CHECKING:
    from sqlalchemy.engine import Connection

pytestmark = [pytest.mark.integration, pytest.mark.container]
pg_url = migrations.pg_url
_INDEX = "ix_run_bridge_request_suffix"


async def _seed_history(url: str) -> None:
    engine = create_async_engine(url)
    try:
        async with async_sessionmaker(engine).begin() as session:
            owner = Session(channel="bridge", sigil_name="magus")
            session.add(owner)
            await session.flush()
            canonical, alias = str(owner.id), owner.id.hex.upper()
            duplicate = uuid4()
            admissions = [(canonical, uuid4()) for _ in range(256)]
            admissions.extend(((alias, uuid4()), (canonical, duplicate), (alias, duplicate)))
            for spelling, request in admissions:
                key = f"bridge:{spelling}:{request}"
                run_id = uuid5(NAMESPACE_URL, f"lychd:run-admission:{key}")
                session.add(_run(owner.id, run_id, {"session_id": spelling, "idempotency_key": key}))
            for malformed in ({}, {"idempotency_key": None}, {"idempotency_key": ["opaque", 31]}):
                session.add(_run(owner.id, uuid4(), malformed))
    finally:
        await engine.dispose()


def _run(owner: UUID, run_id: UUID, intent: dict[str, Any]) -> Run:
    return Run(
        id=run_id,
        session_id=owner,
        workflow_name="bridge_chat",
        source="bridge",
        sigil_name="magus",
        status="done",
        queue_name="runs",
        intent=intent,
    )


async def _assert_metadata_matches_catalog(url: str) -> None:
    index = next(index for index in Run.metadata.tables["run"].indexes if index.name == _INDEX)
    engine = create_async_engine(url)
    try:
        async with engine.begin() as connection:
            # Build the actual ORM index on a same-name temporary table to compare PostgreSQL's normalized expressions.
            await connection.execute(text("CREATE TEMPORARY TABLE run (session_id uuid, intent jsonb) ON COMMIT DROP"))
            await connection.execute(CreateIndex(index))
            definition = text("""
                SELECT indisvalid, indisunique, pg_get_indexdef(indexrelid, 1, true), pg_get_indexdef(indexrelid, 2, true)
                FROM pg_index WHERE indexrelid = to_regclass(:name)
            """)
            expected = (await connection.execute(definition, {"name": f"pg_temp.{_INDEX}"})).one()
            actual = (await connection.execute(definition, {"name": f"public.{_INDEX}"})).one()
            assert actual == expected
            assert tuple(actual[:3]) == (True, False, "session_id")
    finally:
        await engine.dispose()


async def _assert_generic_lookup_uses_both_indexes(url: str) -> None:
    engine = create_async_engine(url)
    scans = text("""
        SELECT pg_stat_get_xact_numscans('pk_run'::regclass),
               pg_stat_get_xact_numscans('ix_run_bridge_request_suffix'::regclass)
    """)
    try:
        async with engine.connect() as connection:
            owner = await connection.scalar(select(Session.id))
            assert owner is not None
            await connection.execute(text("ANALYZE run"))
            await connection.execute(text("SET LOCAL plan_cache_mode = force_generic_plan"))
            ledger = DbRunLedger(session_factory=async_sessionmaker(connection))
            before = (await connection.execute(scans)).one()
            assert await ledger.resolve_bridge_admission_session(str(owner), request_id=uuid4()) == str(owner)
            after = (await connection.execute(scans)).one()
            assert after[0] > before[0]
            assert after[1] > before[1]
    finally:
        await engine.dispose()


async def _refuse_ddl_while_writing(url: str, revision: str, *, upgrade: bool) -> None:
    engine = create_async_engine(url)
    try:
        async with engine.connect() as writer:
            await writer.execute(text("UPDATE run SET status = status WHERE id = (SELECT id FROM run LIMIT 1)"))
            migrate = command.upgrade if upgrade else command.downgrade
            observed: list[int] = []

            def set_caller_budget(connection: Connection) -> None:
                connection.exec_driver_sql("SET LOCAL lock_timeout = '150ms'")

            def observe(connection: Connection, statement: object, *_args: object) -> None:
                if isinstance(statement, (CreateIndex, DropIndex)):
                    setting = connection.exec_driver_sql(
                        "SELECT setting::int FROM pg_settings WHERE name = 'lock_timeout'"
                    )
                    observed.append(setting.scalar_one())

            for strict in (False, True):
                config = migrations.config(url)
                assert isinstance(config.engine, AsyncEngine)
                if strict:
                    event.listen(config.engine.sync_engine, "begin", set_caller_budget)
                event.listen(config.engine.sync_engine, "before_execute", observe)
                async with asyncio.timeout(10):
                    with pytest.raises(DBAPIError, match="lock timeout"):
                        await asyncio.to_thread(migrate, config, revision)
            assert observed == [2000, 150]
    finally:
        await engine.dispose()


def test_bridge_request_index_adds_and_removes_only_its_access_path(pg_url: str) -> None:
    command.upgrade(migrations.config(pg_url), "0028")
    asyncio.run(_seed_history(pg_url))
    history = "SELECT to_jsonb(r) FROM run r ORDER BY id"
    before = migrations.run(pg_url, history)
    assert len(before) == 262
    catalog = "SELECT version_num, to_regclass(:name)::text FROM lychd_db_version"
    # A busy writer can refuse either DDL command without stranding an index or revision.
    asyncio.run(_refuse_ddl_while_writing(pg_url, "0029", upgrade=True))
    assert migrations.run(pg_url, catalog, {"name": _INDEX}) == [("0028", None)]
    assert migrations.run(pg_url, history) == before
    command.upgrade(migrations.config(pg_url), "0029")
    asyncio.run(_assert_metadata_matches_catalog(pg_url))
    asyncio.run(_assert_generic_lookup_uses_both_indexes(pg_url))
    assert migrations.run(pg_url, history) == before
    asyncio.run(_refuse_ddl_while_writing(pg_url, "0028", upgrade=False))
    assert migrations.run(pg_url, catalog, {"name": _INDEX}) == [("0029", _INDEX)]
    assert migrations.run(pg_url, history) == before
    command.downgrade(migrations.config(pg_url), "0028")
    assert migrations.run(pg_url, catalog, {"name": _INDEX}) == [("0028", None)]
    assert migrations.run(pg_url, history) == before
