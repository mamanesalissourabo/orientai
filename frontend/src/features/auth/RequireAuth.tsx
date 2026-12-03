import type { ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router';

import { FullPageSpinner } from '@/shared/ui/Spinner';

import { useAuth } from './AuthProvider';

/** Garde de route : redirige vers la connexion en mémorisant la page demandée. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const location = useLocation();
  if (status === 'loading') return <FullPageSpinner />;
  if (status === 'anonymous') return <Navigate to="/connexion" replace state={{ from: location.pathname }} />;
  return children;
}

/** Pages publiques (connexion, inscription) : un utilisateur connecté va à l'accueil. */
export function PublicOnly({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  if (status === 'loading') return <FullPageSpinner />;
  if (status === 'authenticated') return <Navigate to="/" replace />;
  return children;
}
