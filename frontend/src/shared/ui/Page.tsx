import type { ReactNode } from 'react';

/** Page de contenu (profil, bourses…) : carte pleine hauteur, en-tête et zone centrée. */
export function PageShell({ title, subtitle, actions, children, wide = false }: { title: ReactNode; subtitle?: ReactNode; actions?: ReactNode; children: ReactNode; wide?: boolean }) {
  return (
    <div className="card kt-ai-card flex-grow-1 kt-page">
      <div className="card-header border-0 pt-6 flex-nowrap">
        <div className="card-title flex-column align-items-start min-w-0">
          <h1 className="fs-2 fw-bold text-gray-900 mb-1">{title}</h1>
          {subtitle && <span className="text-gray-600 fs-6 fw-normal">{subtitle}</span>}
        </div>
        {actions && <div className="card-toolbar">{actions}</div>}
      </div>
      <div className="card-body pt-4">
        <div className={wide ? 'kt-page-inner-wide' : 'kt-page-inner'}>{children}</div>
      </div>
    </div>
  );
}

export const Loading = ({ label = 'Chargement' }: { label?: string }) => (
  <div className="d-flex justify-content-center py-10">
    <span className="spinner-border text-primary" role="status" aria-label={label} />
  </div>
);

export const LoadError = ({ message = 'Chargement impossible. Réessaie dans un instant.' }: { message?: string }) => (
  <div className="alert alert-danger">{message}</div>
);
