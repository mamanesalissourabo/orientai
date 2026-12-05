import { Menu } from 'lucide-react';
import { useCallback, useState } from 'react';
import { Outlet } from 'react-router';

import { NotificationBell } from '@/features/notifications/NotificationBell';
import { BrandLogo } from '@/shared/ui/Avatar';

import { Rail, Sidebar } from './Sidebar';

const COLLAPSED_KEY = 'orientai-sidebar-collapsed';

const readCollapsed = () => {
  try {
    return localStorage.getItem(COLLAPSED_KEY) === '1';
  } catch {
    return false;
  }
};

/** Mise en page de l'espace connecté : barre latérale + contenu de la page. */
export function AppLayout() {
  const [navOpen, setNavOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(readCollapsed);
  const close = () => setNavOpen(false);

  // Choix mémorisé d'une visite à l'autre (ordinateur uniquement).
  const setCollapsedAndRemember = useCallback((value: boolean) => {
    setCollapsed(value);
    try {
      localStorage.setItem(COLLAPSED_KEY, value ? '1' : '0');
    } catch {
      /* navigation privée */
    }
  }, []);

  return (
    <div className="kt-ai-page">
      {/* En-tête mobile : logo + bouton d'ouverture du menu */}
      <div className="d-flex d-lg-none align-items-center justify-content-between mb-3 px-2">
        <span className="d-flex align-items-center gap-2">
          <BrandLogo size={35} />
          <span className="fs-4 fw-bold text-gray-900">OrientAI</span>
        </span>
        <span className="d-flex gap-2">
          <NotificationBell className="btn btn-icon btn-light" />
          <button type="button" className="btn btn-icon btn-light" onClick={() => setNavOpen(true)} aria-label="Ouvrir le menu" aria-expanded={navOpen}>
            <Menu size={20} />
          </button>
        </span>
      </div>

      <div className="d-flex flex-column flex-lg-row gap-4 h-100" id="kt_ai_layout">
        {collapsed && <Rail onExpand={() => setCollapsedAndRemember(false)} />}
        <Sidebar open={navOpen} onClose={close} collapsed={collapsed} onCollapse={() => setCollapsedAndRemember(true)} />
        {navOpen && <div className="kt-sidebar-backdrop d-lg-none" onClick={close} aria-hidden="true" />}
        <main className="flex-lg-row-fluid d-flex flex-column min-w-0">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
