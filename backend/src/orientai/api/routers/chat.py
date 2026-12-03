"""Conversations avec l'assistant ; la réponse est diffusée en Server-Sent Events.

Format d'un événement :  `event: <type>` puis `data: <json>`, séparés par une ligne vide.
Types : step, sources, token, verification, done, saved, error.
"""

import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, status
from fastapi.responses import StreamingResponse

from orientai.ai.funnel import StudentProfile as FunnelProfile
from orientai.ai.funnel import get_funnel_engine
from orientai.api.dependencies import (
    ChatAgentDep,
    ConversationServiceDep,
    CurrentUserDep,
    ProfileServiceDep,
    SessionFactoryDep,
    SettingsDep,
)
from orientai.domain.conversations import Conversation, ConversationService
from orientai.domain.conversations.schemas import (
    ConversationCreate,
    ConversationDetail,
    ConversationRead,
    MessageCreate,
    MessageRead,
)
from orientai.domain.profiles import ProfileService, to_funnel_profile
from orientai.domain.users import Role, User

router = APIRouter(prefix="/chat/conversations", tags=["chat"])

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",  # désactive la mise en tampon des proxys (nginx, Caddy)
}


def _read(conversation: Conversation, conversations: ConversationService) -> ConversationRead:
    return ConversationRead(
        id=conversation.id,
        title=conversation.title,
        funnel_step=conversations.current_step(conversation),
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
    )


async def _saved_profile(user: User, profiles: ProfileService) -> FunnelProfile | None:
    """Profil enregistré du bachelier, converti pour l'agent (None pour un parent)."""
    if not user.has_role(Role.BACHELIER):
        return None
    return to_funnel_profile(await profiles.get_student(user.id))


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_conversation(
    data: ConversationCreate,
    user: CurrentUserDep,
    conversations: ConversationServiceDep,
    profiles: ProfileServiceDep,
) -> ConversationRead:
    profile = await _saved_profile(user, profiles)
    conversation = await conversations.create(user, title=data.title, profile=profile)
    return _read(conversation, conversations)


@router.get("")
async def list_conversations(
    user: CurrentUserDep, conversations: ConversationServiceDep
) -> list[ConversationRead]:
    return [_read(c, conversations) for c in await conversations.list_for(user)]


@router.get("/{conversation_id}")
async def read_conversation(
    conversation_id: uuid.UUID, user: CurrentUserDep, conversations: ConversationServiceDep
) -> ConversationDetail:
    conversation = await conversations.get(user, conversation_id)
    messages = await conversations.messages(conversation)
    return ConversationDetail(
        **_read(conversation, conversations).model_dump(),
        messages=[MessageRead.model_validate(m) for m in messages],
    )


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID, user: CurrentUserDep, conversations: ConversationServiceDep
) -> None:
    await conversations.delete(user, conversation_id)


@router.post(
    "/{conversation_id}/messages",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}, "description": "Flux SSE"}},
)
async def send_message(
    conversation_id: uuid.UUID,
    data: MessageCreate,
    user: CurrentUserDep,
    conversations: ConversationServiceDep,
    agent: ChatAgentDep,
    session_factory: SessionFactoryDep,
    settings: SettingsDep,
) -> StreamingResponse:
    # Vérifié AVANT de diffuser : une conversation d'autrui donne un vrai 404.
    await conversations.get(user, conversation_id)

    async def events() -> AsyncIterator[str]:
        # Session propre au flux : la réponse dure plus longtemps que la requête.
        async with session_factory() as session:
            service = ConversationService(
                session, get_funnel_engine(), history_turns=settings.llm_history_turns
            )
            conversation = await service.get(user, conversation_id)
            profile = await _saved_profile(user, ProfileService(session))
            async for event in service.exchange(
                conversation, data.content, agent, saved_profile=profile
            ):
                yield f"event: {event.type}\ndata: {event.model_dump_json()}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream", headers=SSE_HEADERS)
