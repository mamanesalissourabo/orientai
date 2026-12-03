"""Module conversations : échanges avec l'assistant, historique et traçabilité."""

from orientai.domain.conversations.models import Conversation, Message, MessageRole
from orientai.domain.conversations.service import ChatAgent, ChatEvent, ConversationService

__all__ = [
    "ChatAgent",
    "ChatEvent",
    "Conversation",
    "ConversationService",
    "Message",
    "MessageRole",
]
