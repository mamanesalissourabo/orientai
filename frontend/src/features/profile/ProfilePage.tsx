import { MessageSquare } from 'lucide-react';
import type { FormEvent, ReactNode } from 'react';
import { Link } from 'react-router';

import { useCurrentUser } from '@/features/auth/AuthProvider';
import { Spinner } from '@/shared/ui/Spinner';
import { useToast } from '@/shared/ui/Toasts';

import { useParentProfile, useSaveParentProfile, useStudentProfile, type LienParental, type StudentProfile } from './api';
import { ChoiceGroup } from './fields';
import { SECTIONS, SectionFields, useProfileForm } from './sections';

export function CompletionBar({ value }: { value: number }) {
  return (
    <div className="d-flex align-items-center gap-3">
      <div className="progress h-8px flex-grow-1 bg-gray-200" role="progressbar" aria-valuenow={value} aria-valuemin={0} aria-valuemax={100} aria-label="Profil complété">
        <div className="progress-bar kt-ai-gradient" style={{ width: `${value}%` }} />
      </div>
      <span className="fw-bold text-gray-800 fs-6">{value} %</span>
    </div>
  );
}

function PageShell({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <div className="card kt-ai-card flex-grow-1 kt-page">
      <div className="card-header border-0 pt-6">
        <div className="card-title flex-column align-items-start">
          <h1 className="fs-2 fw-bold text-gray-900 mb-1">{title}</h1>
          <span className="text-gray-600 fs-6 fw-normal">{subtitle}</span>
        </div>
      </div>
      <div className="card-body pt-4">
        <div className="kt-page-inner">{children}</div>
      </div>
    </div>
  );
}

function StudentForm({ profile }: { profile: StudentProfile }) {
  const { draft, errors, set, save, dirty, saving } = useProfileForm(profile);
  const notify = useToast();
  const allFields = SECTIONS.flatMap((s) => s.fields);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const result = await save(allFields);
    if (result.ok) notify('success', 'Profil enregistré.');
    else notify('error', result.message ?? 'Certaines informations sont à corriger.');
  };

  return (
    <form onSubmit={submit} noValidate>
      <div className="mb-8">
        <div className="text-gray-700 fs-6 mb-2">Plus ton profil est complet, plus les conseils sont adaptés.</div>
        <CompletionBar value={profile.completion} />
      </div>
      {SECTIONS.map(({ id, title, subtitle, icon: Icon }) => (
        <section key={id} className="mb-10" aria-labelledby={`section-${id}`}>
          <div className="d-flex align-items-center gap-3 mb-5">
            <span className="symbol symbol-40px">
              <span className="symbol-label bg-light-primary"><Icon size={20} strokeWidth={1.8} className="text-primary" /></span>
            </span>
            <div>
              <h2 id={`section-${id}`} className="fs-4 fw-bold text-gray-900 mb-0">{title}</h2>
              <div className="text-muted fs-7">{subtitle}</div>
            </div>
          </div>
          <SectionFields id={id} draft={draft} errors={errors} set={set} />
        </section>
      ))}
      <div className="kt-sticky-actions d-flex justify-content-end gap-3">
        <Link to="/chat" className="btn btn-light">
          <MessageSquare size={16} /> Retour au chat
        </Link>
        <button type="submit" className="btn kt-ai-gradient text-white fw-bold px-8" disabled={saving || !dirty}>
          {saving ? <Spinner /> : 'Enregistrer'}
        </button>
      </div>
    </form>
  );
}

const LIENS: { value: LienParental; label: string }[] = [
  { value: 'pere', label: 'Père' },
  { value: 'mere', label: 'Mère' },
  { value: 'tuteur', label: 'Tuteur' },
  { value: 'autre', label: 'Autre' },
];

function ParentForm() {
  const profile = useParentProfile();
  const save = useSaveParentProfile();
  const notify = useToast();
  if (profile.isPending) return <Loading />;
  if (profile.isError) return <LoadError />;

  const change = (lien: LienParental | '') =>
    save.mutate({ lien: lien || null }, {
      onSuccess: () => notify('success', 'Profil enregistré.'),
      onError: () => notify('error', 'Enregistrement impossible.'),
    });

  return (
    <>
      <ChoiceGroup label="Ton lien avec le bachelier" value={profile.data.lien ?? ''} options={LIENS} onChange={change} />
      <div className="text-gray-600 fs-6">
        Tu pourras bientôt demander l'accès au profil de ton enfant depuis l'espace parent ; il devra l'accepter.
      </div>
    </>
  );
}

const Loading = () => (
  <div className="d-flex justify-content-center py-10">
    <span className="spinner-border text-primary" role="status" aria-label="Chargement du profil" />
  </div>
);
const LoadError = () => <div className="alert alert-danger">Impossible de charger ton profil. Réessaie dans un instant.</div>;

function StudentProfileLoader() {
  const profile = useStudentProfile();
  if (profile.isPending) return <Loading />;
  if (profile.isError) return <LoadError />;
  return <StudentForm profile={profile.data} />;
}

export function ProfilePage() {
  const user = useCurrentUser();
  const isStudent = user.roles.includes('bachelier');
  return (
    <PageShell title="Mon profil" subtitle={isStudent ? "L'assistant s'en sert pour personnaliser ses conseils." : 'Tes informations de parent.'}>
      {isStudent ? <StudentProfileLoader /> : <ParentForm />}
    </PageShell>
  );
}

export { Loading, LoadError, PageShell };
