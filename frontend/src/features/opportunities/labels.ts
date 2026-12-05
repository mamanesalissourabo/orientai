import type { ApplicationStatus, Eligibility, OpportunityKind } from './api';

import { daysUntil } from '@/shared/format';

export { LEVELS } from '@/features/catalog/labels';
export { daysUntil, formatDate } from '@/shared/format';

export const KINDS: { value: OpportunityKind; label: string; plural: string }[] = [
  { value: 'bourse', label: 'Bourse', plural: 'Bourses' },
  { value: 'concours', label: 'Concours', plural: 'Concours' },
  { value: 'aide', label: 'Aide', plural: 'Aides' },
];
export const kindLabel = (kind: OpportunityKind) => KINDS.find((k) => k.value === kind)?.label ?? kind;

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

/** Échéance lisible : « dans 12 jours », « aujourd'hui », ou rien si elle est passée. */
export function countdown(iso: string, today = new Date()): string | null {
  const days = daysUntil(iso, today);
  if (days < 0) return null;
  if (days === 0) return "aujourd'hui";
  if (days === 1) return 'demain';
  return `dans ${days} jours`;
}
