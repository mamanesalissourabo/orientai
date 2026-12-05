import { AlertTriangle, ArrowLeft, Building2, CheckCircle2, CircleHelp, ExternalLink, MapPin, MessageSquare, XCircle } from 'lucide-react';
import type { ReactNode } from 'react';
import { Link, useNavigate, useParams } from 'react-router';

import { useCurrentUser } from '@/features/auth/AuthProvider';
import { ApiError } from '@/shared/api/client';
import { Loading, LoadError, PageShell } from '@/shared/ui/Page';

import { useOpportunity, useSavedOpportunities, type OpportunityDetail } from './api';
import { EligibilityBadge, KeyDateLine, SaveButton } from './components';
import { formatDate, kindLabel, LEVELS, missingLabel, statusInfo } from './labels';

function Block({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mb-8">
      <h2 className="fs-5 fw-bold text-gray-900 mb-3">{title}</h2>
      <div className="text-gray-800 fs-6 kt-prewrap">{children}</div>
    </section>
  );
}

/** Verdict d'éligibilité calculé d'après le profil, avec ce qui reste à vérifier soi-même. */
function EligibilityPanel({ eligibility }: { eligibility: NonNullable<OpportunityDetail['eligibility']> }) {
  const { status, reasons, missing, to_confirm } = eligibility;
  const tone = status === 'eligible' ? 'success' : status === 'non_eligible' ? 'danger' : 'warning';
  const Icon = status === 'eligible' ? CheckCircle2 : status === 'non_eligible' ? XCircle : CircleHelp;
  const headline = {
    eligible: 'Ton profil remplit les critères vérifiables',
    non_eligible: 'Ton profil ne remplit pas certains critères',
    incomplet: 'Il manque des informations pour conclure',
  }[status];

  return (
    <div className={`rounded border border-${tone} border-dashed bg-light-${tone} p-5 mb-8`}>
      <div className={`d-flex align-items-center gap-2 fw-bold fs-5 text-${tone} mb-2`}>
        <Icon size={20} /> {headline}
      </div>
      {reasons.length > 0 && (
        <ul className="mb-2 text-gray-800">{reasons.map((r) => <li key={r}>{r}</li>)}</ul>
      )}
      {missing.length > 0 && (
        <div className="text-gray-800 mb-2">
          Renseigne {missing.map(missingLabel).join(', ')} dans <Link to="/profil" className="fw-semibold">ton profil</Link>.
        </div>
      )}
      {to_confirm.length > 0 && (
        <>
          <div className="fw-semibold text-gray-800 mt-3 mb-1">À vérifier toi-même :</div>
          <ul className="mb-0 text-gray-700">{to_confirm.map((c) => <li key={c}>{c}</li>)}</ul>
        </>
      )}
    </div>
  );
}

/** Critères bruts (vue parent, ou complément pour le bachelier). */
function CriteriaList({ criteria }: { criteria: OpportunityDetail['criteria'] }) {
  const items = [
    criteria.min_average !== null && `Moyenne minimale : ${String(Number(criteria.min_average)).replace('.', ',')}/20`,
    criteria.series.length > 0 && `Séries admises : ${criteria.series.join(', ')}`,
    criteria.current_year_bac && "Bac de l'année en cours",
    criteria.max_age !== null && `Âge maximum : ${criteria.max_age} ans`,
    criteria.nationalities.length > 0 && `Nationalité : ${criteria.nationalities.join(', ')}`,
    ...criteria.other_conditions,
  ].filter((x): x is string => Boolean(x));
  if (items.length === 0) return <span className="text-muted">Aucun critère particulier publié par la source.</span>;
  return <ul className="mb-0">{items.map((i) => <li key={i}>{i}</li>)}</ul>;
}

function Detail({ o, isStudent }: { o: OpportunityDetail; isStudent: boolean }) {
  const navigate = useNavigate();
  const saved = useSavedOpportunities(isStudent);
  const tracked = saved.data?.find((s) => s.opportunity.slug === o.slug);
  const askAssistant = () =>
    navigate('/chat', { state: { prompt: `Peux-tu m'aider à préparer ma candidature : ${o.title} (${o.provider}) ?` } });

  return (
    <>
      <div className="d-flex flex-wrap gap-2 mb-3">
        <span className={`badge fs-7 ${o.kind === 'concours' ? 'badge-light-info' : 'badge-light-primary'}`}>{kindLabel(o.kind)}</span>
        <EligibilityBadge eligibility={o.eligibility} />
        {tracked && <span className={`badge fs-7 ${statusInfo(tracked.status).badge}`}>Suivi : {statusInfo(tracked.status).label}</span>}
      </div>
      <div className="d-flex flex-column gap-1 fs-6 mb-6">
        <span className="d-inline-flex align-items-center gap-1 text-gray-700">
          <MapPin size={16} /> {o.destination ?? 'Toutes destinations'}
          {o.levels.length > 0 && <span className="text-muted"> · {o.levels.map((l) => LEVELS[l]).join(', ')}</span>}
        </span>
        <KeyDateLine keyDate={o.key_date} />
      </div>

      <div className="d-flex flex-wrap gap-2 mb-8">
        {isStudent && <SaveButton slug={o.slug} saved={Boolean(tracked)} />}
        {o.url && (
          <a href={o.url} target="_blank" rel="noreferrer noopener" className="btn btn-sm btn-light">
            <ExternalLink size={16} /> Site officiel
          </a>
        )}
        {o.institution_slug && (
          <Link to={`/catalogue/${o.institution_slug}`} className="btn btn-sm btn-light">
            <Building2 size={16} /> Voir l'établissement
          </Link>
        )}
        <button type="button" className="btn btn-sm btn-light-primary" onClick={askAssistant}>
          <MessageSquare size={16} /> En parler à l'assistant
        </button>
      </div>

      {o.freshness.stale && (
        <div className="alert alert-warning d-flex align-items-center gap-2">
          <AlertTriangle size={18} /> Fiche vérifiée le {formatDate(o.freshness.verified_on)} : des informations ont pu changer depuis.
        </div>
      )}

      {o.eligibility && <EligibilityPanel eligibility={o.eligibility} />}

      {o.description && <Block title="En bref">{o.description}</Block>}
      {o.coverage && <Block title="Ce qui est pris en charge">{o.coverage}</Block>}
      <Block title="Conditions"><CriteriaList criteria={o.criteria} /></Block>
      {o.procedure && <Block title="Comment candidater">{o.procedure}</Block>}
      {o.calendar_note && <Block title="Calendrier">{o.calendar_note}</Block>}

      <section className="border-top border-gray-200 pt-5 text-gray-600 fs-7">
        <div>
          Source :{' '}
          {o.source.url ? (
            <a href={o.source.url} target="_blank" rel="noreferrer noopener" className="fw-semibold">{o.source.title}</a>
          ) : (
            <span className="fw-semibold">{o.source.title}</span>
          )}
          {o.source.publisher && ` — ${o.source.publisher}`}
        </div>
        <div>Consultée le {formatDate(o.source.consulted_on)} · fiche vérifiée le {formatDate(o.freshness.verified_on)}</div>
      </section>
    </>
  );
}

export function OpportunityDetailPage() {
  const { slug = '' } = useParams();
  const user = useCurrentUser();
  const isStudent = user.roles.includes('bachelier');
  const query = useOpportunity(slug);
  const notFound = query.error instanceof ApiError && query.error.status === 404;

  const back = (
    <Link to="/bourses" className="btn btn-sm btn-light">
      <ArrowLeft size={16} /> <span className="d-none d-sm-inline">Toutes les opportunités</span>
    </Link>
  );

  return (
    <PageShell title={query.data?.title ?? 'Bourses & concours'} subtitle={query.data?.provider} actions={back}>
      {query.isPending && <Loading />}
      {notFound && <LoadError message="Cette opportunité est introuvable : elle a peut-être été retirée." />}
      {query.isError && !notFound && <LoadError />}
      {query.data && <Detail o={query.data} isStudent={isStudent} />}
    </PageShell>
  );
}
