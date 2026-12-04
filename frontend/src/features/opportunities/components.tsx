import { Bookmark, BookmarkCheck, CalendarClock, MapPin } from 'lucide-react';
import { Link } from 'react-router';

import { ApiError } from '@/shared/api/client';
import { useToast } from '@/shared/ui/Toasts';

import { useSaveOpportunity, useUnsaveOpportunity, type Eligibility, type Opportunity } from './api';
import { countdown, ELIGIBILITY, formatDate, kindLabel, LEVELS, statusInfo } from './labels';

export function EligibilityBadge({ eligibility }: { eligibility: Eligibility | null | undefined }) {
  if (!eligibility) return null;
  const { label, badge } = ELIGIBILITY[eligibility.status];
  return <span className={`badge ${badge} fs-8 fw-semibold`}>{label}</span>;
}

/** Date clé : compte à rebours si elle est à venir, sinon rappel que la session suivante reste à confirmer. */
export function KeyDateLine({ keyDate, className = '' }: { keyDate: Opportunity['key_date']; className?: string }) {
  if (!keyDate) {
    return (
      <span className={`d-inline-flex align-items-center gap-1 text-muted ${className}`}>
        <CalendarClock size={14} /> Calendrier à confirmer
      </span>
    );
  }
  const label = keyDate.label ?? 'Date clé';
  if (keyDate.passed) {
    return (
      <span className={`d-inline-flex align-items-center gap-1 text-muted ${className}`} title={`${label} : ${formatDate(keyDate.date)}`}>
        <CalendarClock size={14} /> Dernière session : {formatDate(keyDate.date)} · prochaine à confirmer
      </span>
    );
  }
  const soon = countdown(keyDate.date);
  return (
    <span className={`d-inline-flex align-items-center gap-1 fw-semibold text-warning ${className}`}>
      <CalendarClock size={14} /> {label} : {formatDate(keyDate.date)}{soon && ` (${soon})`}
    </span>
  );
}

/** Ajoute ou retire l'opportunité du suivi du bachelier. */
export function SaveButton({ slug, saved, compact = false }: { slug: string; saved: boolean; compact?: boolean }) {
  const save = useSaveOpportunity();
  const unsave = useUnsaveOpportunity();
  const notify = useToast();
  const busy = save.isPending || unsave.isPending;

  const toggle = async () => {
    try {
      if (saved) {
        await unsave.mutateAsync(slug);
        notify('info', 'Retirée de ton suivi.');
      } else {
        await save.mutateAsync({ slug, status: 'interesse', notes: null });
        notify('success', 'Ajoutée à ton suivi.');
      }
    } catch (error) {
      notify('error', error instanceof ApiError ? error.message : 'Action impossible pour le moment.');
    }
  };

  const Icon = saved ? BookmarkCheck : Bookmark;
  const label = saved ? 'Retirer du suivi' : 'Suivre';
  return (
    <button
      type="button"
      className={`btn ${compact ? 'btn-icon btn-sm' : 'btn-sm'} ${saved ? 'btn-light-primary' : 'btn-light'}`}
      onClick={toggle}
      disabled={busy}
      aria-pressed={saved}
      title={label}
      aria-label={compact ? label : undefined}
    >
      <Icon size={16} />
      {!compact && <span className="ms-1">{saved ? 'Suivie' : 'Suivre'}</span>}
    </button>
  );
}

type CardProps = {
  opportunity: Opportunity;
  /** undefined : l'utilisateur ne peut pas suivre (parent, admin). */
  saved?: boolean;
  status?: Parameters<typeof statusInfo>[0];
  /** Sans cadre, quand la carte est déjà dans un conteneur encadré. */
  bare?: boolean;
};

export function OpportunityCard({ opportunity: o, saved, status, bare = false }: CardProps) {
  return (
    <div className={`${bare ? '' : 'kt-opp-card'} h-100 d-flex flex-column`}>
      <div className="d-flex align-items-start gap-2 mb-2">
        <div className="d-flex flex-wrap gap-2 flex-grow-1">
          <span className={`badge fs-8 ${o.kind === 'concours' ? 'badge-light-info' : 'badge-light-primary'}`}>{kindLabel(o.kind)}</span>
          <EligibilityBadge eligibility={o.eligibility} />
          {status && <span className={`badge fs-8 ${statusInfo(status).badge}`}>{statusInfo(status).label}</span>}
        </div>
        {saved !== undefined && <SaveButton slug={o.slug} saved={saved} compact />}
      </div>
      <Link to={`/bourses/${o.slug}`} className="fs-5 fw-bold text-gray-900 text-hover-primary mb-1">
        {o.title}
      </Link>
      <div className="text-gray-600 fs-7 mb-3">{o.provider}</div>
      <div className="d-flex flex-column gap-1 fs-7 mt-auto">
        <span className="d-inline-flex align-items-center gap-1 text-gray-700">
          <MapPin size={14} /> {o.destination ?? 'Toutes destinations'}
          {o.levels.length > 0 && <span className="text-muted"> · {o.levels.map((l) => LEVELS[l]).join(', ')}</span>}
        </span>
        <KeyDateLine keyDate={o.key_date} />
      </div>
    </div>
  );
}
