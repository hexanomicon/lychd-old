"""Exercise peer dialogue through Discord-shaped transport and a scripted appraiser."""

from __future__ import annotations

import json
from argparse import Namespace
from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock
from uuid import UUID

import httpx2
import pytest
from scripts import reach_peer_dialogue as dialogue

from lychd.compositions.reach.operator_model_wire import OperatorConversationProfile
from lychd.interface.discord.rest import DiscordRest, DiscordRestError, EffectJournal

_SESSION = UUID(int=1)
_OTHER_SESSION = UUID(int=2)


class Discord:
    def __init__(self) -> None:
        self.posts: list[dict[str, Any]] = []
        self.messages: list[dict[str, Any]] = []
        self.replies: list[str] = []
        self.after: list[str] = []
        self.bad_confirmation = False

    def add_reply(self, text: str, anchor: str, **changes: Any) -> None:
        message = {
            "id": str(200 + len(self.messages)),
            "channel_id": "104",
            "type": 19,
            "author": {"id": "105", "bot": True},
            "message_reference": {"message_id": anchor, "channel_id": "104", "guild_id": "103"},
            "content": text,
            **changes,
        }
        self.messages.append(message)

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        assert request.url.host == "discord.com"
        path = request.url.path.removeprefix("/api/v10")
        identities = {
            "/users/@me": {"id": "102", "bot": True},
            "/oauth2/applications/@me": {"id": "101"},
            "/channels/104": {"id": "104", "guild_id": "103", "type": 0},
            "/guilds/103/members/105": {"user": {"id": "105", "bot": True}},
        }
        if path in identities:
            return httpx2.Response(200, json=identities[path])
        if request.method == "POST":
            assert path == "/channels/104/messages"
            body = json.loads(request.content)
            self.posts.append(body)
            identity = str(200 + len(self.messages))
            observed = {
                "id": identity,
                "channel_id": "104",
                "author": {"id": "102", "bot": True},
                "mentions": [] if self.bad_confirmation else [{"id": "105"}],
                "content": body["content"],
                "message_reference": body.get("message_reference"),
            }
            self.messages.append(observed)
            if self.replies:
                self.add_reply(self.replies.pop(0), identity)
            return httpx2.Response(201, json=observed)
        if path == "/channels/104/messages":
            cursor = request.url.params["after"]
            self.after.append(cursor)
            rows = [m for m in self.messages if int(m["id"]) > int(cursor)]
            return httpx2.Response(200, json=rows[:25])
        exact = next((m for m in self.messages if path == f"/channels/104/messages/{m['id']}"), None)
        return httpx2.Response(200, json=exact) if exact is not None else httpx2.Response(404)


async def _bound(path: Path, client: httpx2.AsyncClient) -> DiscordRest:
    rest = DiscordRest(
        token="synthetic-token",  # noqa: S106 - synthetic fixture
        application_id="101",
        bot_user_id="102",
        guild_id="103",
        journal=EffectJournal(path),
        client=client,
    )
    await rest.verify_identity()
    await rest.bind_peer("104", "105")
    return rest


@pytest.mark.asyncio
async def test_interest_can_extend_past_rolling_context_then_settle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(dialogue, "_MIN_SEND_INTERVAL", 0)
    server = Discord()
    server.replies = [
        "A tombstone with a pull request.",
        "It was approved by a skeleton wearing a tie.",
        "The tie is haunted by its original owner.",
        "Three goats will arbitrate the haunting.",
        "One of them demands a signed confession.",
        "But the archives were eaten by a paper dragon.",
        "The dragon learned Git and reverted dinner.",
        "Perfect. That's the punchline.",
    ]
    lines = iter(
        [
            "What's the strangest idea you'd pitch?",
            "Who reviews changes to a grave?",
            "The dress code should allow curses.",
            "We need a referee for the tie.",
            "Do goats even have legal standing?",
            "Put the confession in the archives.",
            "A dragon with commit access is terrifying.",
            "Should its next commit message read 'undo lunch'?",
        ]
    )
    context_sizes: list[int] = []

    async def appraise(history: Sequence[dialogue.Turn]) -> dialogue.PeerAppraisal:
        context_sizes.append(len(history))
        line = next(lines, None)
        if line is None:
            return dialogue.PeerAppraisal(interest="satisfied", direction="complete", text=None)
        return dialogue.PeerAppraisal(interest="enjoying", direction="advance", text=line)

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(server.handle)) as client:
        rest = await _bound(tmp_path / "effects", client)
        with rest.journal.session():
            assert await dialogue.exchange(rest, _SESSION, appraise) == "settled"
            assert rest.peer_opened(_SESSION)
            assert not rest.peer_opened(_OTHER_SESSION)
    assert len(server.posts) == 8
    assert max(context_sizes) == 12
    assert len({payload["nonce"] for payload in server.posts}) == 8
    for payload in server.posts:
        assert payload["content"].startswith("<@105> ")
        assert payload["allowed_mentions"] == {"parse": [], "users": ["105"], "replied_user": False}
    assert "message_reference" not in server.posts[0]
    assert [row["message_reference"]["message_id"] for row in server.posts[1:]] == [
        row["id"] for row in server.messages[1:-1:2]
    ]


@pytest.mark.asyncio
async def test_can_decline_before_the_first_ping(tmp_path: Path) -> None:
    server = Discord()

    async def appraise(history: Sequence[dialogue.Turn]) -> dialogue.PeerAppraisal:
        assert not history
        return dialogue.PeerAppraisal(interest="uninterested", direction="advance", text=None)

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(server.handle)) as client:
        rest = await _bound(tmp_path / "effects", client)
        assert await dialogue.exchange(rest, _SESSION, appraise) == "opening_refused"
        assert not rest.peer_opened(_SESSION)
    assert not server.posts


@pytest.mark.asyncio
async def test_only_new_direct_peer_reply_then_stop_if_it_changes(tmp_path: Path) -> None:
    server = Discord()
    async with httpx2.AsyncClient(transport=httpx2.MockTransport(server.handle)) as client:
        rest = await _bound(tmp_path / "effects", client)
        assert (await rest.send_peer_turn("Hello", session_id=_SESSION)).remote_id == "200"
        assert (await rest.send_peer_turn("Again", session_id=_SESSION)).code == "peer_reply_required"
        server.add_reply("@Nadir", "200", author={"id": "106", "bot": True})
        server.add_reply("Webhook", "200", webhook_id="109")
        server.add_reply("Another branch", "100")
        assert await rest.peer_reply(_SESSION) is None
        assert server.after == ["200"]
        server.add_reply("Tell me more", "200")
        assert await rest.peer_reply(_SESSION) == "Tell me more"
        assert server.after[-1] == "203"
        with pytest.raises(DiscordRestError, match="peer_binding"):
            await rest.peer_reply(_OTHER_SESSION)
        assert (await rest.send_peer_turn("Wrong session", session_id=_OTHER_SESSION)).code == "peer_session_binding"
        server.add_reply("Please stop", "200")
        assert (await rest.send_peer_turn("Would have answered", session_id=_SESSION)).code == "peer_reply_changed"
    assert len(server.posts) == 1


@pytest.mark.asyncio
async def test_unconfirmed_mention_fences_restart_and_keeps_remote_id(tmp_path: Path) -> None:
    server = Discord()
    server.bad_confirmation = True
    async with httpx2.AsyncClient(transport=httpx2.MockTransport(server.handle)) as client:
        path = tmp_path / "effects"
        rest = await _bound(path, client)
        result = await rest.send_peer_turn("Hello", session_id=_SESSION)
        assert (result.status, result.code, result.remote_id) == ("unknown", "peer_send_unconfirmed", "200")
        restarted = await _bound(path, client)
        assert restarted.peer_opened(_OTHER_SESSION)
        assert (await restarted.send_peer_turn("Second greeting", session_id=_OTHER_SESSION)).code == "scope_unresolved"
    assert len(server.posts) == 1


def test_appraisal_can_enjoy_a_joke_and_still_end_it() -> None:
    assert dialogue.PeerAppraisal(interest="enjoying", direction="complete", text="One more!").reply is None
    assert dialogue.PeerAppraisal(interest="uninterested", direction="advance", text="A new idea.").reply is None
    assert dialogue.PeerAppraisal(interest="curious", direction="advance", text=" A new idea. ").reply == "A new idea."


@pytest.mark.asyncio
@pytest.mark.parametrize("offer", [True, False])
async def test_interested_peer_exchange_can_propose_work_only_when_offered(tmp_path: Path, *, offer: bool) -> None:
    server = Discord()
    server.replies = ["Can we compare the declared intent with a patch?"]
    draft = dialogue.InvestigationDraft(
        question="Does the patch implement the stated intent?",
        criteria=("Cite code that confirms or contradicts the intent.",),
    )
    drafted: list[dialogue.InvestigationDraft] = []

    async def appraise(history: Sequence[dialogue.Turn]) -> dialogue.PeerAppraisal:
        if not history:
            return dialogue.PeerAppraisal(interest="curious", direction="advance", text="How would the audit work?")
        return dialogue.PeerAppraisal(interest="curious", direction="advance", text=None, investigation=draft)

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(server.handle)) as client:
        rest = await _bound(tmp_path / "effects", client)
        result = await dialogue.exchange(
            rest, _SESSION, appraise, draft_investigation=drafted.append if offer else None
        )
    assert result == ("investigation_drafted" if offer else "settled")
    assert drafted == ([draft] if offer else [])
    assert len(server.posts) == 1
    assert json.loads(draft.private_bytes()) == {
        "kind": "creation.investigation-draft@1",
        "question": draft.question,
        "criteria": list(draft.criteria),
    }


@pytest.mark.asyncio
async def test_draft_destination_cannot_pollute_dialogue_journal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    state = tmp_path / "state"
    artifact = state / "effects" / "proposal.json"
    profile = OperatorConversationProfile(persona_name="Nadir", persona_instructions="Propose useful work.")
    monkeypatch.setattr(dialogue, "load_policy", Mock(return_value=SimpleNamespace(allowed_channel_ids=("104",))))
    monkeypatch.setattr(dialogue, "read_regular", Mock(return_value=profile.model_dump_json().encode()))

    with pytest.raises(ValueError, match="investigation_draft_inside_state"):
        await dialogue.run(
            Namespace(
                policy=tmp_path / "policy.toml",
                topic="A public patch",
                channel_id="104",
                conversation_profile=tmp_path / "conversation.json",
                state_dir=state,
                investigation_draft=artifact,
            )
        )
    assert not artifact.exists()
