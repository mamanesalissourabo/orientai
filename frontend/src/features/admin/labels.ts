import type { FreshnessStatus, ItemKind, Run, RunKind } from './api';

export const RUN_KINDS: Record<RunKind, { label: string; description: string }> = {
  catalogue: { label: 'Catalogue', description: 'Établissements et formations (datasets/catalog)' },
  opportunites: { label: 'Bourses & concours', description: 'Opportunités (datasets/opportunities)' },
  ingestion: { label: "Index de l'assistant", description: 'Documents de knowledge_base/ (metadata.yaml)' },
};

export const ITEM_KINDS: Record<ItemKind, string> = {
  etablissement: 'Établissements',
  opportunite: 'Bourses & concours',
  source: 'Sources',
  document: "Documents de l'assistant",
};

export const FRESHNESS: Record<FreshnessStatus, { label: string; tone: string }> = {
  a_verifier: { label: 'À revérifier', tone: 'danger' },
  bientot: { label: 'Bientôt', tone: 'warning' },
  ok: { label: 'À jour', tone: 'success' },
};

export const RUN_STATUS: Record<Run['status'], { label: string; tone: string }> = {
  en_cours: { label: 'En cours', tone: 'primary' },
  reussi: { label: 'Réussi', tone: 'success' },
  echec: { label: 'Échec', tone: 'danger' },
};

export const STATS: { key: string; label: string }[] = [
  { key: 'bacheliers', label: 'Bacheliers' },
  { key: 'parents', label: 'Parents' },
  { key: 'nouveaux_comptes_7j', label: 'Nouveaux comptes (7 j)' },
  { key: 'conversations_7j', label: 'Conversations actives (7 j)' },
  { key: 'messages_7j', label: 'Messages (7 j)' },
  { key: 'opportunites_suivies', label: 'Opportunités suivies' },
];

const SUMMARY_LABELS: Record<string, [string, string]> = {
  institutions: ['établissement', 'établissements'],
  programs: ['formation', 'formations'],
  opportunities: ['opportunité', 'opportunités'],
  sources: ['source', 'sources'],
  chunks: ['segment', 'segments'],
};

/** Résumé d'une opération : « 219 établissements · 412 formations · 6 sources ». */
export function formatSummary(summary: Record<string, unknown>): string {
  return Object.entries(SUMMARY_LABELS)
    .filter(([key]) => typeof summary[key] === 'number')
    .map(([key, [one, many]]) => {
      const n = summary[key] as number;
      return `${n.toLocaleString('fr-FR')} ${n > 1 ? many : one}`;
    })
    .join(' · ');
}

/** Durée d'une opération : « 42 s », « 12 min ». */
export function formatDuration(run: Pick<Run, 'started_at' | 'finished_at'>): string | null {
  if (!run.finished_at) return null;
  const seconds = Math.max(0, Math.round((Date.parse(run.finished_at) - Date.parse(run.started_at)) / 1000));
  if (seconds < 60) return `${seconds} s`;
  return `${Math.round(seconds / 60)} min`;
}

/** Âge d'une fiche : « 12 j », « 5 mois », « 2 ans ». */
export function formatAge(days: number): string {
  if (days < 60) return `${days} j`;
  if (days < 730) return `${Math.floor(days / 30.4)} mois`;
  return `${Math.floor(days / 365)} ans`;
}
