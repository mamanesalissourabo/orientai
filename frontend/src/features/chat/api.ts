import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api, toApiError, unwrap, type Schemas } from '@/shared/api/client';
import { authFetch } from '@/shared/api/session';
import { readSSE } from '@/shared/api/sse';

import { decodeEvent, type ChatEvent, type ChatMessage, type SourceRef } from './model';

export type Conversation = Schemas['ConversationRead'];
export type ConversationDetail = Schemas['ConversationDetail'];

export const chatKeys = {
  all: ['conversations'] as const,
  detail: (id: string) => ['conversations', id] as const,
};

export function useConversations() {
  return useQuery({
    queryKey: chatKeys.all,
    queryFn: () => unwrap(api.GET('/api/v1/chat/conversations')),
  });
}

export function useConversation(id: string | undefined) {
  return useQuery({
    queryKey: chatKeys.detail(id ?? ''),
    queryFn: () => unwrap(api.GET('/api/v1/chat/conversations/{conversation_id}', { params: { path: { conversation_id: id! } } })),
    enabled: Boolean(id),
  });
}

export const createConversation = () => unwrap(api.POST('/api/v1/chat/conversations', { body: {} }));

export function useDeleteConversation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(api.DELETE('/api/v1/chat/conversations/{conversation_id}', { params: { path: { conversation_id: id } } })),
    onSuccess: (_, id) => {
      queryClient.removeQueries({ queryKey: chatKeys.detail(id) });
      return queryClient.invalidateQueries({ queryKey: chatKeys.all, exact: true });
    },
  });
}

/** Envoie un message et restitue les événements de la réponse au fil de l'eau. */
export async function* streamReply(conversationId: string, content: string, signal: AbortSignal): AsyncGenerator<ChatEvent> {
  const response = await authFetch(
    new Request(`/api/v1/chat/conversations/${conversationId}/messages`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: JSON.stringify({ content }),
      credentials: 'same-origin',
      signal,
    }),
  );
  if (!response.ok || !response.body) {
    throw toApiError(response.status, await response.json().catch(() => null));
  }
  for await (const { event, data } of readSSE(response.body)) {
    const decoded = decodeEvent(event, data);
    if (decoded) yield decoded;
  }
}

/** Message enregistré par le serveur → message affiché. */
export function fromServer(message: Schemas['MessageRead']): ChatMessage {
  const issues = (message.verification as { issues?: unknown[] } | null)?.issues;
  return {
    id: message.id,
    role: message.role === 'user' ? 'user' : 'assistant',
    content: message.content,
    sources: (message.sources ?? []) as SourceRef[],
    unverified: Boolean(issues?.length),
  };
}
