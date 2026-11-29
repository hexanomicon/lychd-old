"""Explicit local acceptance of private forms of address; suggestions are inert."""

from __future__ import annotations

from typing import Any, cast

from litestar import Request, get, put
from litestar.datastructures import State
from litestar.exceptions import HTTPException
from litestar.openapi.datastructures import ResponseSpec

from lychd.domain.codex.guards import requires_scopes
from lychd.domain.naming import (
    NameSuggestions,
    NamingAcceptance,
    NamingConflictError,
    NamingStore,
    NamingStoreError,
    NamingView,
    suggest_names,
)
from lychd.domain.web.contracts import FrameworkError
from lychd.interface.web.private_operator import PrivateOperatorController

_ERRORS = {code: ResponseSpec(FrameworkError, generate_examples=False) for code in (400, 401, 403, 409, 413, 503)}


def _store(state: State) -> NamingStore:
    store = getattr(getattr(state, "services", None), "naming", None)
    if store is None:
        raise HTTPException(status_code=503, detail="Naming storage is unavailable.")
    return cast("NamingStore", store)


class NamingController(PrivateOperatorController):
    path = "/api/v1/altar/naming"

    @get(operation_id="getNaming", responses=_ERRORS)
    async def current(self, request: Request[Any, Any, Any], state: State) -> NamingView:
        owner = self.require_owner(request)
        try:
            result = await _store(state).get(owner)
        except NamingStoreError:
            raise HTTPException(status_code=503, detail="Names are unavailable; reload to recover.") from None
        self.require_owner(request)
        return NamingView(current=result)

    @put(
        operation_id="acceptNaming",
        responses=_ERRORS,
        guards=[requires_scopes("runs:submit")],
        request_max_body_size=4096,
    )
    async def accept(self, data: NamingAcceptance, request: Request[Any, Any, Any], state: State) -> NamingView:
        owner = self.require_owner(request, mutation=True)
        try:
            result = await _store(state).accept(owner, data.names, data.expected_revision)
        except NamingConflictError:
            raise HTTPException(status_code=409, detail="Names changed; reload before saving.") from None
        except NamingStoreError:
            raise HTTPException(status_code=503, detail="Naming outcome is unavailable; reload to recover.") from None
        self.require_owner(request, mutation=True)
        return NamingView(current=result)

    @get("/suggestions", operation_id="getNamingSuggestions", responses=_ERRORS)
    async def suggestions(self, request: Request[Any, Any, Any]) -> NameSuggestions:
        self.require_owner(request)
        return suggest_names()
