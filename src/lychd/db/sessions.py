"""PostgreSQL persistence adapter for Bridge conversation sessions."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

from sqlalchemy import and_, case, column, func, or_, select, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import defer

from lychd.db.models import Run, Session
from lychd.domain.web.sessions import SESSION_PAGE_SIZE, SessionRecord, SessionSummaryRecord, assert_compatible_turn

if TYPE_CHECKING:
    from sqlalchemy import ColumnElement
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    from lychd.domain.web.schemas import BridgeTurn, TurnRole

__all__ = ["DbBridgeSessionStore"]


def _turn_to_json(turn: BridgeTurn) -> dict[str, Any]:
    from pydantic_core import to_jsonable_python

    return cast("dict[str, Any]", to_jsonable_python(turn))


def _turn_from_json(payload: dict[str, Any]) -> BridgeTurn:
    from lychd.domain.web.schemas import BridgeTurn

    data = dict(payload)
    created = data.get("created_at")
    if isinstance(created, str):
        data["created_at"] = datetime.fromisoformat(created)
    fragments = data.get("fragments")
    if isinstance(fragments, list):
        normalized: list[dict[str, Any]] = []
        for fragment in cast("list[Any]", fragments):
            if isinstance(fragment, dict):
                normalized.append(cast("dict[str, Any]", fragment))
            elif isinstance(fragment, str):
                normalized.append(
                    {
                        "kind": fragment,
                        "schema_version": 0,
                        "props": {},
                        "actions": [],
                    }
                )
        data["fragments"] = tuple(normalized)
    return BridgeTurn(**data)


def _owned_turn_payload(turns: list[Any], turn: BridgeTurn) -> dict[str, Any] | None:
    """Find a retained JSON turn with the same Run and role identity."""
    if turn.run_id is None:
        return None
    for item in turns:
        if not isinstance(item, dict):
            continue
        payload = cast("dict[str, Any]", item)
        if payload.get("run_id") == turn.run_id and payload.get("role") == turn.role:
            return payload
    return None


class DbBridgeSessionStore:
    """Durable session store over the ``Session`` row and its JSONB turn ledger."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession], *, sigil_name: str) -> None:
        """Bind the store to a session factory and composition-owned Sigil name."""
        self._session_factory = session_factory
        self._sigil_name = sigil_name

    def _record(self, row: Any) -> SessionRecord:
        meta: dict[str, Any] = dict(row.meta or {})
        raw_turns: list[Any] = meta.get("turns", []) if isinstance(meta.get("turns"), list) else []
        turns = [_turn_from_json(cast("dict[str, Any]", turn)) for turn in raw_turns if isinstance(turn, dict)]
        return SessionRecord(
            id=str(row.id),
            title=str(row.title or "New Communion"),
            created_at=row.created_at,
            sigil_name=row.sigil_name,
            turns=turns,
            message_history=deepcopy(row.message_history or []),
        )

    async def create_session(self, *, title: str | None = None) -> SessionRecord:
        """Insert a fresh Bridge session row and return its detached record."""
        async with self._session_factory() as session:
            row = Session(
                channel="bridge",
                title=title or "New Communion",
                sigil_name=self._sigil_name,
                meta={"turns": []},
            )
            session.add(row)
            await session.commit()
            await session.refresh(row)
            return self._record(row)

    async def create_session_in_transaction(self, session: AsyncSession, *, title: str | None = None) -> SessionRecord:
        """Retain a Creation session in its existing admission transaction and connection."""
        expected_bind = self._session_factory.kw.get("bind")
        if expected_bind is None or session.bind is not expected_bind or not session.in_transaction():
            msg = "Creation session requires an active transaction on the session store's own bind."
            raise ValueError(msg)
        row = Session(
            channel="bridge",
            title=title or "New Communion",
            sigil_name=self._sigil_name,
            meta={"turns": []},
        )
        session.add(row)
        await session.flush()
        return self._record(row)

    async def get_session(self, session_id: str) -> SessionRecord | None:
        """Return one session for a valid UUID, or ``None`` when absent."""
        try:
            row_id = UUID(session_id)
        except ValueError:
            return None
        async with self._session_factory() as session:
            row = await session.get(Session, row_id)
            return self._record(row) if row is not None else None

    async def settled_history(self, session_id: str) -> list[Any]:
        """Read the completed model messages without loading or decoding visible turns."""
        try:
            row_id = UUID(session_id)
        except ValueError:
            return []
        async with self._session_factory() as session:
            history = await session.scalar(select(Session.message_history).where(Session.id == row_id))
            return list(history or [])

    async def resolve_session_id(self, session_id: str, *, sigil_name: str | None = None) -> str | None:
        """Resolve existence and optional ownership without loading either transcript."""
        try:
            row_id = UUID(session_id)
        except ValueError:
            return None
        statement = select(Session.id).where(Session.id == row_id)
        if sigil_name is not None:
            statement = statement.where(Session.sigil_name == sigil_name)
        async with self._session_factory() as session:
            stored = await session.scalar(statement)
            return str(stored) if stored is not None else None

    async def list_sessions(self) -> list[SessionRecord]:
        """Return sessions newest-first with a stable UUID tiebreaker."""
        async with self._session_factory() as session:
            rows = (await session.scalars(select(Session).order_by(Session.created_at.desc(), Session.id.desc()))).all()
            return [self._record(row) for row in rows]

    async def list_session_summaries(self, *, before: tuple[datetime, str] | None = None) -> list[SessionSummaryRecord]:
        """Fetch only a bounded keyset page of archive identity columns."""
        statement = select(Session.id, Session.title, Session.created_at)
        if before is not None:
            created_at, session_id = before
            try:
                row_id = UUID(session_id)
            except ValueError:
                return []
            statement = statement.where(
                or_(Session.created_at < created_at, and_(Session.created_at == created_at, Session.id < row_id))
            )
        statement = statement.order_by(Session.created_at.desc(), Session.id.desc()).limit(SESSION_PAGE_SIZE + 1)
        async with self._session_factory() as session:
            rows = (await session.execute(statement)).all()
        return [
            SessionSummaryRecord(id=str(row.id), title=row.title or "New Communion", created_at=row.created_at)
            for row in rows
        ]

    async def add_turn(self, session_id: str, turn: BridgeTurn) -> None:
        """Append one settled turn under a transaction-scoped row lock."""
        await self._append_turn(session_id, turn, [])

    async def settle_agent_turn(
        self,
        session_id: str,
        turn: BridgeTurn,
        *,
        new_messages: list[Any],
    ) -> None:
        """Commit the visible reply and completed model-history suffix together."""
        await self._append_turn(session_id, turn, new_messages)

    async def _append_turn(self, session_id: str, turn: BridgeTurn, new_messages: list[Any]) -> None:
        """Use one locked admission decision for the visible turn and optional history suffix."""
        sid = UUID(session_id)
        statement = select(Session).where(Session.id == sid).with_for_update()
        if not new_messages:
            statement = statement.options(defer(Session.message_history, raiseload=True))
        async with self._session_factory() as session, session.begin():
            row = await session.scalar(statement)
            if row is None:
                return
            meta: dict[str, Any] = dict(row.meta or {})
            raw = meta.get("turns", [])
            turns: list[Any] = list(cast("list[Any]", raw)) if isinstance(raw, list) else []
            existing = _owned_turn_payload(turns, turn)
            if existing is not None:
                assert_compatible_turn(_turn_from_json(existing), turn)
                return
            turns.append(_turn_to_json(turn))
            row.meta = {**meta, "turns": turns}
            if new_messages:
                row.message_history = [*(row.message_history or []), *new_messages]

    async def session_for_run(self, run_id: str) -> SessionRecord | None:
        """Resolve the session that owns a Run through its authoritative foreign key."""
        try:
            row_id = UUID(run_id)
        except ValueError:
            return None
        async with self._session_factory() as session:
            row = await session.scalar(select(Session).join(Run, Run.session_id == Session.id).where(Run.id == row_id))
            return self._record(row) if row is not None else None

    async def settled_turn_for_run(self, run_id: str) -> BridgeTurn | None:
        """Read only the newest matching agent turn from the session bound to this Run."""
        try:
            row_id = UUID(run_id)
        except ValueError:
            return None
        owner = select(Run.session_id).where(Run.id == row_id).scalar_subquery()
        return await self._latest_turn(Session.id == owner, run_id, "agent")

    async def admitted_user_turn(self, session_id: str, run_id: str) -> BridgeTurn | None:
        """Return the retained submitted turn from this session, including exact replays."""
        try:
            row_id = UUID(session_id)
        except ValueError:
            return None
        return await self._latest_turn(Session.id == row_id, run_id, "user")

    async def _latest_turn(self, owner: ColumnElement[bool], run_id: str, role: TurnRole) -> BridgeTurn | None:
        raw = Session.meta["turns"]
        # Older rows can lack the array or contain an explicit JSON null.
        turns = (
            func.jsonb_array_elements(case((func.jsonb_typeof(raw) == "array", raw), else_=None))
            .table_valued(column("turn", JSONB), with_ordinality="position")
            .render_derived()
            .lateral()
        )
        turn = turns.c.turn
        statement = (
            select(turn)
            .select_from(Session)
            .join(turns, true())
            .where(owner, turn.contains({"run_id": run_id, "role": role}))
            .order_by(turns.c.position.desc())
            .limit(1)
        )
        async with self._session_factory() as session:
            data = await session.scalar(statement)
            return _turn_from_json(data) if data is not None else None
