import type { AccessMode, InstitutionType, ProgramLevel } from './api';

export const LEVELS: Record<ProgramLevel, string> = {
  bts_dts: 'BTS / DTS',
  dut: 'DUT',
  licence: 'Licence',
  master: 'Master',
  ingenieur: 'Ingénieur',
  doctorat: 'Doctorat',
  diplome_etat: "Diplôme d'État",
  autre: 'Autre cursus',
};

export const ACCESS_MODES: Record<AccessMode, string> = {
  concours: 'Sur concours',
  dossier: 'Sur dossier',
  bac: 'Inscription avec le bac',
  non_precise: "Mode d'admission non précisé",
};

export const INSTITUTION_TYPES: { value: InstitutionType; label: string }[] = [
  { value: 'public', label: 'Public' },
  { value: 'prive', label: 'Privé' },
];
export const typeLabel = (type: InstitutionType) => INSTITUTION_TYPES.find((t) => t.value === type)?.label ?? type;
/** Pastille colorée du statut : bleu pour le public, orange pour le privé (classe de app.css). */
export const typeBadge = (type: InstitutionType) => (type === 'public' ? 'badge-light-primary' : 'kt-badge-prive');

/**
 * Ville(s) d'une fiche : sa ville, ou les premières villes du réseau d'écoles suivies de « +N ».
 * Sans limite (max = Infinity), toutes les villes.
 */
export function cityLabel(i: { city?: string | null; cities: string[] }, max = 3): string | null {
  if (i.city) return i.city;
  if (i.cities.length === 0) return null;
  const shown = i.cities.slice(0, max).join(', ');
  return i.cities.length > max ? `${shown} +${i.cities.length - max}` : shown;
}

// Pays couverts par le catalogue, et filtre géographique de chacun.
export const COUNTRIES = ['Niger', 'Maroc', 'France'];
export const GEO_FILTER: Record<string, 'region' | 'ville'> = { Niger: 'region', Maroc: 'ville', France: 'region' };

// Les huit régions du Niger.
export const REGIONS = ['Agadez', 'Diffa', 'Dosso', 'Maradi', 'Niamey', 'Tahoua', 'Tillabéri', 'Zinder'];

export type SerieMatch = 'listed' | 'not_listed' | 'unknown';

/**
 * La série du bachelier figure-t-elle parmi les séries admises ?
 * « F » dans la source couvre F1, F2… ; une liste vide signifie « non précisé ».
 */
export function serieMatch(admitted: string[], serie: string | null | undefined): SerieMatch {
  if (!serie || admitted.length === 0) return 'unknown';
  return admitted.some((s) => s === serie || (s.length === 1 && serie.startsWith(s))) ? 'listed' : 'not_listed';
}
