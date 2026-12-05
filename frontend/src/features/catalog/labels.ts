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

// Pays couverts par le catalogue.
export const COUNTRIES = ['Niger', 'Maroc'];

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
