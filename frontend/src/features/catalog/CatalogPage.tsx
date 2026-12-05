import type { InfiniteData, UseInfiniteQueryResult } from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { useSearchParams } from 'react-router';

import { useCurrentUser } from '@/features/auth/AuthProvider';
import { useStudentProfile } from '@/features/profile/api';
import { useUrlParams, useUrlSearch } from '@/shared/hooks/useUrlParams';
import { Loading, LoadError, PageShell } from '@/shared/ui/Page';
import { SearchInput } from '@/shared/ui/SearchInput';
import { Spinner } from '@/shared/ui/Spinner';

import { useCities, useInstitutions, usePrograms, useRegions, type InstitutionType, type ProgramLevel } from './api';
import { InstitutionCard, ProgramCard } from './components';
import { COUNTRIES, GEO_FILTER, INSTITUTION_TYPES, LEVELS, REGIONS } from './labels';

/** Liste paginée : résultats, puis « Voir plus » tant que le serveur en renvoie. */
function PagedGrid<T>({ query, render, empty }: { query: UseInfiniteQueryResult<InfiniteData<T[]>>; render: (item: T) => ReactNode; empty: string }) {
  if (query.isPending) return <Loading />;
  if (query.isError) return <LoadError />;
  const items = query.data.pages.flat();
  return (
    <>
      <div className="text-gray-600 fs-7 mb-3" aria-live="polite">
        {items.length === 0 ? empty : `${items.length}${query.hasNextPage ? '+' : ''} résultat${items.length > 1 ? 's' : ''}`}
      </div>
      <div className={`row g-4 ${query.isFetching && !query.isFetchingNextPage ? 'opacity-75' : ''}`}>{items.map(render)}</div>
      {query.hasNextPage && (
        <div className="text-center mt-6">
          <button type="button" className="btn btn-light" onClick={() => query.fetchNextPage()} disabled={query.isFetchingNextPage}>
            {query.isFetchingNextPage ? <Spinner /> : 'Voir plus'}
          </button>
        </div>
      )}
    </>
  );
}

/** « allValue » : valeur de l'option « Tous les pays » (vide par défaut). */
function CountrySelect({ value, onChange, allValue = '' }: { value?: string; onChange: (country: string | null) => void; allValue?: string }) {
  return (
    <select className="form-select form-select-solid w-md-175px" aria-label="Pays" value={value ?? allValue} onChange={(e) => onChange(e.target.value || null)}>
      <option value={allValue}>Tous les pays</option>
      {COUNTRIES.map((c) => <option key={c} value={c}>{c}</option>)}
    </select>
  );
}

/** Options d'une liste chargée par l'API ; la valeur de l'URL reste proposée avant le chargement. */
function withCurrent(current: string | undefined, options: string[] | undefined): string[] {
  return [...new Set([...(current ? [current] : []), ...(options ?? [])])];
}

const ALL_COUNTRIES = 'tous';

function Pill({ active, onClick, children }: { active: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button type="button" aria-pressed={active} className={`btn btn-sm kt-choice ${active ? 'active' : ''}`} onClick={onClick}>
      {children}
    </button>
  );
}

function Institutions() {
  const [params, setParam] = useUrlParams();
  const { text, setText, value: q } = useUrlSearch();
  // Établissements du Niger par défaut (pays de l'élève) ; « tous » = tous les pays.
  const countryParam = params.get('pays') ?? 'Niger';
  const country = countryParam === ALL_COUNTRIES ? undefined : countryParam;
  const region = params.get('region') ?? undefined;
  const city = params.get('ville') ?? undefined;
  const type = (params.get('statut') as InstitutionType | null) ?? undefined;
  const documented = params.get('detail') === '1';
  const query = useInstitutions({ q, country, region, city, type, with_programs: documented || undefined });
  // Sans pays choisi : régions du Niger (pays de l'élève). Sinon, le filtre propre au pays.
  const isNiger = !country || country === 'Niger';
  const geo = country ? (GEO_FILTER[country] ?? 'region') : 'region';
  const regions = useRegions(!isNiger && geo === 'region' ? country : undefined);
  const cities = useCities(geo === 'ville' ? country : undefined);
  const regionOptions = isNiger ? REGIONS : withCurrent(region, regions.data);
  // Les régions et villes dépendent du pays : on les oublie en changeant de pays
  // (sauf entre « tous les pays » et Niger, qui proposent les mêmes régions).
  const changeCountry = (value: string | null) => {
    const pays = value === 'Niger' ? null : value; // Niger : valeur par défaut, absente de l'URL
    setParam(!value || value === 'Niger' || value === ALL_COUNTRIES ? { pays, ville: null } : { pays, region: null, ville: null });
  };

  return (
    <>
      <div className="d-flex flex-column flex-md-row gap-3 mb-4">
        <SearchInput value={text} onChange={setText} placeholder="Nom, sigle ou ville : EMIG, ENCG, Agadir…" label="Rechercher un établissement" />
        <CountrySelect value={countryParam} onChange={changeCountry} allValue={ALL_COUNTRIES} />
        {geo === 'region' && (
          <select className="form-select form-select-solid w-md-200px" aria-label={isNiger ? 'Région du Niger' : 'Région'} value={region ?? ''} onChange={(e) => setParam('region', e.target.value || null)}>
            <option value="">{country ? 'Toutes les régions' : 'Régions du Niger'}</option>
            {regionOptions.map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
        )}
        {geo === 'ville' && (
          <select className="form-select form-select-solid w-md-200px" aria-label="Ville" value={city ?? ''} onChange={(e) => setParam('ville', e.target.value || null)}>
            <option value="">Toutes les villes</option>
            {withCurrent(city, cities.data).map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        )}
      </div>
      <div className="d-flex flex-wrap gap-2 mb-6">
        <Pill active={!type} onClick={() => setParam('statut', null)}>Tous</Pill>
        {INSTITUTION_TYPES.map((t) => (
          <Pill key={t.value} active={type === t.value} onClick={() => setParam('statut', t.value)}>{t.label}</Pill>
        ))}
        <span className="vr mx-1 d-none d-sm-inline-block" />
        <Pill active={documented} onClick={() => setParam('detail', documented ? null : '1')}>Avec formations</Pill>
      </div>
      <PagedGrid
        query={query}
        empty="Aucun établissement ne correspond."
        render={(i) => (
          <div className="col-12 col-md-6 col-xl-4" key={i.slug}>
            <InstitutionCard institution={i} />
          </div>
        )}
      />
    </>
  );
}

function Programs({ serie }: { serie?: string | null }) {
  const [params, setParam] = useUrlParams();
  const { text, setText, value: q } = useUrlSearch();
  const country = params.get('pays') ?? undefined;
  const level = (params.get('niveau') as ProgramLevel | null) ?? undefined;
  const query = usePrograms({ q, country, level });

  return (
    <>
      <div className="d-flex flex-column flex-md-row gap-3 mb-6">
        <SearchInput value={text} onChange={setText} placeholder="Domaine, formation, école : génie civil, santé…" label="Rechercher une formation" />
        <CountrySelect value={country} onChange={(value) => setParam('pays', value)} />
        <select className="form-select form-select-solid w-md-200px" aria-label="Niveau" value={level ?? ''} onChange={(e) => setParam('niveau', e.target.value || null)}>
          <option value="">Tous les niveaux</option>
          {Object.entries(LEVELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </div>
      <PagedGrid
        query={query}
        empty="Aucune formation ne correspond."
        render={(p) => (
          <div className="col-12 col-lg-6" key={p.id}>
            <ProgramCard program={p} serie={serie} />
          </div>
        )}
      />
    </>
  );
}

export function CatalogPage() {
  const user = useCurrentUser();
  const isStudent = user.roles.includes('bachelier');
  const profile = useStudentProfile(isStudent);
  const [params, setParams] = useSearchParams();
  const tab = params.get('vue') === 'formations' ? 'formations' : 'etablissements';

  const tabs = [
    { id: 'etablissements', label: 'Établissements' },
    { id: 'formations', label: 'Formations' },
  ] as const;

  return (
    <PageShell title="Établissements & formations" subtitle="Enseignement supérieur au Niger, au Maroc et en France, d'après les listes officielles et les sites des écoles." wide>
      <ul className="nav nav-tabs nav-line-tabs fs-6 fw-semibold mb-6" role="tablist">
        {tabs.map((t) => (
          <li className="nav-item" key={t.id}>
            <button
              type="button"
              role="tab"
              aria-selected={tab === t.id}
              className={`nav-link btn btn-link px-0 me-6 ${tab === t.id ? 'active' : ''}`}
              // Changer d'onglet repart de filtres vides (ils ne sont pas les mêmes).
              onClick={() => setParams(t.id === 'formations' ? { vue: 'formations' } : {}, { replace: true })}
            >
              {t.label}
            </button>
          </li>
        ))}
      </ul>
      {/* key : la recherche saisie ne passe pas d'un onglet à l'autre */}
      {tab === 'etablissements' ? <Institutions key="i" /> : <Programs key="p" serie={profile.data?.serie} />}
      <div className="text-gray-600 fs-7 mt-8">
        Les formations ne sont pour l'instant renseignées que pour une partie des établissements. Vérifie toujours les conditions d'admission auprès de l'école.
      </div>
    </PageShell>
  );
}
