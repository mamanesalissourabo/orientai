import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router';

import { ApiError } from '@/shared/api/client';

import { chatKeys, createConversation, fromServer, streamReply, useConversation, type ConversationDetail } from './api';
import type { ChatEvent, ChatMessage, StepId } from './model';

/** Échange en cours : affiché tant que le serveur n'a pas enregistré la réponse. */
type Exchange = { conversationId: string; user: ChatMessage; reply: ChatMessage; step?: StepId; saved?: boolean };

/** Échange terminé sans réponse enregistrée : l'erreur reste affichée jusqu'au prochain envoi. */
type Failure = { conversationId: string; user: ChatMessage; reply: ChatMessage };

const UNAVAILABLE =
  "L'assistant met trop de temps à répondre ou est momentanément indisponible. Réessaie dans un instant.";

function failureText(error: unknown, aborted: boolean): string {
  if (aborted) return 'Réponse interrompue.';
  if (error instanceof ApiError) return error.code === 'service_unavailable' ? UNAVAILABLE : error.message;
  return "L'assistant est injoignable. Vérifie ta connexion puis réessaie.";
}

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
    case 'saved':
      return { ...exchange, saved: true };
    default:
      return exchange;
  }
}

export function useChat(conversationId: string | undefined) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const detail = useConversation(conversationId);
  const [exchange, setExchange] = useState<Exchange | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);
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
      let outcome: Exchange | null = null;
      let problem: string | null = null;
      setFailure(null);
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
        outcome = { conversationId: id, user, reply };
        for await (const event of streamReply(id, text, controller.signal)) {
          if (event.type === 'error') problem = failureText(new ApiError(503, event.code, event.message), false);
          outcome = applyEvent(outcome, event);
          setExchange(outcome);
        }
      } catch (error) {
        problem = failureText(error, controller.signal.aborted);
      } finally {
        abortRef.current = null;
        if (id) {
          // Le serveur fait foi : on recharge la conversation enregistrée puis on retire l'échange local.
          await Promise.all([
            queryClient.invalidateQueries({ queryKey: chatKeys.detail(id) }),
            queryClient.invalidateQueries({ queryKey: chatKeys.all, exact: true }),
          ]);
        }
        if (id && !outcome?.saved) {
          const partial = outcome?.reply.content ?? '';
          setFailure({
            conversationId: id,
            user,
            reply: {
              ...reply,
              pending: false,
              error: true,
              // Début de réponse déjà reçu : conservé, suivi de la raison de l'arrêt.
              content: partial ? `${partial}\n\n*${problem ?? 'Réponse incomplète.'}*` : (problem ?? 'Réponse incomplète.'),
            },
          });
        }
        setExchange(null);
      }
    },
    [conversationId, navigate, queryClient],
  );

  const messages = useMemo(() => {
    const saved = (conversationId && detail.data?.messages.map(fromServer)) || [];
    if (exchange && exchange.conversationId === conversationId) return [...saved, exchange.user, exchange.reply];
    if (failure && failure.conversationId === conversationId) {
      // Le serveur a pu enregistrer la question avant l'échec : on ne la montre pas deux fois.
      const last = saved.at(-1);
      const userSaved = last?.role === 'user' && last.content === failure.user.content;
      return [...saved, ...(userSaved ? [] : [failure.user]), failure.reply];
    }
    return saved;
  }, [conversationId, detail.data, exchange, failure]);

  return {
    conversation: conversationId ? detail.data : undefined,
    loading: Boolean(conversationId) && detail.isPending,
    notFound: detail.error instanceof ApiError && detail.error.status === 404,
    messages,
    step: (exchange?.step ?? detail.data?.funnel_step) as StepId | undefined,
    busy,
    /** Question restée sans réponse (pour la reprendre dans la zone de saisie). */
    failedQuestion: failure && failure.conversationId === conversationId ? failure.user.content : null,
    send,
    stop,
  };
}
