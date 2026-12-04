import type { ApplicationStatus, Eligibility, OpportunityKind, ProgramLevel } from './api';

export const KINDS: { value: OpportunityKind; label: string; plural: string }[] = [
  { value: 'bourse', label: 'Bourse', plural: 'Bourses' },
  { value: 'concours', label: 'Concours', plural: 'Concours' },
  { value: 'aide', label: 'Aide', plural: 'Aides' },
];
export const kindLabel = (kind: OpportunityKind) => KINDS.find((k) => k.value === kind)?.label ?? kind;

export const LEVELS: Record<ProgramLevel, string> = {
  bts_dts: 'BTS / DTS',
  dut: 'DUT',
  licence: 'Licence',
  master: 'Master',
  ingenieur: 'Ingénieur',
  doctorat: 'Doctorat',
  diplome_etat: "Diplôme d'État",
  autre: 'Autre',
};

// Étapes du suivi d'une candidature, dans l'ordre.
export const STATUSES: { value: ApplicationStatus; label: string; badge: string }[] = [
  { value: 'interesse', label: 'Intéressé', badge: 'badge-light' },
  { value: 'en_preparation', label: 'Dossier en préparation', badge: 'badge-light-warning' },
  { value: 'deposee', label: 'Candidature déposée', badge: 'badge-light-primary' },
  { value: 'acceptee', label: 'Acceptée', badge: 'badge-light-success' },
  { value: 'refusee', label: 'Refusée', badge: 'badge-light-danger' },
];
export const statusInfo = (status: ApplicationStatus) => STATUSES.find((s) => s.value === status) ?? STATUSES[0]!;

export const ELIGIBILITY: Record<Eligibility['status'], { label: string; badge: string }> = {
  eligible: { label: 'Éligible a priori', badge: 'badge-light-success' },
  non_eligible: { label: 'Non éligible', badge: 'badge-light-danger' },
  incomplet: { label: 'Profil à compléter', badge: 'badge-light-warning' },
};

// Champs du profil réclamés par le calcul d'éligibilité.
const MISSING: Record<string, string> = { moyenne: 'ta moyenne au bac', serie: 'ta série', annee_bac: "l'année de ton bac" };
export const missingLabel = (field: string) => MISSING[field] ?? field;

const DATE_FORMAT = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' });

/** « 2026-04-02 » → « 2 avril 2026 » (date seule, sans décalage de fuseau). */
export function formatDate(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number);
  return DATE_FORMAT.format(new Date(y!, m! - 1, d!));
}

/** Nombre de jours entre aujourd'hui et la date (négatif si passée). */
export function daysUntil(iso: string, today = new Date()): number {
  const [y, m, d] = iso.split('-').map(Number);
  const start = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
  return Math.round((Date.UTC(y!, m! - 1, d!) - start) / 86_400_000);
}

/** Échéance lisible : « dans 12 jours », « aujourd'hui », ou rien si elle est passée. */
export function countdown(iso: string, today = new Date()): string | null {
  const days = daysUntil(iso, today);
  if (days < 0) return null;
  if (days === 0) return "aujourd'hui";
  if (days === 1) return 'demain';
  return `dans ${days} jours`;
}
