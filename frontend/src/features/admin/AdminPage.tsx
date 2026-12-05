import { AlertTriangle, CheckCircle2, ExternalLink, FileWarning, RefreshCw } from 'lucide-react';
import { useState, type ReactNode } from 'react';
import { Navigate } from 'react-router';

import { useCurrentUser } from '@/features/auth/AuthProvider';
import { ApiError } from '@/shared/api/client';
import { formatDate, formatRelative } from '@/shared/format';
import { useUrlParams } from '@/shared/hooks/useUrlParams';
import { ConfirmDialog } from '@/shared/ui/Modal';
import { Loading, LoadError, PageShell } from '@/shared/ui/Page';
import { Spinner } from '@/shared/ui/Spinner';
import { useToast } from '@/shared/ui/Toasts';

import {
  isRunning,
  useAdminOverview,
  useFreshness,
  useRunImport,
  useRuns,
  useStartIngestion,
  type DatasetState,
  type FreshnessStatus,
  type ImportKind,
  type ItemKind,
  type Overview,
  type Run,
} from './api';
import { FRESHNESS, formatAge, formatDuration, formatSummary, ITEM_KINDS, RUN_KINDS, RUN_STATUS, STATS } from './labels';

const errorText = (error: unknown) => (error instanceof ApiError ? error.message : 'Action impossible pour le moment.');

function Section({ title, subtitle, children }: { title: string; subtitle?: string; children: ReactNode }) {
  return (
    <section className="mb-10">
      <h2 className="fs-4 fw-bold text-gray-900 mb-1">{title}</h2>
      {subtitle && <div className="text-gray-600 fs-7 mb-4">{subtitle}</div>}
      {children}
    </section>
  );
}

function Stats({ stats }: { stats: Overview['stats'] }) {
  return (
    <div className="row g-4 mb-10">
      {STATS.map(({ key, label }) => (
        <div key={key} className="col-6 col-md-4 col-xl-2">
          <div className="border border-dashed border-gray-300 rounded px-4 py-3 h-100">
            <div className="fs-2 fw-bold text-gray-900">{(stats[key] ?? 0).toLocaleString('fr-FR')}</div>
            <div className="fs-7 text-gray-600">{label}</div>
          </div>
        </div>
      ))}
    </div>
  );
}

function LastRun({ run }: { run: Run | null | undefined }) {
  if (!run) return <div className="fs-7 text-gray-600">Jamais lancé depuis le back-office.</div>;
  const status = RUN_STATUS[run.status];
  const details = run.status === 'echec' ? run.error : formatSummary(run.summary);
  return (
    <div className="fs-7 text-gray-700">
      <span className={`badge badge-light-${status.tone} me-2`}>{status.label}</span>
      {formatRelative(run.started_at)}
      {details && <div className={`mt-1 ${run.status === 'echec' ? 'text-danger' : 'text-gray-600'}`}>{details}</div>}
    </div>
  );
}

function DatasetCard({ dataset, onImport, onIngest, busy }: { dataset: DatasetState; onImport: (kind: ImportKind) => void; onIngest: () => void; busy: boolean }) {
  const { label, description } = RUN_KINDS[dataset.kind];
  const running = Boolean(dataset.progress) || dataset.last_run?.status === 'en_cours';
  const progress = dataset.progress;
  const percent = progress && progress.total > 0 ? Math.round((progress.embedded / progress.total) * 100) : 0;
  const isIngestion = dataset.kind === 'ingestion';

  return (
    <div className="col-md-4">
      <div className="card card-bordered h-100">
        <div className="card-body d-flex flex-column gap-3 p-5">
          <div>
            <div className="fs-5 fw-bold text-gray-900">{label}</div>
            <div className="fs-7 text-gray-600">{description}</div>
          </div>
          {dataset.changed && !running ? (
            <div className="fs-7 text-warning fw-semibold d-flex align-items-center gap-2">
              <AlertTriangle size={15} /> Fichiers modifiés depuis le dernier {isIngestion ? 'indexage' : 'import'} réussi
            </div>
          ) : (
            !running && (
              <div className="fs-7 text-success fw-semibold d-flex align-items-center gap-2">
                <CheckCircle2 size={15} /> À jour avec les fichiers
              </div>
            )
          )}
          {running ? (
            <div>
              <div className="fs-7 text-gray-700 mb-2">
                Indexation en cours{progress && progress.total > 0 ? ` : ${progress.embedded.toLocaleString('fr-FR')} / ${progress.total.toLocaleString('fr-FR')} segments` : '…'}
              </div>
              <div className="progress h-6px" role="progressbar" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100}>
                <div className="progress-bar bg-primary" style={{ width: `${percent}%` }} />
              </div>
              <div className="fs-8 text-muted mt-2">L'assistant utilise l'ancien index jusqu'à la fin.</div>
            </div>
          ) : (
            <LastRun run={dataset.last_run} />
          )}
          <div className="mt-auto pt-2">
            <button
              type="button"
              className={`btn btn-sm ${dataset.changed ? 'btn-primary' : 'btn-light'}`}
              disabled={busy || running}
              onClick={() => (dataset.kind === 'ingestion' ? onIngest() : onImport(dataset.kind))}
            >
              {busy ? <Spinner /> : <RefreshCw size={15} />} {isIngestion ? "Relancer l'indexation" : 'Importer les YAML'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

function Datasets({ overview }: { overview: Overview }) {
  const notify = useToast();
  const runImport = useRunImport();
  const ingest = useStartIngestion();
  const [confirm, setConfirm] = useState(false);

  const importDataset = (kind: ImportKind) =>
    runImport.mutate(kind, {
      onSuccess: (run) => notify('success', `${RUN_KINDS[kind].label} importé : ${formatSummary(run.summary)}.`),
      onError: (error) => notify('error', errorText(error)),
    });

  const startIngestion = () => {
    setConfirm(false);
    ingest.mutate(undefined, {
      onSuccess: () => notify('success', 'Indexation lancée.'),
      onError: (error) => notify('error', errorText(error)),
    });
  };

  return (
    <Section title="Données" subtitle="Les fichiers YAML de knowledge_base/ font foi : corrige-les, puis importe-les ici.">
      <div className="row g-4">
        {overview.datasets.map((d) => (
          <DatasetCard
            key={d.kind}
            dataset={d}
            busy={d.kind === 'ingestion' ? ingest.isPending : runImport.isPending && runImport.variables === d.kind}
            onImport={importDataset}
            onIngest={() => setConfirm(true)}
          />
        ))}
      </div>
      <ConfirmDialog
        open={confirm}
        message="Relancer l'indexation ? Elle peut durer une trentaine de minutes ; l'assistant reste disponible avec l'index actuel pendant ce temps."
        confirmLabel="Lancer"
        onConfirm={startIngestion}
        onCancel={() => setConfirm(false)}
      />
    </Section>
  );
}

function Freshness({ overview }: { overview: Overview }) {
  const [params, setParam] = useUrlParams();
  const kind = (params.get('type') as ItemKind | null) ?? undefined;
  const status = (params.get('statut') as FreshnessStatus | null) ?? undefined;
  const items = useFreshness(kind, status);

  return (
    <Section
      title="Fraîcheur des fiches"
      subtitle={`Une fiche est à revérifier au-delà de ${overview.stale_after_days} jours. Mets à jour la date de vérification dans le fichier indiqué, puis réimporte.`}
    >
      <div className="d-flex flex-wrap gap-2 mb-4">
        <button type="button" className={`btn btn-sm ${kind ? 'btn-light' : 'btn-light-primary'}`} onClick={() => setParam('type', null)}>
          Tout
        </button>
        {overview.freshness.map((c) => (
          <button key={c.kind} type="button" className={`btn btn-sm ${kind === c.kind ? 'btn-light-primary' : 'btn-light'}`} onClick={() => setParam('type', c.kind)}>
            {ITEM_KINDS[c.kind]} <span className="text-muted ms-1">{c.total}</span>
            {c.a_verifier > 0 && <span className="badge badge-danger ms-2" title="À revérifier">{c.a_verifier}</span>}
            {c.bientot > 0 && <span className="badge badge-warning ms-1" title="Bientôt à revérifier">{c.bientot}</span>}
          </button>
        ))}
        <select className="form-select form-select-solid form-select-sm w-auto ms-md-auto" aria-label="Statut" value={status ?? ''} onChange={(e) => setParam('statut', e.target.value || null)}>
          <option value="">Tous les statuts</option>
          {Object.entries(FRESHNESS).map(([value, { label }]) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>
      </div>

      {items.isPending && <Loading />}
      {items.isError && <LoadError />}
      {items.data?.length === 0 && <div className="text-gray-600 py-6 text-center">Aucune fiche pour ces filtres.</div>}
      {items.data && items.data.length > 0 && (
        <div className="table-responsive">
          <table className="table table-row-dashed align-middle fs-7 gy-3 mb-0">
            <thead>
              <tr className="text-gray-500 fw-bold text-uppercase fs-8">
                <th>Statut</th>
                <th>Fiche</th>
                <th>Vérifiée le</th>
                <th>Fichier à modifier</th>
              </tr>
            </thead>
            <tbody>
              {items.data.map((item) => (
                <tr key={`${item.kind}:${item.key}`}>
                  <td><span className={`badge badge-light-${FRESHNESS[item.status].tone}`}>{FRESHNESS[item.status].label}</span></td>
                  <td className="mw-300px">
                    <div className="fw-semibold text-gray-900 text-break">
                      {item.name}
                      {item.url && (
                        <a href={item.url} target="_blank" rel="noreferrer" className="ms-2 text-gray-500 text-hover-primary" title="Ouvrir la source">
                          <ExternalLink size={13} />
                        </a>
                      )}
                    </div>
                    <div className="text-muted fs-8">{ITEM_KINDS[item.kind]} · <code>{item.key}</code></div>
                  </td>
                  <td className="text-nowrap">
                    {formatDate(item.verified_on)}
                    <div className="text-muted fs-8">il y a {formatAge(item.age_days)}</div>
                  </td>
                  <td><code className="text-break">{item.file}</code></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Section>
  );
}

function History({ refresh }: { refresh: boolean }) {
  const runs = useRuns(refresh);
  return (
    <Section title="Historique" subtitle="Imports et indexations, depuis le back-office ou la ligne de commande.">
      {runs.isPending && <Loading />}
      {runs.isError && <LoadError />}
      {runs.data?.length === 0 && <div className="text-gray-600">Aucune opération pour le moment.</div>}
      {runs.data && runs.data.length > 0 && (
        <div className="table-responsive">
          <table className="table table-row-dashed align-middle fs-7 gy-3 mb-0">
            <thead>
              <tr className="text-gray-500 fw-bold text-uppercase fs-8">
                <th>Opération</th>
                <th>Statut</th>
                <th>Lancée</th>
                <th>Durée</th>
                <th>Résultat</th>
              </tr>
            </thead>
            <tbody>
              {runs.data.map((run) => (
                <tr key={run.id}>
                  <td className="fw-semibold text-gray-900 text-nowrap">{RUN_KINDS[run.kind].label}</td>
                  <td><span className={`badge badge-light-${RUN_STATUS[run.status].tone}`}>{RUN_STATUS[run.status].label}</span></td>
                  <td className="text-nowrap">{formatRelative(run.started_at)}</td>
                  <td className="text-nowrap">{formatDuration(run) ?? '—'}</td>
                  <td className={run.status === 'echec' ? 'text-danger text-break' : 'text-gray-700'}>
                    {run.status === 'echec' ? run.error : formatSummary(run.summary) || '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Section>
  );
}

export function AdminPage() {
  const user = useCurrentUser();
  const isAdmin = user.roles.includes('admin');
  const overview = useAdminOverview(isAdmin);
  if (!isAdmin) return <Navigate to="/chat" replace />;

  return (
    <PageShell title="Back-office" subtitle="Données de référence, imports et index de l'assistant." wide>
      {overview.isPending && <Loading />}
      {overview.isError && <LoadError />}
      {overview.data && (
        <>
          <Stats stats={overview.data.stats} />
          {overview.data.errors.length > 0 && (
            <div className="alert alert-danger d-flex gap-3 mb-8">
              <FileWarning size={20} className="flex-shrink-0 mt-1" />
              <div>
                <div className="fw-bold mb-1">Fichiers illisibles : corrige-les avant d'importer.</div>
                <ul className="mb-0 ps-4">{overview.data.errors.map((e) => <li key={e} className="text-break">{e}</li>)}</ul>
              </div>
            </div>
          )}
          <Datasets overview={overview.data} />
          <Freshness overview={overview.data} />
          <History refresh={isRunning(overview.data)} />
        </>
      )}
    </PageShell>
  );
}
