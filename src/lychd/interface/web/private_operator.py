"""Current local operator checks for private Altar records."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any, cast

from litestar import Controller, Request
from litestar.datastructures import CacheControlHeader
from litestar.exceptions import PermissionDeniedException

from lychd.config.logging import PRIVATE_CONTENT_LOG_OPT
from lychd.domain.codex.guards import requires_scopes
from lychd.domain.codex.local_access import LocalOperatorAccess
from lychd.domain.codex.scopes import scopes_satisfied
from lychd.domain.codex.sigil import Sigil


class PrivateOperatorController(Controller):
    """Require local Altar reads and keep operator content out of caches and logs."""

    guards = (requires_scopes("altar:read"),)
    opt: Mapping[str, Any] | None = MappingProxyType({PRIVATE_CONTENT_LOG_OPT: True})
    cache_control: CacheControlHeader | None = CacheControlHeader(no_store=True)

    @staticmethod
    def require_owner(request: Request[Any, Any, Any], *, mutation: bool = False) -> str:
        """Recheck live possession and scopes at each effect or disclosure boundary."""
        access = getattr(request.app.state, "local_operator_access", None)
        scope = cast("Mapping[str, Any]", request.scope)
        sigil = scope.get("user")
        required = ("altar:read", "runs:submit") if mutation else ("altar:read",)
        if (
            not isinstance(access, LocalOperatorAccess)
            or not access.current(scope.get("auth"))
            or not isinstance(sigil, Sigil)
            or not scopes_satisfied(sigil.scopes, required)
        ):
            raise PermissionDeniedException(detail="Current local operator authority is required.")
        return sigil.name
