import { createBrowserRouter, Navigate } from 'react-router';

import { LoginPage, RegisterPage } from '@/features/auth/AuthPages';
import { PublicOnly, RequireAuth } from '@/features/auth/RequireAuth';

import { AppLayout } from './layout/AppLayout';

// Pages chargées à la demande : le premier écran (connexion) reste léger sur mobile.
export const router = createBrowserRouter([
  { path: '/connexion', element: <PublicOnly><LoginPage /></PublicOnly> },
  { path: '/inscription', element: <PublicOnly><RegisterPage /></PublicOnly> },
  {
    element: <RequireAuth><AppLayout /></RequireAuth>,
    children: [
      { index: true, element: <Navigate to="/chat" replace /> },
      // Segment facultatif : une seule route, donc la page n'est pas remontée quand une
      // nouvelle conversation reçoit son identifiant (la réponse continue de s'afficher).
      { path: 'chat/:conversationId?', lazy: () => import('@/features/chat/ChatPage').then((m) => ({ Component: m.ChatPage })) },
      { path: 'bourses', lazy: () => import('@/features/opportunities/OpportunitiesPage').then((m) => ({ Component: m.OpportunitiesPage })) },
      { path: 'bourses/:slug', lazy: () => import('@/features/opportunities/OpportunityDetailPage').then((m) => ({ Component: m.OpportunityDetailPage })) },
      { path: 'catalogue', lazy: () => import('@/features/catalog/CatalogPage').then((m) => ({ Component: m.CatalogPage })) },
      { path: 'catalogue/:slug', lazy: () => import('@/features/catalog/InstitutionPage').then((m) => ({ Component: m.InstitutionPage })) },
      { path: 'famille', lazy: () => import('@/features/family/FamilyPage').then((m) => ({ Component: m.FamilyPage })) },
      { path: 'famille/:studentId', lazy: () => import('@/features/family/ChildProfilePage').then((m) => ({ Component: m.ChildProfilePage })) },
      { path: 'notifications', lazy: () => import('@/features/notifications/NotificationsPage').then((m) => ({ Component: m.NotificationsPage })) },
      { path: 'profil', lazy: () => import('@/features/profile/ProfilePage').then((m) => ({ Component: m.ProfilePage })) },
      { path: 'admin', lazy: () => import('@/features/admin/AdminPage').then((m) => ({ Component: m.AdminPage })) },
      { path: 'bienvenue', lazy: () => import('@/features/profile/OnboardingPage').then((m) => ({ Component: m.OnboardingPage })) },
      { path: '*', element: <Navigate to="/chat" replace /> },
    ],
  },
]);
