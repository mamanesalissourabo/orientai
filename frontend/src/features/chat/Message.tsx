import { AlertTriangle, Copy, FileText, RotateCcw, Wrench } from 'lucide-react';
import type { ReactNode } from 'react';
import Markdown from 'react-markdown';

import { useCurrentUser } from '@/features/auth/AuthProvider';
import { BrandLogo, InitialsAvatar } from '@/shared/ui/Avatar';
import { useToast } from '@/shared/ui/Toasts';

import type { ChatMessage, SourceRef } from './model';

// Liens produits par le modèle : ouverts dans un nouvel onglet, sans transmettre la page d'origine.
const MARKDOWN_COMPONENTS = {
  a: ({ href, children }: { href?: string; children?: ReactNode }) => (
    <a href={href} target="_blank" rel="noopener noreferrer nofollow">
      {children}
    </a>
  ),
};

function Sources({ sources }: { sources: SourceRef[] }) {
  if (!sources.length) return null;
  return (
    <div className="kt-ai-sources mt-3">
      <div className="fs-8 fw-semibold text-muted text-uppercase mb-2">Sources</div>
      <div className="d-flex flex-wrap gap-2">
        {sources.map((source) => {
          const Icon = source.kind === 'outil' ? Wrench : FileText;
          return (
            <span key={`${source.kind}-${source.label}`} className="badge badge-light fw-semibold d-inline-flex align-items-center gap-1 text-start text-wrap" title={source.file ?? undefined}>
              <Icon size={12} className="flex-shrink-0" />
              {source.label}
              {source.country && <span className="text-muted fw-normal">· {source.country}</span>}
            </span>
          );
        })}
      </div>
    </div>
  );
}

/**
 * Un message. Le Markdown est rendu sans HTML brut (react-markdown n'interprète pas
 * les balises) : une réponse du modèle ne peut pas injecter de script.
 */
/** Ce que fait l'assistant avant le premier mot (sur un petit GPU, cela peut durer une minute). */
function waitingText(sources: SourceRef[]): string {
  if (!sources.length) return 'Analyse de ta question…';
  return `Rédaction à partir de ${sources.length} source${sources.length > 1 ? 's' : ''}…`;
}

export function Message({ message, onRetry }: { message: ChatMessage; onRetry?: () => void }) {
  const user = useCurrentUser();
  const notify = useToast();
  const { role, content, pending, error, sources, unverified } = message;

  if (role === 'user') {
    return (
      <div className="d-flex justify-content-end mb-8">
        <div className="d-flex flex-column align-items-end mw-100">
          <div className="d-flex align-items-center mb-2">
            <span className="fs-6 fw-bold text-gray-900">Toi</span>
            <InitialsAvatar name={user.full_name} size={35} className="ms-3" />
          </div>
          <div className="kt-ai-bubble kt-ai-bubble-user">{content}</div>
        </div>
      </div>
    );
  }

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(content);
      notify('success', 'Réponse copiée.');
    } catch {
      notify('error', 'Copie impossible.');
    }
  };

  return (
    <div className="d-flex justify-content-start mb-8">
      <div className="d-flex flex-column align-items-start mw-100">
        <div className="d-flex align-items-center mb-2">
          <span className="me-3">
            <BrandLogo size={35} />
          </span>
          <span className="fs-6 fw-bold text-gray-900">OrientAI</span>
        </div>

        {pending && !content ? (
          <div className="kt-ai-bubble kt-ai-bubble-bot d-flex align-items-center gap-3" role="status">
            <span className="kt-ai-typing" aria-hidden="true">
              <span />
              <span />
              <span />
            </span>
            <span className="fs-7 text-muted">{waitingText(sources)}</span>
          </div>
        ) : (
          <div className={`kt-ai-bubble kt-ai-bubble-bot kt-ai-markdown ${error ? 'kt-ai-bubble-error' : ''}`}>
            <Markdown components={MARKDOWN_COMPONENTS}>{content}</Markdown>
            {pending && <span className="kt-ai-caret" />}
            {!pending && !error && <Sources sources={sources} />}
          </div>
        )}

        {!pending && (
          <div className="d-flex align-items-center gap-2 mt-2">
            <button type="button" className="btn btn-sm btn-icon btn-active-light-primary w-30px h-30px" title="Copier la réponse" onClick={copy}>
              <Copy size={15} />
            </button>
            {error && onRetry && (
              <button type="button" className="btn btn-sm btn-light-primary py-1 px-3 d-inline-flex align-items-center gap-1" onClick={onRetry}>
                <RotateCcw size={14} /> Reprendre ma question
              </button>
            )}
            {unverified && (
              <span className="badge badge-light-warning d-inline-flex align-items-center gap-1" title="Certaines informations n'ont pas pu être rapprochées des sources : vérifie-les auprès de l'organisme concerné.">
                <AlertTriangle size={12} /> À vérifier
              </span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
