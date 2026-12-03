"""Conversations : création, échange diffusé en SSE, persistance, isolation, pannes."""

import json
from collections.abc import AsyncIterator
from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from orientai.ai.agent import (
    AgentEvent,
    DoneEvent,
    SourceRef,
    SourcesEvent,
    StepEvent,
    TokenEvent,
    TurnInput,
    VerificationEvent,
)
from orientai.ai.llm import LLMUnavailableError
from orientai.ai.verification import VerificationReport
from orientai.api.dependencies import get_chat_agent

URL = "/api/v1/chat/conversations"


class FakeAgent:
    """Rejoue un tour : l'étudiant donne sa série, l'agent l'enregistre dans le parcours."""

    def __init__(self, *, fail: bool = False) -> None:
        self.turns: list[TurnInput] = []
        self.fail = fail

    async def run(self, turn: TurnInput) -> AsyncIterator[AgentEvent]:
        self.turns.append(turn)
        yield StepEvent(step="profil", title="Profil")
        if self.fail:
            raise LLMUnavailableError("Ollama injoignable (ConnectError)")
        yield SourcesEvent(sources=[SourceRef(label="ANAB (2026-06)", kind="document")])
        for word in ("Bienvenue", " !"):
            yield TokenEvent(text=word)
        yield VerificationEvent(report=VerificationReport())
        funnel = turn.funnel.model_copy(deep=True)
        funnel.profile.serie = funnel.profile.serie or "D"
        yield DoneEvent(answer="Bienvenue !", funnel=funnel, intent="orientation", in_scope=True)


def parse_sse(body: str) -> list[tuple[str, dict[str, Any]]]:
    events = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


async def _login_as(client: AsyncClient, role: str, email: str) -> dict[str, str]:
    account = {"email": email, "password": "motdepasse-solide", "full_name": "Test", "role": role}
    assert (await client.post("/api/v1/auth/register", json=account)).status_code == 201
    response = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": account["password"]}
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def agent(app: FastAPI) -> FakeAgent:
    fake = FakeAgent()
    app.dependency_overrides[get_chat_agent] = lambda: fake
    return fake


@pytest.fixture
async def student(client: AsyncClient) -> dict[str, str]:
    return await _login_as(client, "bachelier", "eleve@example.com")


async def _new_conversation(client: AsyncClient, headers: dict[str, str]) -> str:
    response = await client.post(URL, headers=headers, json={})
    assert response.status_code == 201
    return str(response.json()["id"])


async def _send(client: AsyncClient, headers: dict[str, str], conv_id: str, text: str):  # type: ignore[no-untyped-def]
    return await client.post(f"{URL}/{conv_id}/messages", headers=headers, json={"content": text})


async def test_exchange_streams_events_and_persists(
    client: AsyncClient, student: dict[str, str], agent: FakeAgent
) -> None:
    conv_id = await _new_conversation(client, student)
    response = await _send(client, student, conv_id, "Bonjour, je veux m'orienter")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")

    events = parse_sse(response.text)
    types = [name for name, _ in events]
    assert types == ["step", "sources", "token", "token", "verification", "done", "saved"]
    assert "".join(data["text"] for name, data in events if name == "token") == "Bienvenue !"

    detail = (await client.get(f"{URL}/{conv_id}", headers=student)).json()
    assert detail["title"] == "Bonjour, je veux m'orienter"  # titre tiré du 1er message
    user_msg, reply = detail["messages"]
    assert (user_msg["role"], user_msg["content"]) == ("user", "Bonjour, je veux m'orienter")
    assert reply["role"] == "assistant"
    assert reply["content"] == "Bienvenue !"
    assert reply["sources"] == [
        {"label": "ANAB (2026-06)", "kind": "document", "country": None, "file": None}
    ]
    assert reply["verification"] == {"issues": []}
    assert reply["funnel_step"] == "filiere"  # série apprise : le parcours avance


async def test_history_and_funnel_carry_over(
    client: AsyncClient, student: dict[str, str], agent: FakeAgent
) -> None:
    conv_id = await _new_conversation(client, student)
    await _send(client, student, conv_id, "Bonjour")
    await _send(client, student, conv_id, "Et ensuite ?")

    second = agent.turns[1]
    assert [m.content for m in second.history] == ["Bonjour", "Bienvenue !"]
    assert second.funnel.profile.serie == "D"  # appris au tour précédent


async def test_saved_profile_feeds_the_conversation(
    client: AsyncClient, student: dict[str, str], agent: FakeAgent
) -> None:
    await client.patch(
        "/api/v1/profiles/me/student", headers=student, json={"serie": "C", "moyenne": 14}
    )
    conv_id = await _new_conversation(client, student)
    await _send(client, student, conv_id, "Bonjour")
    profile = agent.turns[0].funnel.profile
    assert profile.serie == "C"
    assert profile.moyenne == "14/20"


async def test_agent_failure_emits_error_event_and_keeps_user_message(
    app: FastAPI, client: AsyncClient, student: dict[str, str]
) -> None:
    app.dependency_overrides[get_chat_agent] = lambda: FakeAgent(fail=True)
    conv_id = await _new_conversation(client, student)
    response = await _send(client, student, conv_id, "Bonjour")
    assert response.status_code == 200
    name, data = parse_sse(response.text)[-1]
    assert name == "error"
    assert data["code"] == "service_unavailable"

    messages = (await client.get(f"{URL}/{conv_id}", headers=student)).json()["messages"]
    assert [m["role"] for m in messages] == ["user"]


async def test_agent_not_started_gives_503(client: AsyncClient, student: dict[str, str]) -> None:
    conv_id = await _new_conversation(client, student)
    response = await _send(client, student, conv_id, "Bonjour")
    assert response.status_code == 503


async def test_conversations_are_private(
    client: AsyncClient, student: dict[str, str], agent: FakeAgent
) -> None:
    conv_id = await _new_conversation(client, student)
    other = await _login_as(client, "bachelier", "autre@example.com")
    assert (await client.get(f"{URL}/{conv_id}", headers=other)).status_code == 404
    assert (await _send(client, other, conv_id, "Bonjour")).status_code == 404
    assert (await client.delete(f"{URL}/{conv_id}", headers=other)).status_code == 404
    assert (await client.get(URL, headers=other)).json() == []


async def test_list_and_delete(
    client: AsyncClient, student: dict[str, str], agent: FakeAgent
) -> None:
    first = await _new_conversation(client, student)
    second = await _new_conversation(client, student)
    await _send(client, student, first, "Bonjour")  # la plus récemment active
    listed = (await client.get(URL, headers=student)).json()
    assert [c["id"] for c in listed] == [first, second]
    assert listed[0]["funnel_step"] == "filiere"
    assert listed[1]["funnel_step"] == "profil"

    assert (await client.delete(f"{URL}/{first}", headers=student)).status_code == 204
    assert (await client.get(f"{URL}/{first}", headers=student)).status_code == 404


@pytest.mark.parametrize("content", ["", "   ", "x" * 2001])
async def test_invalid_message_rejected(
    client: AsyncClient, student: dict[str, str], agent: FakeAgent, content: str
) -> None:
    conv_id = await _new_conversation(client, student)
    assert (await _send(client, student, conv_id, content)).status_code == 422


async def test_parent_can_chat_without_student_profile(
    client: AsyncClient, agent: FakeAgent
) -> None:
    parent = await _login_as(client, "parent", "parent@example.com")
    conv_id = await _new_conversation(client, parent)
    response = await _send(client, parent, conv_id, "Comment aider mon enfant ?")
    assert parse_sse(response.text)[-1][0] == "saved"
