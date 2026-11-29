"""Bridge request identity through HTTP, PostgreSQL Run custody and an inert queue."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, cast
from unittest.mock import AsyncMock
from uuid import NAMESPACE_URL, UUID, uuid5

import httpx
import pytest
import pytest_asyncio

pytest.importorskip("testcontainers", reason="optional disposable PostgreSQL receipt")

from litestar import Litestar
from litestar.datastructures import State
from sqlalchemy import func, select

from lychd.agents.router import Intent
from lychd.agents.workflows import BRIDGE_CHAT, BuiltinWorkflowRegistry
from lychd.db.models import Run, RunDelivery
from lychd.db.sessions import DbBridgeSessionStore
from lychd.domain.codex.ledger import InMemoryConsentLedger
from lychd.domain.codex.local_access import LocalOperatorAccess
from lychd.domain.codex.middleware import sigil_auth_middleware
from lychd.domain.codex.sigil import default_local_sigil
from lychd.domain.cortex.admission import RunAdmissionCoordinator
from lychd.domain.cortex.engine import QueueRouter, RouteRule, RunEngine, RunQueue
from lychd.domain.cortex.events import InProcessEventBus
from lychd.domain.cortex.ledger import DbRunLedger
from lychd.domain.cortex.runs import RunDeliveryState, RunStatus
from lychd.domain.web.fragments import build_fragment_registry
from lychd.domain.web.projection import EventProjector
from lychd.interface.web.bridge import BridgeController
from lychd.interface.web.deps import web_dependencies
from lychd.interface.web.openapi import StrictPydanticSchemaPlugin
from lychd.interface.web.orb import OrbController
from tests.integration import test_db_run_ledger_pg as database
from tests.web.conftest import TEST_ACCESS_PASSWORD, TEST_AUTHORIZATION

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

pytestmark = [pytest.mark.asyncio, pytest.mark.integration, pytest.mark.container]
pg_url = database.pg_url
pg_factory = database.pg_factory
_REQUEST = UUID(int=71)
_PROMPT = "Retain this conversation turn."


class _ObservedAdmissions(RunAdmissionCoordinator):
    """Expose the moment a second HTTP request waits on the real admission coordinator."""

    def __init__(self) -> None:
        super().__init__()
        self.waiting = asyncio.Event()

    async def wait(self, key: tuple[str, str]) -> None:
        self.waiting.set()
        await super().wait(key)


@dataclass
class _Bridge:
    sessions: DbBridgeSessionStore
    ledger: DbRunLedger
    client: httpx.AsyncClient
    queue: AsyncMock
    admissions: _ObservedAdmissions

    async def send(self, session_id: str, prompt: str = _PROMPT, *, request_id: UUID = _REQUEST) -> httpx.Response:
        return await self.client.post(
            f"/api/v1/bridge/sessions/{session_id}/messages", json={"prompt": prompt, "request_id": str(request_id)}
        )

    async def retain_old_admission(self, spelling: str) -> str:
        """Seed the exact Run and HELD delivery committed before the old Bridge retained a turn."""
        sigil = default_local_sigil()
        run, created = await self.ledger.create_idempotent(
            Intent(session_id=spelling, prompt=_PROMPT, sigil_name=sigil.name, sigil_scopes=frozenset(sigil.scopes)),
            idempotency_key=f"bridge:{spelling}:{_REQUEST}",
            workflow_name=BRIDGE_CHAT.name,
            pattern_manifest=BRIDGE_CHAT.manifest.snapshot(),
            queue_name="runs",
            priority=50,
            hold_delivery=True,
        )
        assert created
        return run.run_id


@pytest_asyncio.fixture
async def bridge(pg_factory: async_sessionmaker[AsyncSession]) -> AsyncIterator[_Bridge]:
    ledger = DbRunLedger(session_factory=pg_factory)
    sessions = DbBridgeSessionStore(pg_factory, sigil_name="magus")
    queue = AsyncMock(spec=RunQueue)
    admissions = _ObservedAdmissions()
    engine = RunEngine(
        admissions=admissions,
        ledger=ledger,
        bus=InProcessEventBus(ledger=ledger),
        workflows=BuiltinWorkflowRegistry(workflows=(BRIDGE_CHAT,)),
        queue_router=QueueRouter(routing={"default": RouteRule(queue="runs", priority=50)}),
        queues={"runs": queue},
    )
    access = LocalOperatorAccess(access_password=TEST_ACCESS_PASSWORD)
    consents = InMemoryConsentLedger()
    app = Litestar(
        route_handlers=[BridgeController, OrbController],
        dependencies=web_dependencies,
        middleware=[sigil_auth_middleware(operator_access=access)],
        plugins=[StrictPydanticSchemaPlugin()],
        state=State(
            {
                "services": SimpleNamespace(
                    bridge_sessions=sessions,
                    run_engine=engine,
                    bus=engine.bus,
                    ledger=ledger,
                    consents=consents,
                    workflows=engine.workflows,
                    projector=EventProjector(fragments=build_fragment_registry(), sessions=sessions, consents=consents),
                )
            }
        ),
    )
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=cast("Any", app)),
        base_url="http://testserver.local",
        headers={"authorization": TEST_AUTHORIZATION},
    ) as client:
        yield _Bridge(sessions, ledger, client, queue, admissions)


async def _assert_canonical_projections(bridge: _Bridge, session_id: str, run_id: str) -> None:
    projected = await bridge.client.get(f"/api/v1/bridge/runs/{run_id}")
    assert projected.status_code == 200
    assert projected.json()["session_id"] == session_id
    orb = await bridge.client.get(f"/api/v1/orb/runs/{run_id}")
    assert orb.status_code == 200
    assert orb.json()["run"]["session_id"] == session_id
    assert orb.json()["run"]["bridge_path"] == f"/bridge/{session_id}"
    inspector = await bridge.client.get(f"/api/v1/bridge/sessions/{UUID(session_id).hex.upper()}/inspector")
    assert inspector.status_code == 200
    assert (inspector.json()["session_id"], inspector.json()["turn_count"]) == (session_id, 1)


@pytest.mark.parametrize("legacy", [False, True], ids=["fresh", "retained-held"])
async def test_bridge_request_recovers_one_run_and_turn_across_session_spellings(
    bridge: _Bridge, pg_factory: async_sessionmaker[AsyncSession], *, legacy: bool
) -> None:
    owner = await bridge.sessions.create_session()
    alias = UUID(owner.id).hex.upper()
    expected_spelling = alias if legacy else owner.id
    expected_key = f"bridge:{expected_spelling}:{_REQUEST}"
    expected_run = str(uuid5(NAMESPACE_URL, f"lychd:run-admission:{expected_key}"))
    if legacy:
        assert await bridge.retain_old_admission(alias) == expected_run
        # An unrelated session can retain the same request UUID.
        foreign = await bridge.sessions.create_session()
        await bridge.retain_old_admission(foreign.id)
        changed = await bridge.send(owner.id, "Different work")
        assert changed.status_code == 400
        held = await bridge.ledger.get_delivery(expected_run, enqueue_seq=0)
        assert held is not None
        assert held.state is RunDeliveryState.HELD
        bridge.queue.enqueue.assert_not_awaited()

    first = await bridge.send(UUID(owner.id).urn if legacy else alias)
    assert first.status_code == 200, first.text
    assert first.json()["run_id"] == expected_run
    run = await bridge.ledger.get(expected_run)
    assert run is not None
    assert run.to_intent().session_id == expected_spelling
    await _assert_canonical_projections(bridge, owner.id, expected_run)
    retry = await bridge.send(owner.id)
    assert retry.status_code == 200
    assert retry.json() == first.json()
    assert (await bridge.ledger.try_claim_run(expected_run, enqueue_seq=0)).acknowledged
    assert await bridge.ledger.try_settle_claim(expected_run, enqueue_seq=0, status=RunStatus.DONE)
    changed = await bridge.send(alias, "Different work")
    assert changed.status_code == 400

    terminal = await bridge.send(UUID(owner.id).urn)
    assert terminal.status_code == 200
    assert terminal.json() == first.json()
    bridge.queue.enqueue.assert_awaited_once()
    restored = await bridge.sessions.get_session(owner.id)
    assert restored is not None
    assert [(turn.run_id, turn.role, turn.content) for turn in restored.turns] == [(expected_run, "user", _PROMPT)]
    async with pg_factory() as session:
        rows = (await session.execute(select(Run.id, Run.intent).where(Run.session_id == UUID(owner.id)))).all()
        assert len(rows) == 1
        run_id, intent = rows[0]
        assert (str(run_id), intent["session_id"], intent["idempotency_key"]) == (
            expected_run,
            expected_spelling,
            expected_key,
        )
        assert (
            await session.scalar(select(func.count()).select_from(RunDelivery).where(RunDelivery.run_id == run_id)) == 1
        )


async def test_bridge_request_refuses_two_retained_names_without_releasing_either(bridge: _Bridge) -> None:
    owner = await bridge.sessions.create_session()
    runs = [await bridge.retain_old_admission(spelling) for spelling in (owner.id, UUID(owner.id).hex)]
    for spelling in (owner.id, UUID(owner.id).urn):
        result = await bridge.send(spelling)
        assert result.status_code == 503
        assert "Check the existing session" in result.text
    bridge.queue.enqueue.assert_not_awaited()
    restored = await bridge.sessions.get_session(owner.id)
    assert restored is not None
    assert restored.turns == []
    for run_id in runs:
        delivery = await bridge.ledger.get_delivery(run_id, enqueue_seq=0)
        assert delivery is not None
        assert delivery.state is RunDeliveryState.HELD


async def test_terminal_bridge_retry_through_another_spelling_returns_the_original_run(
    bridge: _Bridge, pg_factory: async_sessionmaker[AsyncSession]
) -> None:
    owner = await bridge.sessions.create_session()
    first = await bridge.send(owner.id)
    assert first.status_code == 200
    original = first.json()["run_id"]
    assert (await bridge.ledger.try_claim_run(original, enqueue_seq=0)).acknowledged
    assert await bridge.ledger.try_settle_claim(original, enqueue_seq=0, status=RunStatus.DONE)
    retry = await bridge.send(UUID(owner.id).hex)
    assert retry.status_code == 200
    restored = await bridge.sessions.get_session(owner.id)
    assert restored is not None
    async with pg_factory() as session:
        rows = list(await session.scalars(select(Run.id).where(Run.session_id == UUID(owner.id))))
    assert (retry.json()["run_id"], len(rows), len(restored.turns), bridge.queue.enqueue.await_count) == (
        original,
        1,
        1,
        1,
    )


async def test_legacy_held_replay_and_new_message_share_the_session_fence(bridge: _Bridge) -> None:
    owner = await bridge.sessions.create_session()
    alias = UUID(owner.id).hex
    original = await bridge.retain_old_admission(alias)
    publishing, release = asyncio.Event(), asyncio.Event()

    async def pause_publication(*_args: object, **_kwargs: object) -> None:
        publishing.set()
        await release.wait()

    bridge.queue.enqueue.side_effect = pause_publication
    async with asyncio.timeout(5), asyncio.TaskGroup() as tasks:
        replay = tasks.create_task(bridge.send(alias))
        await publishing.wait()
        fresh = tasks.create_task(bridge.send(owner.id, request_id=UUID(int=72)))
        waiting = tasks.create_task(bridge.admissions.waiting.wait())
        try:
            completed, _ = await asyncio.wait({fresh, waiting}, return_when=asyncio.FIRST_COMPLETED)
            assert completed == {waiting}
        finally:
            release.set()
            waiting.cancel()
    assert replay.result().status_code == 200
    assert replay.result().json()["run_id"] == original
    assert fresh.result().status_code == 400
    assert "already has active Run" in fresh.result().text
    bridge.queue.enqueue.assert_awaited_once()


@pytest.mark.parametrize("bad_spelling", [None, 71, "invalid", "wrong-key"], ids=["missing", "number", "text", "key"])
async def test_bridge_refuses_an_identifiable_request_with_damaged_stored_identity(
    bridge: _Bridge, pg_factory: async_sessionmaker[AsyncSession], bad_spelling: int | str | None
) -> None:
    owner = await bridge.sessions.create_session()
    original = await bridge.retain_old_admission(UUID(owner.id).hex)
    assert await bridge.ledger.release_delivery(original, enqueue_seq=0)
    assert (await bridge.ledger.try_claim_run(original, enqueue_seq=0)).acknowledged
    assert await bridge.ledger.try_settle_claim(original, enqueue_seq=0, status=RunStatus.DONE)
    async with pg_factory() as session, session.begin():
        row = await session.get(Run, UUID(original))
        assert row is not None
        payload = dict(row.intent)
        if bad_spelling is None:
            del payload["session_id"]
        else:
            payload["session_id"] = owner.id if bad_spelling == "wrong-key" else bad_spelling
        row.intent = payload
    result = await bridge.send(owner.id)
    assert result.status_code == 503
    assert "Check the existing session" in result.text
    bridge.queue.enqueue.assert_not_awaited()
    delivery = await bridge.ledger.get_delivery(original, enqueue_seq=0)
    assert delivery is not None
    assert delivery.state is RunDeliveryState.SETTLED


@pytest.mark.parametrize("damage", ["missing_key", "numeric_key", "foreign_session"])
async def test_canonical_run_with_damaged_admission_stays_uncertain(
    bridge: _Bridge, pg_factory: async_sessionmaker[AsyncSession], damage: str
) -> None:
    owner = await bridge.sessions.create_session()
    foreign = await bridge.sessions.create_session()
    run_id = await bridge.retain_old_admission(owner.id)
    async with pg_factory() as session, session.begin():
        row = await session.get(Run, UUID(run_id))
        assert row is not None
        if damage == "foreign_session":
            row.session_id = UUID(foreign.id)
        else:
            payload = dict(row.intent)
            if damage == "missing_key":
                del payload["idempotency_key"]
            else:
                payload["idempotency_key"] = 71
            row.intent = payload

    result = await bridge.send(owner.id)
    assert result.status_code == 503
    assert "Check the existing session" in result.text
    bridge.queue.enqueue.assert_not_awaited()
    delivery = await bridge.ledger.get_delivery(run_id, enqueue_seq=0)
    assert delivery is not None
    assert delivery.state is RunDeliveryState.HELD
