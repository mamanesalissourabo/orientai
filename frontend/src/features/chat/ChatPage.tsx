import { ArrowRight, Compass, GraduationCap, Landmark, UserRound, Wallet } from 'lucide-react';
import { useEffect, useRef } from 'react';
import { Link, Navigate, useLocation, useNavigate, useParams } from 'react-router';

import { useCurrentUser } from '@/features/auth/AuthProvider';
import { useStudentProfile } from '@/features/profile/api';

import { useToast } from '@/shared/ui/Toasts';

import { Composer, type ComposerHandle } from './Composer';
import { FunnelProgress } from './FunnelProgress';
import { Message } from './Message';
import { useChat } from './useChat';

// Amorces de conversation : des questions, jamais des affirmations.
const STARTERS = [
  { icon: Compass, title: "Je ne sais pas quoi faire après le bac", prompt: "Je viens d'avoir mon bac et je ne sais pas quelle filière choisir. Tu peux m'aider ?" },
  { icon: GraduationCap, title: 'Quelles études avec ma série ?', prompt: 'Quelles études puis-je faire avec ma série de bac ?' },
  { icon: Wallet, title: 'Trouver une bourse', prompt: 'Quelles bourses existent pour un bachelier nigérien ?' },
  { icon: Landmark, title: 'Les concours au Niger', prompt: 'Quels concours puis-je passer au Niger après le bac ?' },
];

/** Invite un bachelier au profil peu rempli à le compléter avant de commencer. */
function ProfileNudge() {
  const user = useCurrentUser();
  const profile = useStudentProfile(user.roles.includes('bachelier'));
  const completion = profile.data?.completion;
  if (completion === undefined || completion >= 50) return null;
  return (
    <Link to="/profil" className="kt-ai-persona text-start mb-6 kt-nudge">
      <span className="symbol symbol-40px">
        <span className="symbol-label bg-light-primary"><UserRound size={20} strokeWidth={1.8} className="text-primary" /></span>
      </span>
      <span className="d-flex flex-column flex-grow-1 min-w-0">
        <span className="fs-6 fw-semibold text-gray-900">Complète ton profil ({completion} %)</span>
        <span className="fs-7 text-muted">Série, moyenne, matières préférées : l'assistant te conseillera mieux.</span>
      </span>
      <ArrowRight size={18} className="text-primary flex-shrink-0" />
    </Link>
  );
}

export function ChatPage() {
  const { conversationId } = useParams();
  const { conversation, loading, notFound, messages, step, busy, failedQuestion, send, stop } = useChat(conversationId);
  const notify = useToast();
  const composerRef = useRef<ComposerHandle>(null);
  const threadRef = useRef<HTMLDivElement>(null);
  const hasMessages = messages.length > 0;
  const lastContent = messages.at(-1)?.content;

  // Le dernier message reste visible, y compris pendant la réception de la réponse.
  useEffect(() => {
    const el = threadRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages.length, lastContent]);

  // Question préparée depuis une autre page (ex. fiche d'une bourse) : proposée, jamais envoyée d'office.
  const location = useLocation();
  const navigate = useNavigate();
  const preset = (location.state as { prompt?: string } | null)?.prompt;
  useEffect(() => {
    if (!preset) return;
    composerRef.current?.setText(preset);
    navigate(location.pathname, { replace: true, state: null });
  }, [preset, location.pathname, navigate]);

  useEffect(() => {
    if (notFound) notify('warning', 'Cette conversation est introuvable.');
  }, [notFound, notify]);

  if (notFound) return <Navigate to="/chat" replace />;

  return (
    <div className="card kt-ai-card kt-ai-main flex-grow-1">
      <div className="card-header border-0 pt-5 kt-ai-aside-head flex-nowrap">
        <div className="card-title min-w-0 flex-column align-items-start">
          <h1 className="fs-2 fw-semibold text-gray-900 mb-0 text-truncate mw-100">{conversation?.title ?? 'Nouvelle conversation'}</h1>
        </div>
        <div className="card-toolbar">
          <FunnelProgress step={step} />
        </div>
      </div>

      <div className="card-body d-flex flex-column">
        <div className={`kt-ai-stage ${hasMessages || loading ? 'kt-ai-active' : ''}`}>
          {loading && (
            <div className="kt-ai-thread d-flex align-items-center justify-content-center">
              <span className="spinner-border text-primary" role="status" aria-label="Chargement de la conversation" />
            </div>
          )}

          {!loading && !hasMessages && <ProfileNudge />}

          {!loading && !hasMessages && (
            <div className="text-center mb-10">
              <h2 className="fw-bold text-gray-900 kt-ai-hero-title mb-3">Construisons ton orientation</h2>
              <div className="fs-4 text-gray-600">
                Pose ta question ou choisis une piste. Je m'appuie sur des sources vérifiées et je te les cite.
              </div>
            </div>
          )}

          {hasMessages && (
            <div className="kt-ai-thread" ref={threadRef} aria-live="polite">
              <div className="kt-ai-thread-inner">
                {messages.map((m) => (
                  <Message
                    key={m.id}
                    message={m}
                    onRetry={m.error && failedQuestion ? () => composerRef.current?.setText(failedQuestion) : undefined}
                  />
                ))}
              </div>
            </div>
          )}

          <Composer ref={composerRef} busy={busy} onSend={send} onStop={stop} />

          {!loading && !hasMessages && (
            <div className="row g-4 mt-6">
              {STARTERS.map(({ icon: Icon, title, prompt }) => (
                <div className="col-12 col-md-6" key={title}>
                  <button type="button" className="kt-ai-persona w-100 text-start bg-transparent" onClick={() => composerRef.current?.setText(prompt)}>
                    <span className="symbol symbol-40px">
                      <span className="symbol-label bg-light-primary">
                        <Icon size={20} strokeWidth={1.8} className="text-primary" />
                      </span>
                    </span>
                    <span className="fs-6 fw-semibold text-gray-900">{title}</span>
                  </button>
                </div>
              ))}
            </div>
          )}

          {!hasMessages && (
            <div className="text-center text-gray-600 fs-7 mt-10">
              OrientAI peut se tromper : vérifie toujours les dates et montants auprès des organismes officiels.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
