import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router';

import { ApiError } from '@/shared/api/client';
import { useToast } from '@/shared/ui/Toasts';

import { chatKeys, createConversation, fromServer, streamReply, useConversation, type ConversationDetail } from './api';
import type { ChatEvent, ChatMessage, StepId } from './model';

/** Échange en cours : affiché tant que le serveur n'a pas enregistré la réponse. */
type Exchange = { conversationId: string; user: ChatMessage; reply: ChatMessage; step?: StepId };

const newId = () => crypto.randomUUID();

function applyEvent(exchange: Exchange, event: ChatEvent): Exchange {
  const reply = exchange.reply;
  switch (event.type) {
    case 'step':
      return { ...exchange, step: event.step };
    case 'sources':
      return { ...exchange, reply: { ...reply, sources: event.sources } };
    case 'token':
      return { ...exchange, reply: { ...reply, content: reply.content + event.text } };
    case 'verification':
      return { ...exchange, reply: { ...reply, unverified: event.report.issues.length > 0 } };
    case 'done':
      // La réponse finale peut différer du flux (repli après vérification) : elle fait foi.
      return { ...exchange, reply: { ...reply, content: event.answer, pending: false } };
    default:
      return exchange;
  }
}

export function useChat(conversationId: string | undefined) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const notify = useToast();
  const detail = useConversation(conversationId);
  const [exchange, setExchange] = useState<Exchange | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const busy = exchange !== null;

  const stop = useCallback(() => abortRef.current?.abort(), []);

  // Ouvrir une autre conversation (ou quitter la page) interrompt la réponse en cours.
  // Pas d'arrêt quand l'identifiant est encore indéfini : c'est le rendu intermédiaire
  // entre la création d'une conversation et la navigation vers /chat/:id.
  useEffect(() => {
    if (exchange && conversationId && exchange.conversationId !== conversationId) stop();
  }, [conversationId, exchange, stop]);
  useEffect(() => stop, [stop]);

  const send = useCallback(
    async (text: string) => {
      if (abortRef.current) return;
      const controller = new AbortController();
      abortRef.current = controller;
      const user: ChatMessage = { id: newId(), role: 'user', content: text, sources: [] };
      const reply: ChatMessage = { id: newId(), role: 'assistant', content: '', sources: [], pending: true };
      let id = conversationId;
      try {
        if (!id) {
          const created = await createConversation();
          id = created.id;
          queryClient.setQueryData<ConversationDetail>(chatKeys.detail(id), { ...created, messages: [] });
          setExchange({ conversationId: id, user, reply });
          navigate(`/chat/${id}`);
        } else {
          setExchange({ conversationId: id, user, reply });
        }
        for await (const event of streamReply(id, text, controller.signal)) {
          if (event.type === 'error') notify('error', event.message);
          setExchange((current) => (current ? applyEvent(current, event) : current));
        }
      } catch (error) {
        if (controller.signal.aborted) notify('info', 'Réponse interrompue.');
        else notify('error', error instanceof ApiError ? error.message : "L'assistant est injoignable. Réessaie dans un instant.");
      } finally {
        abortRef.current = null;
        if (id) {
          // Le serveur fait foi : on recharge la conversation enregistrée puis on retire l'échange local.
          await Promise.all([
            queryClient.invalidateQueries({ queryKey: chatKeys.detail(id) }),
            queryClient.invalidateQueries({ queryKey: chatKeys.all, exact: true }),
          ]);
        }
        setExchange(null);
      }
    },
    [conversationId, navigate, notify, queryClient],
  );

  const messages = useMemo(() => {
    const saved = (conversationId && detail.data?.messages.map(fromServer)) || [];
    return exchange && exchange.conversationId === conversationId ? [...saved, exchange.user, exchange.reply] : saved;
  }, [conversationId, detail.data, exchange]);

  return {
    conversation: conversationId ? detail.data : undefined,
    loading: Boolean(conversationId) && detail.isPending,
    notFound: detail.error instanceof ApiError && detail.error.status === 404,
    messages,
    step: (exchange?.step ?? detail.data?.funnel_step) as StepId | undefined,
    busy,
    send,
    stop,
  };
}
