import type { ReactNode } from 'react';

import type { StudentProfile } from './api';
import { AISANCE, NIVEAUX, SERIES } from './model';
import { CompletionBar } from './ProfilePage';
import { SECTIONS } from './sections';

const note = (value: string | null) => (value === null ? null : `${String(Number(value)).replace('.', ',')}/20`);
const label = (options: { value: string; label: string }[], value: string | null) =>
  value === null ? null : (options.find((o) => o.value === value)?.label ?? value);
const list = (values: string[]) => (values.length ? values.join(', ') : null);

function Row({ term, value }: { term: string; value: ReactNode }) {
  return (
    <div className="d-flex flex-column flex-sm-row py-2 border-bottom border-gray-200 gap-sm-4">
      <dt className="text-gray-600 fw-semibold fs-7 w-sm-200px flex-shrink-0">{term}</dt>
      <dd className="text-gray-900 fs-6 mb-0">{value ?? <span className="text-muted">Non renseigné</span>}</dd>
    </div>
  );
}

/** Profil d'un bachelier en lecture seule (vue d'un parent autorisé). */
export function ProfileSummary({ profile: p }: { profile: StudentProfile }) {
  const [parcours, gouts, projet] = SECTIONS;
  const results = p.resultats.length ? p.resultats.map((r) => `${r.matiere} : ${note(r.note)}`).join(' · ') : null;
  const budget = p.budget_mensuel_fcfa === null ? null : `${p.budget_mensuel_fcfa.toLocaleString('fr-FR')} FCFA par mois`;

  const groups: { title: string; rows: [string, ReactNode][] }[] = [
    { title: parcours!.title, rows: [['Série', label(SERIES, p.serie)], ['Année du bac', p.annee_bac], ['Moyenne au bac', note(p.moyenne)], ['Notes', results]] },
    {
      title: gouts!.title,
      rows: [
        ['Matières préférées', list(p.matieres_preferees)],
        ["Centres d'intérêt", list(p.centres_interet)],
        ['Maths et logique', label(AISANCE, p.aisance_maths)],
        ['Écrit et oral', label(AISANCE, p.aisance_expression)],
      ],
    },
    {
      title: projet!.title,
      rows: [
        ["Niveau d'études visé", label(NIVEAUX, p.niveau_vise)],
        ['Filière choisie', p.filiere],
        ['Type de formation', p.type_formation],
        ["Pays d'études choisi", p.destination],
        ['Pays envisagés', list(p.pays_envisages)],
        ['Budget mensuel', budget],
      ],
    },
  ];

  return (
    <>
      <div className="mb-8">
        <div className="text-gray-700 fs-6 mb-2">Profil complété</div>
        <CompletionBar value={p.completion} />
      </div>
      {groups.map((g) => (
        <section key={g.title} className="mb-8">
          <h2 className="fs-5 fw-bold text-gray-900 mb-2">{g.title}</h2>
          <dl className="mb-0">
            {g.rows.map(([term, value]) => <Row key={term} term={term} value={value} />)}
          </dl>
        </section>
      ))}
    </>
  );
}
