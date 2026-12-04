import { BookOpen, Compass, Heart, Plus, Trash2, type LucideIcon } from 'lucide-react';
import { useCallback, useState, type JSX } from 'react';

import { ApiError } from '@/shared/api/client';

import { useSaveStudentProfile, type StudentProfile } from './api';
import { ChoiceGroup, Field, TagInput } from './fields';
import {
  AISANCE, buildResults, buildUpdate, CENTRES_INTERET, MATIERES, NIVEAUX, PAYS, SERIES, toDraft, TYPES_FORMATION, validate,
  type DraftErrors, type DraftField, type ProfileDraft,
} from './model';

type SectionProps = {
  draft: ProfileDraft;
  errors: DraftErrors;
  set: <K extends DraftField>(name: K, value: ProfileDraft[K]) => void;
};

export type SectionId = 'parcours' | 'gouts' | 'projet';

export const SECTIONS: { id: SectionId; title: string; subtitle: string; icon: LucideIcon; fields: readonly DraftField[] }[] = [
  { id: 'parcours', title: 'Ton parcours', subtitle: 'Ta série et tes résultats', icon: BookOpen, fields: ['serie', 'annee_bac', 'moyenne', 'resultats'] },
  { id: 'gouts', title: 'Tes goûts', subtitle: 'Ce que tu aimes et où tu es à l’aise', icon: Heart, fields: ['matieres_preferees', 'centres_interet', 'aisance_maths', 'aisance_expression'] },
  { id: 'projet', title: 'Ton projet', subtitle: 'Tout est facultatif : on peut en parler ensemble', icon: Compass, fields: ['niveau_vise', 'filiere', 'type_formation', 'destination', 'pays_envisages', 'budget_mensuel_fcfa'] },
];

function SchoolSection({ draft, errors, set }: SectionProps) {
  const rows = draft.resultats;
  const series = SERIES.some((s) => s.value === draft.serie) || !draft.serie ? SERIES : [...SERIES, { value: draft.serie, label: draft.serie }];
  const updateRow = (index: number, patch: Partial<(typeof rows)[number]>) =>
    set('resultats', rows.map((r, i) => (i === index ? { ...r, ...patch } : r)));

  return (
    <>
      <ChoiceGroup label="Série du bac" value={draft.serie} options={series} onChange={(v) => set('serie', v)} />
      <div className="row">
        <div className="col-6">
          <Field label="Année du bac" htmlFor="annee_bac" error={errors.annee_bac}>
            <input id="annee_bac" className={`form-control form-control-solid ${errors.annee_bac ? 'is-invalid' : ''}`} inputMode="numeric" placeholder={String(new Date().getFullYear())} value={draft.annee_bac} onChange={(e) => set('annee_bac', e.target.value)} />
          </Field>
        </div>
        <div className="col-6">
          <Field label="Moyenne au bac" htmlFor="moyenne" error={errors.moyenne} hint="Sur 20">
            <input id="moyenne" className={`form-control form-control-solid ${errors.moyenne ? 'is-invalid' : ''}`} inputMode="decimal" placeholder="12,5" value={draft.moyenne} onChange={(e) => set('moyenne', e.target.value)} />
          </Field>
        </div>
      </div>

      <div className="form-label fw-semibold">Notes par matière <span className="text-muted fw-normal">(facultatif)</span></div>
      <datalist id="matieres-list">{MATIERES.map((m) => <option key={m} value={m} />)}</datalist>
      {rows.map((row, index) => (
        <div className="d-flex gap-2 mb-2" key={index}>
          <input className="form-control form-control-solid" list="matieres-list" placeholder="Matière" aria-label="Matière" maxLength={60} value={row.matiere} onChange={(e) => updateRow(index, { matiere: e.target.value })} />
          <input className="form-control form-control-solid w-100px flex-shrink-0" inputMode="decimal" placeholder="/20" aria-label={`Note ${row.matiere}`} value={row.note} onChange={(e) => updateRow(index, { note: e.target.value })} />
          <button type="button" className="btn btn-icon btn-light flex-shrink-0" onClick={() => set('resultats', rows.filter((_, i) => i !== index))} aria-label="Retirer cette note">
            <Trash2 size={16} />
          </button>
        </div>
      ))}
      {errors.resultats && <div className="invalid-feedback d-block mb-2">{errors.resultats}</div>}
      <button type="button" className="btn btn-sm btn-light-primary mb-2" onClick={() => set('resultats', [...rows, { matiere: '', note: '' }])}>
        <Plus size={14} /> Ajouter une note
      </button>
    </>
  );
}

function TastesSection({ draft, set }: SectionProps) {
  return (
    <>
      <TagInput label="Matières préférées" values={draft.matieres_preferees} suggestions={MATIERES} placeholder="Ex. Mathématiques" onChange={(v) => set('matieres_preferees', v)} />
      <TagInput label="Centres d'intérêt" values={draft.centres_interet} suggestions={CENTRES_INTERET} placeholder="Ex. Santé" hint="Domaines, activités, métiers qui t'attirent." onChange={(v) => set('centres_interet', v)} />
      <ChoiceGroup label="En maths et logique, tu es…" value={draft.aisance_maths} options={AISANCE} onChange={(v) => set('aisance_maths', v)} />
      <ChoiceGroup label="À l'écrit et à l'oral, tu es…" value={draft.aisance_expression} options={AISANCE} onChange={(v) => set('aisance_expression', v)} />
    </>
  );
}

function ProjectSection({ draft, errors, set }: SectionProps) {
  return (
    <>
      <div className="alert bg-light-primary border-0 text-gray-800 fs-6 py-3 mb-6">
        Pas encore d'idée ? Laisse vide : l'assistant t'aidera à choisir pas à pas.
      </div>
      <ChoiceGroup label="Niveau d'études visé" value={draft.niveau_vise} options={NIVEAUX} onChange={(v) => set('niveau_vise', v)} />
      <Field label="Filière choisie" htmlFor="filiere">
        <input id="filiere" className="form-control form-control-solid" maxLength={120} placeholder="Ex. Médecine, Génie civil…" value={draft.filiere} onChange={(e) => set('filiere', e.target.value)} />
      </Field>
      <Field label="Type de formation" htmlFor="type_formation">
        <input id="type_formation" className="form-control form-control-solid" list="types-formation" maxLength={120} value={draft.type_formation} onChange={(e) => set('type_formation', e.target.value)} />
        <datalist id="types-formation">{TYPES_FORMATION.map((t) => <option key={t} value={t} />)}</datalist>
      </Field>
      <Field label="Pays d'études choisi" htmlFor="destination" hint="Seulement si ta décision est prise.">
        <input id="destination" className="form-control form-control-solid" list="pays-list" maxLength={80} value={draft.destination} onChange={(e) => set('destination', e.target.value)} />
        <datalist id="pays-list">{PAYS.map((p) => <option key={p} value={p} />)}</datalist>
      </Field>
      <TagInput label="Pays envisagés" values={draft.pays_envisages} suggestions={PAYS} hint="Les pays auxquels tu penses, même sans décision." onChange={(v) => set('pays_envisages', v)} />
      <Field label="Budget mensuel possible" htmlFor="budget" error={errors.budget_mensuel_fcfa} hint="En FCFA par mois : logement, nourriture, transport.">
        <div className="input-group input-group-solid">
          <input id="budget" className={`form-control form-control-solid ${errors.budget_mensuel_fcfa ? 'is-invalid' : ''}`} inputMode="numeric" placeholder="Ex. 75 000" value={draft.budget_mensuel_fcfa} onChange={(e) => set('budget_mensuel_fcfa', e.target.value)} />
          <span className="input-group-text">FCFA</span>
        </div>
      </Field>
    </>
  );
}

const COMPONENTS: Record<SectionId, (props: SectionProps) => JSX.Element> = {
  parcours: SchoolSection,
  gouts: TastesSection,
  projet: ProjectSection,
};

export function SectionFields({ id, ...props }: SectionProps & { id: SectionId }) {
  const Component = COMPONENTS[id];
  return <Component {...props} />;
}

/** État du formulaire et enregistrement des champs d'une ou plusieurs sections. */
export function useProfileForm(profile: StudentProfile) {
  const [draft, setDraft] = useState(() => toDraft(profile));
  const [errors, setErrors] = useState<DraftErrors>({});
  const [dirty, setDirty] = useState(false);
  const mutation = useSaveStudentProfile();

  const set = useCallback(<K extends DraftField>(name: K, value: ProfileDraft[K]) => {
    setDraft((d) => ({ ...d, [name]: value }));
    setErrors((e) => (e[name] ? { ...e, [name]: undefined } : e));
    setDirty(true);
  }, []);

  /** Valide puis enregistre ; renvoie false (avec erreurs affichées) si rien n'est envoyé. */
  const save = async (fields: readonly DraftField[]): Promise<{ ok: true } | { ok: false; message?: string }> => {
    const all = validate(draft);
    const found = Object.fromEntries(Object.entries(all).filter(([name]) => fields.includes(name as DraftField)));
    setErrors(found);
    if (Object.keys(found).length) return { ok: false };
    const update = buildUpdate(draft, profile, fields);
    const results = fields.includes('resultats') ? buildResults(draft, profile) : undefined;
    try {
      await mutation.mutateAsync({ update, results });
      setDirty(false);
      return { ok: true };
    } catch (error) {
      return { ok: false, message: error instanceof ApiError ? error.message : 'Enregistrement impossible. Vérifie ta connexion.' };
    }
  };

  return { draft, errors, set, save, dirty, saving: mutation.isPending };
}
