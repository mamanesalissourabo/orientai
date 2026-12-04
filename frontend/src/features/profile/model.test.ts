import type { StudentProfile } from './api';
import { buildResults, buildUpdate, parseAmount, parseNote, parseYear, toDraft, validate } from './model';

const empty: StudentProfile = {
  serie: null, annee_bac: null, moyenne: null, matieres_preferees: [], centres_interet: [],
  aisance_maths: null, aisance_expression: null, niveau_vise: null, filiere: null, type_formation: null,
  destination: null, pays_envisages: [], budget_mensuel_fcfa: null, resultats: [], completion: 0,
};

describe('saisies numériques', () => {
  it('lit une note à la française', () => {
    expect(parseNote('12,5')).toBe(12.5);
    expect(parseNote(' 14 ')).toBe(14);
    expect(parseNote('')).toBeNull();
    expect(parseNote('21')).toBeUndefined();
    expect(parseNote('12,345')).toBeUndefined();
    expect(parseNote('abc')).toBeUndefined();
  });

  it('lit un montant avec espaces', () => {
    expect(parseAmount('150 000')).toBe(150000);
    expect(parseAmount('75 000')).toBe(75000);
    expect(parseAmount('')).toBeNull();
    expect(parseAmount('12,5')).toBeUndefined();
  });

  it("borne l'année du bac", () => {
    const now = new Date('2026-12-04');
    expect(parseYear('2026', now)).toBe(2026);
    expect(parseYear('2028', now)).toBeUndefined();
    expect(parseYear('1999', now)).toBeUndefined();
  });
});

describe('validate', () => {
  it('signale les champs invalides et les lignes de notes incomplètes', () => {
    const draft = { ...toDraft(empty), moyenne: '25', resultats: [{ matiere: 'SVT', note: '' }] };
    const errors = validate(draft);
    expect(Object.keys(errors).sort()).toEqual(['moyenne', 'resultats']);
  });

  it('ignore les lignes de notes laissées vides', () => {
    expect(validate({ ...toDraft(empty), resultats: [{ matiere: ' ', note: '' }] })).toEqual({});
  });
});

describe('buildUpdate', () => {
  it("n'envoie que les champs modifiés de la section", () => {
    const profile = { ...empty, serie: 'D', moyenne: '12.50' };
    const draft = { ...toDraft(profile), moyenne: '12,5', annee_bac: '2025', filiere: 'Médecine' };
    expect(buildUpdate(draft, profile, ['serie', 'annee_bac', 'moyenne'])).toEqual({ annee_bac: 2025 });
  });

  it('efface une valeur vidée et convertit les nombres', () => {
    const profile = { ...empty, filiere: 'Droit', budget_mensuel_fcfa: 50000 };
    const draft = { ...toDraft(profile), filiere: '  ', budget_mensuel_fcfa: '100 000', pays_envisages: ['Maroc'] };
    expect(buildUpdate(draft, profile, ['filiere', 'budget_mensuel_fcfa', 'pays_envisages'])).toEqual({
      filiere: null,
      budget_mensuel_fcfa: 100000,
      pays_envisages: ['Maroc'],
    });
  });
});

describe('buildResults', () => {
  const profile = { ...empty, resultats: [{ matiere: 'SVT', note: '15.00' }, { matiere: 'Maths', note: '12.50' }] };

  it("ne renvoie rien si les notes n'ont pas changé (ordre indifférent)", () => {
    const draft = { ...toDraft(profile), resultats: [{ matiere: 'Maths', note: '12,5' }, { matiere: 'SVT', note: '15' }, { matiere: '', note: '' }] };
    expect(buildResults(draft, profile)).toBeUndefined();
  });

  it('renvoie la liste complète sinon', () => {
    const draft = { ...toDraft(profile), resultats: [{ matiere: ' SVT ', note: '16' }] };
    expect(buildResults(draft, profile)).toEqual([{ matiere: 'SVT', note: 16 }]);
  });
});
