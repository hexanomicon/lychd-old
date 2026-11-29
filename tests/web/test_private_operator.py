"""Exercise private operator records with real request and response body logging enabled."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from litestar import Litestar, get
from litestar.datastructures import State
from litestar.plugins.structlog import StructlogPlugin

from lychd.config.logging import build_log_config
from lychd.config.settings import Settings
from lychd.domain.codex.local_access import LocalOperatorAccess
from lychd.domain.codex.middleware import sigil_auth_middleware
from lychd.domain.dictation_lexicon import MemoryDictationLexiconStore
from lychd.domain.dictation_lexicon_service import DictationLexiconService
from lychd.domain.naming import InMemoryNamingStore
from lychd.interface.web import DictationController, DictationLexiconController, NamingController
from tests.unit.domain.test_dictation_service import request, setup
from tests.web.conftest import TEST_ACCESS_PASSWORD, TEST_AUTHORIZATION, AsgiClient
from tests.web.test_naming import PAYLOAD as NAMES


@get("/logging-control")
async def logging_control() -> dict[str, str]:
    return {"status": "PUBLIC-LOGGING-CONTROL"}


def test_private_controllers_exclude_bodies_from_configured_http_logs(capsys: pytest.CaptureFixture[str]) -> None:
    settings = Settings()
    settings.server.logging.request_fields = ["path", "body"]
    settings.server.logging.response_fields = ["status_code", "body"]
    access = LocalOperatorAccess(access_password=TEST_ACCESS_PASSWORD)
    dictation, _adapter = setup()
    services = SimpleNamespace(
        dictation=dictation,
        dictation_lexicon=DictationLexiconService(store=MemoryDictationLexiconStore(), attempts=dictation.store),
        naming=InMemoryNamingStore(),
    )
    app = Litestar(
        route_handlers=[DictationController, DictationLexiconController, NamingController, logging_control],
        state=State({"local_operator_access": access, "services": services}),
        middleware=[sigil_auth_middleware(operator_access=access)],
        plugins=[StructlogPlugin(build_log_config(render_as_json=True, settings=settings))],
    )
    client = AsgiClient(app, headers={"authorization": TEST_AUTHORIZATION})
    audio = request()
    heard, replacement = "lexicon-sentinel", "approved-sentinel"
    words = {"language": "en", "heard": heard, "replacement": replacement, "approved": True}

    transcript = client.post("/api/v1/bridge/dictation/transcribe", json=audio.model_dump(mode="json"))
    assert transcript.status_code == 200
    assert transcript.json()["original_text"] == "Original words"
    assert client.post("/api/v1/bridge/dictation/lexicon", json=words).status_code == 200
    assert client.request("PUT", "/api/v1/altar/naming", json=NAMES).status_code == 200
    assert client.get("/logging-control").status_code == 200

    captured = capsys.readouterr()
    output = captured.out + captured.err
    assert "PUBLIC-LOGGING-CONTROL" in output
    for private in (audio.audio_base64, "Original words", heard, replacement, NAMES["names"]["magus_name"]):
        assert private not in output
