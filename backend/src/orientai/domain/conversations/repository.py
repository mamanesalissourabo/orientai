"""Accès aux conversations et aux messages."""

import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from orientai.domain.conversations.models import Conversation, Message


class ConversationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_owned(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID
    ) -> Conversation | None:
        return await self._session.scalar(
            select(Conversation).where(
                Conversation.id == conversation_id, Conversation.user_id == user_id
            )
        )

    async def list_for_user(self, user_id: uuid.UUID) -> list[Conversation]:
        result = await self._session.scalars(
            select(Conversation)
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.updated_at.desc())
        )
        return list(result)

    async def messages(self, conversation_id: uuid.UUID, limit: int | None = None) -> list[Message]:
        """Messages dans l'ordre chronologique ; avec `limit`, seulement les derniers."""
        query = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.position.desc())
        )
        if limit is not None:
            query = query.limit(limit)
        return list(reversed(list(await self._session.scalars(query))))

    def add(self, item: Conversation | Message) -> None:
        self._session.add(item)

    async def delete(self, conversation: Conversation) -> None:
        # Suppression explicite des messages : ne dépend pas du support des clés
        # étrangères en cascade par le moteur (SQLite des tests).
        await self._session.execute(
            delete(Message).where(Message.conversation_id == conversation.id)
        )
        await self._session.delete(conversation)
