/** Formulaire du profil bachelier : brouillon éditable, validation et calcul des changements. */
import type { Aisance, SchoolResultIn, StudentProfile, StudentProfileUpdate } from './api';

// Nomenclature OBEECS : bac général (A, C, D, E), bac de technicien (F, G), bac professionnel.
export const SERIES = [
  { value: 'A', label: 'A — littéraire' },
  { value: 'C', label: 'C — maths et sciences physiques' },
  { value: 'D', label: 'D — maths et sciences naturelles' },
  { value: 'E', label: 'E — maths et technique' },
  { value: 'F', label: 'F — technique industrielle' },
  { value: 'G', label: 'G — économie et gestion' },
  { value: 'PRO', label: 'Bac professionnel' },
];

// Valeurs reconnues par l'agent (« Bac+2 », « Bac+3 »…).
export const NIVEAUX = [
  { value: 'Bac+2', label: 'Bac+2 — BTS, DUT, DTS' },
  { value: 'Bac+3', label: 'Bac+3 — licence' },
  { value: 'Bac+5', label: 'Bac+5 — master, ingénieur' },
  { value: 'Bac+8', label: 'Bac+8 — doctorat' },
];

export const AISANCE: { value: Aisance; label: string }[] = [
  { value: 'tres_a_l_aise', label: 'Très à l’aise' },
  { value: 'a_l_aise', label: 'À l’aise' },
  { value: 'peu_a_l_aise', label: 'Peu à l’aise' },
];

export const MATIERES = [
  'Mathématiques', 'Physique-Chimie', 'SVT', 'Français', 'Anglais', 'Philosophie',
  'Histoire-Géographie', 'Arabe', 'Économie', 'Comptabilité', 'Informatique', 'Technologie',
];

export const CENTRES_INTERET = [
  'Santé', 'Informatique', 'Ingénierie', 'Agriculture', 'Environnement', 'Commerce', 'Droit',
  'Enseignement', 'Communication', 'Arts', 'Sport', 'Entrepreneuriat',
];

export const TYPES_FORMATION = [
  'Université publique', "École d'ingénieurs", 'École privée', 'Formation professionnelle courte', 'Études à distance',
];

export const PAYS = ['Niger', 'Sénégal', 'Maroc', 'Tunisie', "Côte d'Ivoire", 'Burkina Faso', 'Bénin', 'Algérie', 'France', 'Turquie', 'Canada'];

export type ResultRow = { matiere: string; note: string };

/** Valeurs du formulaire : les nombres restent du texte tant qu'ils sont saisis. */
export type ProfileDraft = {
  serie: string;
  annee_bac: string;
  moyenne: string;
  resultats: ResultRow[];
  matieres_preferees: string[];
  centres_interet: string[];
  aisance_maths: Aisance | '';
  aisance_expression: Aisance | '';
  niveau_vise: string;
  filiere: string;
  type_formation: string;
  destination: string;
  pays_envisages: string[];
  budget_mensuel_fcfa: string;
};

export type DraftField = keyof ProfileDraft;
export type DraftErrors = Partial<Record<DraftField, string>>;

const decimalText = (value: string | null) => (value === null ? '' : String(Number(value)).replace('.', ','));

export function toDraft(profile: StudentProfile): ProfileDraft {
  return {
    serie: profile.serie ?? '',
    annee_bac: profile.annee_bac?.toString() ?? '',
    moyenne: decimalText(profile.moyenne),
    resultats: profile.resultats.map((r) => ({ matiere: r.matiere, note: decimalText(r.note) })),
    matieres_preferees: [...profile.matieres_preferees],
    centres_interet: [...profile.centres_interet],
    aisance_maths: profile.aisance_maths ?? '',
    aisance_expression: profile.aisance_expression ?? '',
    niveau_vise: profile.niveau_vise ?? '',
    filiere: profile.filiere ?? '',
    type_formation: profile.type_formation ?? '',
    destination: profile.destination ?? '',
    pays_envisages: [...profile.pays_envisages],
    budget_mensuel_fcfa: profile.budget_mensuel_fcfa?.toString() ?? '',
  };
}

/** Note sur 20 saisie à la française (« 12,5 ») ; undefined si invalide, null si vide. */
export function parseNote(text: string): number | null | undefined {
  const value = text.trim().replace(',', '.');
  if (!value) return null;
  if (!/^\d{1,2}(\.\d{1,2})?$/.test(value)) return undefined;
  const note = Number(value);
  return note <= 20 ? note : undefined;
}

/** Montant saisi avec ou sans espaces (« 150 000 »). */
export function parseAmount(text: string): number | null | undefined {
  const value = text.replace(/\s/g, ''); // \s couvre aussi les espaces insécables
  if (!value) return null;
  if (!/^\d+$/.test(value)) return undefined;
  const amount = Number(value);
  return amount <= 10_000_000 ? amount : undefined;
}

export function parseYear(text: string, now = new Date()): number | null | undefined {
  const value = text.trim();
  if (!value) return null;
  const year = Number(value);
  return /^\d{4}$/.test(value) && year >= 2000 && year <= now.getFullYear() + 1 ? year : undefined;
}

const filledRows = (rows: ResultRow[]) => rows.filter((r) => r.matiere.trim() || r.note.trim());

export function validate(draft: ProfileDraft, now = new Date()): DraftErrors {
  const errors: DraftErrors = {};
  if (parseYear(draft.annee_bac, now) === undefined) errors.annee_bac = `Année entre 2000 et ${now.getFullYear() + 1}.`;
  if (parseNote(draft.moyenne) === undefined) errors.moyenne = 'Note sur 20, par exemple 12,5.';
  if (parseAmount(draft.budget_mensuel_fcfa) === undefined) errors.budget_mensuel_fcfa = 'Montant en FCFA, sans décimales.';
  const badRow = filledRows(draft.resultats).find((r) => !r.matiere.trim() || typeof parseNote(r.note) !== 'number');
  if (badRow) errors.resultats = 'Chaque ligne demande une matière et une note sur 20.';
  return errors;
}

const TEXT_FIELDS = ['serie', 'niveau_vise', 'filiere', 'type_formation', 'destination'] as const;
const LIST_FIELDS = ['matieres_preferees', 'centres_interet', 'pays_envisages'] as const;

const sameList = (a: string[], b: string[]) => a.length === b.length && a.every((v, i) => v === b[i]);

/**
 * Champs modifiés parmi `fields`, au format de l'API (PATCH partiel).
 * Suppose un brouillon valide (voir validate).
 */
export function buildUpdate(draft: ProfileDraft, profile: StudentProfile, fields: readonly DraftField[]): StudentProfileUpdate {
  const update: StudentProfileUpdate = {};
  const wanted = new Set(fields);
  for (const name of TEXT_FIELDS) {
    const value = draft[name].trim() || null;
    if (wanted.has(name) && value !== profile[name]) update[name] = value;
  }
  for (const name of LIST_FIELDS) {
    if (wanted.has(name) && !sameList(draft[name], profile[name])) update[name] = draft[name];
  }
  for (const name of ['aisance_maths', 'aisance_expression'] as const) {
    const value = draft[name] || null;
    if (wanted.has(name) && value !== profile[name]) update[name] = value;
  }
  if (wanted.has('annee_bac')) {
    const year = parseYear(draft.annee_bac);
    if (year !== undefined && year !== profile.annee_bac) update.annee_bac = year;
  }
  if (wanted.has('moyenne')) {
    const note = parseNote(draft.moyenne);
    const current = profile.moyenne === null ? null : Number(profile.moyenne);
    if (note !== undefined && note !== current) update.moyenne = note;
  }
  if (wanted.has('budget_mensuel_fcfa')) {
    const amount = parseAmount(draft.budget_mensuel_fcfa);
    if (amount !== undefined && amount !== profile.budget_mensuel_fcfa) update.budget_mensuel_fcfa = amount;
  }
  return update;
}

/** Notes à enregistrer, ou undefined si elles n'ont pas changé. */
export function buildResults(draft: ProfileDraft, profile: StudentProfile): SchoolResultIn[] | undefined {
  const rows = filledRows(draft.resultats).map((r) => ({ matiere: r.matiere.trim(), note: parseNote(r.note) as number }));
  const current = profile.resultats.map((r) => ({ matiere: r.matiere, note: Number(r.note) }));
  const key = (list: { matiere: string; note: number }[]) =>
    JSON.stringify([...list].sort((a, b) => a.matiere.localeCompare(b.matiere)));
  return key(rows) === key(current) ? undefined : rows;
}
