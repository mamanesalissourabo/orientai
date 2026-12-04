import { GraduationCap, Users } from 'lucide-react';
import { useState, type FormEvent, type ReactNode } from 'react';
import { Link, useLocation, useNavigate } from 'react-router';

import { ApiError } from '@/shared/api/client';
import { BrandLogo } from '@/shared/ui/Avatar';
import { Spinner } from '@/shared/ui/Spinner';

import { useAuth, type RegisterData } from './AuthProvider';

const PASSWORD_MIN = 8;

function AuthCard({ title, subtitle, children, footer }: { title: string; subtitle: string; children: ReactNode; footer: ReactNode }) {
  return (
    <main className="kt-auth-page">
      <div className="card kt-ai-card kt-auth-card">
        <div className="card-body p-8 p-lg-12">
          <div className="d-flex align-items-center gap-3 mb-8">
            <BrandLogo size={45} />
            <span className="fs-2 fw-bold text-gray-900">OrientAI</span>
          </div>
          <h1 className="fs-2x fw-bold text-gray-900 mb-2">{title}</h1>
          <div className="text-gray-600 fs-6 mb-8">{subtitle}</div>
          {children}
          <div className="text-gray-600 fs-6 mt-8 text-center">{footer}</div>
        </div>
      </div>
    </main>
  );
}

const errorMessage = (error: unknown) =>
  error instanceof ApiError ? error.message : 'Impossible de joindre le serveur. Vérifie ta connexion.';

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const from = (useLocation().state as { from?: string } | null)?.from ?? '/';
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError(null);
    try {
      await login(String(form.get('email')), String(form.get('password')));
      navigate(from, { replace: true });
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  };

  return (
    <AuthCard
      title="Connexion"
      subtitle="Retrouve tes conversations et ton parcours d'orientation."
      footer={
        <>
          Pas encore de compte ? <Link to="/inscription" className="link-primary fw-semibold">Créer un compte</Link>
        </>
      }
    >
      <form onSubmit={submit} noValidate={false}>
        {error && <div className="alert alert-danger py-3" role="alert">{error}</div>}
        <label className="form-label fw-semibold" htmlFor="email">Adresse e-mail</label>
        <input id="email" name="email" type="email" className="form-control form-control-solid mb-5" autoComplete="email" required />
        <label className="form-label fw-semibold" htmlFor="password">Mot de passe</label>
        <input id="password" name="password" type="password" className="form-control form-control-solid mb-8" autoComplete="current-password" required />
        <button type="submit" className="btn kt-ai-gradient text-white fw-bold w-100" disabled={busy}>
          {busy ? <Spinner /> : 'Se connecter'}
        </button>
      </form>
    </AuthCard>
  );
}

const ROLES: { id: RegisterData['role'] & string; label: string; description: string; icon: typeof Users }[] = [
  { id: 'bachelier', label: 'Je suis bachelier', description: 'Je cherche mon orientation', icon: GraduationCap },
  { id: 'parent', label: 'Je suis parent', description: "J'accompagne mon enfant", icon: Users },
];

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [role, setRole] = useState<RegisterData['role']>('bachelier');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError(null);
    try {
      await register({
        full_name: String(form.get('full_name')).trim(),
        email: String(form.get('email')).trim(),
        password: String(form.get('password')),
        role,
      });
      // Un nouveau bachelier commence par son profil ; il peut le remettre à plus tard.
      navigate(role === 'bachelier' ? '/bienvenue' : '/', { replace: true });
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  };

  return (
    <AuthCard
      title="Créer un compte"
      subtitle="Gratuit. Tes informations restent privées."
      footer={
        <>
          Déjà inscrit ? <Link to="/connexion" className="link-primary fw-semibold">Se connecter</Link>
        </>
      }
    >
      <form onSubmit={submit}>
        {error && <div className="alert alert-danger py-3" role="alert">{error}</div>}
        <div className="row g-3 mb-6" role="radiogroup" aria-label="Profil">
          {ROLES.map(({ id, label, description, icon: Icon }) => (
            <div className="col-6" key={id}>
              <button
                type="button"
                role="radio"
                aria-checked={role === id}
                className={`kt-ai-persona w-100 text-start bg-transparent ${role === id ? 'active' : ''}`}
                onClick={() => setRole(id)}
              >
                <Icon size={22} strokeWidth={1.8} className="text-primary flex-shrink-0" />
                <span className="d-flex flex-column min-w-0">
                  <span className="fs-6 fw-semibold text-gray-900">{label}</span>
                  <span className="fs-7 text-muted">{description}</span>
                </span>
              </button>
            </div>
          ))}
        </div>
        <label className="form-label fw-semibold" htmlFor="full_name">Nom complet</label>
        <input id="full_name" name="full_name" className="form-control form-control-solid mb-5" autoComplete="name" minLength={2} maxLength={120} required />
        <label className="form-label fw-semibold" htmlFor="email">Adresse e-mail</label>
        <input id="email" name="email" type="email" className="form-control form-control-solid mb-5" autoComplete="email" required />
        <label className="form-label fw-semibold" htmlFor="password">Mot de passe</label>
        <input
          id="password"
          name="password"
          type="password"
          className="form-control form-control-solid mb-1"
          autoComplete="new-password"
          minLength={PASSWORD_MIN}
          maxLength={128}
          required
        />
        <div className="form-text mb-8">Au moins {PASSWORD_MIN} caractères.</div>
        <button type="submit" className="btn kt-ai-gradient text-white fw-bold w-100" disabled={busy}>
          {busy ? <Spinner /> : 'Créer mon compte'}
        </button>
      </form>
    </AuthCard>
  );
}
