import { Search, Trash2 } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router';

import { useCurrentUser } from '@/features/auth/AuthProvider';
import { ApiError } from '@/shared/api/client';
import { ConfirmDialog } from '@/shared/ui/Modal';
import { Loading, LoadError, PageShell } from '@/shared/ui/Page';
import { useToast } from '@/shared/ui/Toasts';

import {
  useOpportunities, useSavedOpportunities, useSaveOpportunity, useUnsaveOpportunity,
  type ApplicationStatus, type OpportunityFilters, type OpportunityKind, type SavedOpportunity,
} from './api';
import { OpportunityCard } from './components';
import { KINDS, STATUSES } from './labels';

const DESTINATIONS = ['Niger', 'Maroc', 'Sénégal', 'Tunisie', 'Algérie', 'Turquie', 'Chine', 'France'];

function useDebounced<T>(value: T, delay = 300): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return debounced;
}

function Explorer({ isStudent, savedSlugs }: { isStudent: boolean; savedSlugs: Set<string> }) {
  const [params, setParams] = useSearchParams();
  const kind = (params.get('type') as OpportunityKind | null) ?? undefined;
  const destination = params.get('pays') ?? undefined;
  const upcoming = params.get('a_venir') === '1';
  const eligibleOnly = params.get('eligible') === '1';
  const [text, setText] = useState(params.get('q') ?? '');
  const q = useDebounced(text.trim());

  const setParam = (name: string, value: string | null) =>
    setParams((p) => {
      const next = new URLSearchParams(p);
      if (value) next.set(name, value);
      else next.delete(name);
      return next;
    }, { replace: true });

  useEffect(() => setParam('q', q || null), [q]); // eslint-disable-line react-hooks/exhaustive-deps

  const filters: OpportunityFilters = { kind, destination, upcoming: upcoming || undefined, q: q || undefined };
  const query = useOpportunities(filters);
  // « Éligible » : on garde aussi les profils incomplets, pour ne rien cacher à tort.
  const items = (query.data ?? []).filter((o) => !eligibleOnly || o.eligibility?.status !== 'non_eligible');

  return (
    <>
      <div className="d-flex flex-column flex-md-row gap-3 mb-4">
        <div className="position-relative flex-grow-1">
          <Search size={16} className="position-absolute top-50 translate-middle-y ms-4 text-gray-500" />
          <input
            type="search"
            className="form-control form-control-solid ps-12"
            placeholder="Rechercher : Maroc, médecine, ANAB…"
            aria-label="Rechercher une bourse ou un concours"
            value={text}
            maxLength={100}
            onChange={(e) => setText(e.target.value)}
          />
        </div>
        <select className="form-select form-select-solid w-md-200px" aria-label="Pays d'études" value={destination ?? ''} onChange={(e) => setParam('pays', e.target.value || null)}>
          <option value="">Tous les pays</option>
          {DESTINATIONS.map((d) => <option key={d} value={d}>{d}</option>)}
        </select>
      </div>

      <div className="d-flex flex-wrap align-items-center gap-2 mb-6">
        <div className="d-flex flex-wrap gap-2" role="radiogroup" aria-label="Type">
          {[{ value: '', plural: 'Tout' }, ...KINDS].map((k) => (
            <button key={k.value} type="button" role="radio" aria-checked={(kind ?? '') === k.value} className={`btn btn-sm kt-choice ${(kind ?? '') === k.value ? 'active' : ''}`} onClick={() => setParam('type', k.value || null)}>
              {k.plural}
            </button>
          ))}
        </div>
        <span className="vr mx-1 d-none d-sm-inline-block" />
        <button type="button" aria-pressed={upcoming} className={`btn btn-sm kt-choice ${upcoming ? 'active' : ''}`} onClick={() => setParam('a_venir', upcoming ? null : '1')}>
          Date à venir
        </button>
        {isStudent && (
          <button type="button" aria-pressed={eligibleOnly} className={`btn btn-sm kt-choice ${eligibleOnly ? 'active' : ''}`} onClick={() => setParam('eligible', eligibleOnly ? null : '1')}>
            Accessibles avec mon profil
          </button>
        )}
      </div>

      {query.isPending && <Loading />}
      {query.isError && <LoadError />}
      {query.data && (
        <>
          <div className="text-gray-600 fs-7 mb-3" aria-live="polite">
            {items.length === 0 ? 'Aucun résultat.' : `${items.length} résultat${items.length > 1 ? 's' : ''}`}
          </div>
          <div className={`row g-4 ${query.isFetching ? 'opacity-75' : ''}`}>
            {items.map((o) => (
              <div className="col-12 col-md-6 col-xl-4" key={o.slug}>
                <OpportunityCard opportunity={o} saved={isStudent ? savedSlugs.has(o.slug) : undefined} />
              </div>
            ))}
          </div>
        </>
      )}
    </>
  );
}

function TrackedItem({ item }: { item: SavedOpportunity }) {
  const slug = item.opportunity.slug;
  const save = useSaveOpportunity();
  const unsave = useUnsaveOpportunity();
  const notify = useToast();
  const [notes, setNotes] = useState(item.notes ?? '');
  const [confirm, setConfirm] = useState(false);

  const update = async (status: ApplicationStatus, nextNotes: string) => {
    try {
      await save.mutateAsync({ slug, status, notes: nextNotes.trim() || null });
    } catch (error) {
      notify('error', error instanceof ApiError ? error.message : 'Enregistrement impossible.');
    }
  };

  const remove = async () => {
    setConfirm(false);
    try {
      await unsave.mutateAsync(slug);
    } catch (error) {
      notify('error', error instanceof ApiError ? error.message : 'Suppression impossible.');
    }
  };

  return (
    <div className="kt-opp-card">
      <div className="row g-4">
        <div className="col-12 col-lg-6">
          <OpportunityCard opportunity={item.opportunity} status={item.status} bare />
        </div>
        <div className="col-12 col-lg-6 d-flex flex-column gap-3">
          <div>
            <label className="form-label fw-semibold fs-7 mb-1" htmlFor={`status-${slug}`}>Où en es-tu ?</label>
            <select id={`status-${slug}`} className="form-select form-select-solid form-select-sm" value={item.status} disabled={save.isPending} onChange={(e) => update(e.target.value as ApplicationStatus, notes)}>
              {STATUSES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
            </select>
          </div>
          <div>
            <label className="form-label fw-semibold fs-7 mb-1" htmlFor={`notes-${slug}`}>Mes notes</label>
            <textarea
              id={`notes-${slug}`}
              className="form-control form-control-solid form-control-sm"
              rows={2}
              maxLength={2000}
              placeholder="Pièces à réunir, contacts, rappels…"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              // Enregistrées en quittant le champ, seulement si elles ont changé.
              onBlur={() => notes.trim() !== (item.notes ?? '') && update(item.status, notes)}
            />
          </div>
          <div className="text-end">
            <button type="button" className="btn btn-sm btn-light-danger" onClick={() => setConfirm(true)} disabled={unsave.isPending}>
              <Trash2 size={14} /> Ne plus suivre
            </button>
          </div>
        </div>
      </div>
      <ConfirmDialog
        open={confirm}
        message={`Ne plus suivre « ${item.opportunity.title} » ? Tes notes seront effacées.`}
        confirmLabel="Ne plus suivre"
        onConfirm={remove}
        onCancel={() => setConfirm(false)}
      />
    </div>
  );
}

function Tracking({ saved }: { saved: ReturnType<typeof useSavedOpportunities> }) {
  if (saved.isPending) return <Loading />;
  if (saved.isError) return <LoadError />;
  if (saved.data.length === 0) {
    return (
      <div className="text-center py-10">
        <div className="fs-4 fw-semibold text-gray-800 mb-2">Tu ne suis encore aucune opportunité</div>
        <div className="text-gray-600 mb-6">Ajoute des bourses ou des concours pour garder leurs échéances et ton avancement sous la main.</div>
        <Link to="/bourses" className="btn btn-light-primary">Explorer les opportunités</Link>
      </div>
    );
  }
  return (
    <div className="d-flex flex-column gap-4">
      {saved.data.map((item) => <TrackedItem key={item.opportunity.slug} item={item} />)}
    </div>
  );
}

export function OpportunitiesPage() {
  const user = useCurrentUser();
  const isStudent = user.roles.includes('bachelier');
  const [params, setParams] = useSearchParams();
  const tab = isStudent && params.get('vue') === 'suivi' ? 'suivi' : 'explorer';
  const saved = useSavedOpportunities(isStudent);
  const savedSlugs = useMemo(() => new Set(saved.data?.map((s) => s.opportunity.slug)), [saved.data]);

  return (
    <PageShell title="Bourses & concours" subtitle="Informations sourcées, vérifiées à la date indiquée sur chaque fiche." wide>
      {isStudent && (
        <ul className="nav nav-tabs nav-line-tabs fs-6 fw-semibold mb-6" role="tablist">
          <li className="nav-item">
            <button type="button" role="tab" aria-selected={tab === 'explorer'} className={`nav-link btn btn-link px-0 me-6 ${tab === 'explorer' ? 'active' : ''}`} onClick={() => setParams({}, { replace: true })}>
              Explorer
            </button>
          </li>
          <li className="nav-item">
            <button type="button" role="tab" aria-selected={tab === 'suivi'} className={`nav-link btn btn-link px-0 ${tab === 'suivi' ? 'active' : ''}`} onClick={() => setParams({ vue: 'suivi' }, { replace: true })}>
              Mon suivi{saved.data && saved.data.length > 0 && <span className="badge badge-light-primary ms-2">{saved.data.length}</span>}
            </button>
          </li>
        </ul>
      )}
      {tab === 'explorer' ? <Explorer isStudent={isStudent} savedSlugs={savedSlugs} /> : <Tracking saved={saved} />}
      <div className="text-gray-600 fs-7 mt-8">
        Les dates et montants changent d'une année à l'autre : confirme-les toujours auprès de l'organisme officiel avant de candidater.
      </div>
    </PageShell>
  );
}
