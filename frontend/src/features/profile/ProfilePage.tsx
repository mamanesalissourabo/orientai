import { MessageSquare } from 'lucide-react';
import type { FormEvent } from 'react';
import { Link } from 'react-router';

import { useCurrentUser } from '@/features/auth/AuthProvider';
import { Loading, LoadError, PageShell } from '@/shared/ui/Page';
import { Spinner } from '@/shared/ui/Spinner';
import { useToast } from '@/shared/ui/Toasts';

import { EmailPreference } from './EmailPreference';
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
  if (profile.isPending) return <Loading label="Chargement du profil" />;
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
        Pour suivre l'orientation de ton enfant, demande l'accès à son profil depuis l'espace{' '}
        <Link to="/famille" className="fw-semibold">Mon enfant</Link> ; il devra l'accepter.
      </div>
    </>
  );
}

function StudentProfileLoader() {
  const profile = useStudentProfile();
  if (profile.isPending) return <Loading label="Chargement du profil" />;
  if (profile.isError) return <LoadError message="Impossible de charger ton profil. Réessaie dans un instant." />;
  return <StudentForm profile={profile.data} />;
}

export function ProfilePage() {
  const user = useCurrentUser();
  const isStudent = user.roles.includes('bachelier');
  return (
    <PageShell title="Mon profil" subtitle={isStudent ? "L'assistant s'en sert pour personnaliser ses conseils." : 'Tes informations de parent.'}>
      <EmailPreference />
      {isStudent ? <StudentProfileLoader /> : <ParentForm />}
    </PageShell>
  );
}

