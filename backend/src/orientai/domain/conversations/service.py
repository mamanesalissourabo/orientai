"""Cas d'usage des conversations : création, historique, échange avec l'agent.

L'échange est diffusé événement par événement. Le message de l'étudiant est enregistré
avant l'appel à l'agent ; la réponse, ses sources, l'étape du parcours et le rapport de
vérification le sont une fois la génération terminée. Une panne (LLM injoignable…)
produit un événement `error` : l'en-tête HTTP 200 est déjà parti.
"""

import uuid
from collections.abc import AsyncIterator
from typing import Protocol

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from orientai.ai.agent import (
    AgentEvent,
    DoneEvent,
    SourcesEvent,
    TurnInput,
    VerificationEvent,
)
from orientai.ai.funnel import FunnelEngine, FunnelState
from orientai.ai.funnel import StudentProfile as FunnelProfile
from orientai.ai.llm import ChatMessage
from orientai.core.errors import NotFoundError, OrientAIError
from orientai.core.logging import get_logger
from orientai.db.base import utcnow
from orientai.domain.conversations.models import Conversation, Message, MessageRole
from orientai.domain.conversations.repository import ConversationRepository
from orientai.domain.conversations.schemas import ErrorEvent, SavedEvent
from orientai.domain.users.models import User

logger = get_logger(__name__)

DEFAULT_TITLE = "Nouvelle conversation"
TITLE_LENGTH = 60

ChatEvent = AgentEvent | ErrorEvent | SavedEvent


class ChatAgent(Protocol):
    """Ce dont le service a besoin de l'agent (remplaçable dans les tests)."""

    def run(self, turn: TurnInput) -> AsyncIterator[AgentEvent]: ...


def overlay_profile(learned: FunnelProfile, saved: FunnelProfile | None) -> FunnelProfile:
    """Le profil enregistré (saisi par l'étudiant) prime sur ce que l'agent a déduit."""
    if saved is None:
        return learned
    data = learned.model_dump()
    for name, value in saved.model_dump().items():
        if value not in (None, "", []):
            data[name] = value
    return FunnelProfile.model_validate(data)


def title_from(message: str) -> str:
    text = " ".join(message.split())
    return text if len(text) <= TITLE_LENGTH else text[: TITLE_LENGTH - 1].rstrip() + "…"


class ConversationService:
    def __init__(
        self, session: AsyncSession, funnel: FunnelEngine, *, history_turns: int = 6
    ) -> None:
        self._session = session
        self._funnel = funnel
        self._history_turns = history_turns
        self._repo = ConversationRepository(session)

    def current_step(self, conversation: Conversation) -> str:
        return self._funnel.current_step(FunnelState.model_validate(conversation.funnel)).id

    async def create(
        self, user: User, *, title: str | None = None, profile: FunnelProfile | None = None
    ) -> Conversation:
        conversation = Conversation(
            id=uuid.uuid4(),
            user_id=user.id,
            title=title or DEFAULT_TITLE,
            funnel=FunnelState(profile=profile or FunnelProfile()).model_dump(mode="json"),
        )
        self._repo.add(conversation)
        await self._session.commit()
        return conversation

    async def list_for(self, user: User) -> list[Conversation]:
        return await self._repo.list_for_user(user.id)

    async def get(self, user: User, conversation_id: uuid.UUID) -> Conversation:
        conversation = await self._repo.get_owned(conversation_id, user.id)
        if conversation is None:
            raise NotFoundError("Conversation introuvable")
        return conversation

    async def messages(self, conversation: Conversation) -> list[Message]:
        return await self._repo.messages(conversation.id)

    async def delete(self, user: User, conversation_id: uuid.UUID) -> None:
        conversation = await self.get(user, conversation_id)
        await self._repo.delete(conversation)
        await self._session.commit()

    async def exchange(
        self,
        conversation: Conversation,
        content: str,
        agent: ChatAgent,
        *,
        saved_profile: FunnelProfile | None = None,
    ) -> AsyncIterator[ChatEvent]:
        """Enregistre le message, diffuse la réponse de l'agent puis l'enregistre."""
        history = await self._repo.messages(conversation.id, limit=2 * self._history_turns)
        state = FunnelState.model_validate(conversation.funnel)
        state.profile = overlay_profile(state.profile, saved_profile)
        turn = TurnInput(
            message=content,
            history=[ChatMessage(role=m.role.value, content=m.content) for m in history],
            funnel=state,
        )

        self._repo.add(
            Message(
                conversation_id=conversation.id,
                position=self._next_position(conversation),
                role=MessageRole.USER,
                content=content,
            )
        )
        if conversation.title == DEFAULT_TITLE:
            conversation.title = title_from(content)
        await self._session.commit()

        sources: list[BaseModel] = []
        verification: dict[str, object] | None = None
        done: DoneEvent | None = None
        try:
            async for event in agent.run(turn):
                if isinstance(event, SourcesEvent):
                    sources = list(event.sources)
                elif isinstance(event, VerificationEvent):
                    verification = event.report.model_dump(mode="json")
                elif isinstance(event, DoneEvent):
                    done = event
                yield event
        except OrientAIError as exc:
            logger.warning("chat.agent_error", code=exc.code, error=exc.message)
            yield ErrorEvent(code=exc.code, message=exc.message)
            return
        except Exception:
            logger.exception("chat.agent_crash")
            yield ErrorEvent(code="internal_error", message="Une erreur inattendue est survenue")
            return

        if done is None:  # contrat de l'agent : toujours un DoneEvent en fin de tour
            yield ErrorEvent(code="internal_error", message="Réponse incomplète")
            return
        reply = Message(
            id=uuid.uuid4(),
            conversation_id=conversation.id,
            position=self._next_position(conversation),
            role=MessageRole.ASSISTANT,
            content=done.answer,
            sources=[s.model_dump(mode="json") for s in sources],
            funnel_step=self._funnel.current_step(done.funnel).id,
            intent=done.intent,
            verification=verification,
        )
        self._repo.add(reply)
        conversation.funnel = done.funnel.model_dump(mode="json")
        conversation.updated_at = utcnow()  # remonte la conversation dans la liste
        await self._session.commit()
        yield SavedEvent(message_id=reply.id)

    @staticmethod
    def _next_position(conversation: Conversation) -> int:
        position = conversation.message_count
        conversation.message_count = position + 1
        return position
