import type { ReactNode } from 'react';

export function Spinner({ className = '' }: { className?: string }) {
  return <span className={`spinner-border spinner-border-sm align-middle ${className}`} role="status" aria-label="Chargement" />;
}

export function FullPageSpinner() {
  return (
    <div className="d-flex align-items-center justify-content-center min-vh-100">
      <span className="spinner-border text-primary" role="status" aria-label="Chargement" />
    </div>
  );
}

/** État vide ou erreur d'une liste : message centré, action facultative. */
export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="text-center py-10 px-5">
      <div className="fs-5 fw-semibold text-gray-800 mb-2">{title}</div>
      {children && <div className="text-muted">{children}</div>}
    </div>
  );
}
