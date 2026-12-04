import { ArrowLeft } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { Navigate, useNavigate } from 'react-router';

import { useCurrentUser } from '@/features/auth/AuthProvider';
import { Loading, LoadError, PageShell } from '@/shared/ui/Page';
import { Spinner } from '@/shared/ui/Spinner';
import { useToast } from '@/shared/ui/Toasts';

import { useStudentProfile, type StudentProfile } from './api';
import { SECTIONS, SectionFields, useProfileForm } from './sections';

function Wizard({ profile }: { profile: StudentProfile }) {
  const { draft, errors, set, save, saving } = useProfileForm(profile);
  const [index, setIndex] = useState(0);
  const navigate = useNavigate();
  const notify = useToast();
  const section = SECTIONS[index]!;
  const last = index === SECTIONS.length - 1;

  const next = async (event: FormEvent) => {
    event.preventDefault();
    const result = await save(section.fields);
    if (!result.ok) {
      if (result.message) notify('error', result.message);
      return;
    }
    if (last) {
      notify('success', 'Profil enregistré. À toi de jouer !');
      navigate('/chat', { replace: true });
    } else {
      setIndex(index + 1);
      window.scrollTo({ top: 0 });
    }
  };

  return (
    <form onSubmit={next} noValidate>
      <ol className="kt-steps list-unstyled d-flex gap-2 mb-8" aria-label="Étapes">
        {SECTIONS.map((s, i) => (
          <li key={s.id} className={`kt-step flex-grow-1 ${i < index ? 'done' : ''} ${i === index ? 'current' : ''}`} aria-current={i === index ? 'step' : undefined}>
            <span className="kt-step-bar" />
            <span className="fs-7 fw-semibold mt-2 d-block">{i + 1}. {s.title}</span>
          </li>
        ))}
      </ol>

      <h2 className="fs-3 fw-bold text-gray-900 mb-1">{section.title}</h2>
      <div className="text-muted fs-6 mb-6">{section.subtitle}</div>
      <SectionFields id={section.id} draft={draft} errors={errors} set={set} />

      <div className="kt-sticky-actions d-flex align-items-center gap-3">
        {index > 0 && (
          <button type="button" className="btn btn-light" onClick={() => setIndex(index - 1)} disabled={saving}>
            <ArrowLeft size={16} /> Retour
          </button>
        )}
        <button type="button" className="btn btn-link text-gray-600 ms-auto" onClick={() => navigate('/chat', { replace: true })} disabled={saving}>
          Plus tard
        </button>
        <button type="submit" className="btn kt-ai-gradient text-white fw-bold px-8" disabled={saving}>
          {saving ? <Spinner /> : last ? 'Terminer' : 'Continuer'}
        </button>
      </div>
    </form>
  );
}

/** Accueil d'un nouveau bachelier : son profil en trois étapes, chacune enregistrée aussitôt. */
export function OnboardingPage() {
  const user = useCurrentUser();
  const profile = useStudentProfile(user.roles.includes('bachelier'));
  if (!user.roles.includes('bachelier')) return <Navigate to="/profil" replace />;

  const firstName = user.full_name.split(' ')[0];
  return (
    <PageShell title={`Bienvenue ${firstName} !`} subtitle="Quelques questions pour que l'assistant te connaisse. Tu pourras tout modifier ensuite.">
      {profile.isPending ? <Loading /> : profile.isError ? <LoadError /> : <Wizard profile={profile.data} />}
    </PageShell>
  );
}
