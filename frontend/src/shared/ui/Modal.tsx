import { AlertTriangle, X } from 'lucide-react';
import { useEffect, type ReactNode } from 'react';
import { createPortal } from 'react-dom';

type ModalProps = {
  open: boolean;
  onClose: () => void;
  title?: string;
  maxWidth?: number;
  children: ReactNode;
};

/** Modale Bootstrap / Metronic pilotée par l'état React (sans bootstrap.js). */
export function Modal({ open, onClose, title, maxWidth = 550, children }: ModalProps) {
  useEffect(() => {
    if (!open) return undefined;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    document.addEventListener('keydown', onKeyDown);
    document.body.classList.add('modal-open');
    return () => {
      document.removeEventListener('keydown', onKeyDown);
      document.body.classList.remove('modal-open');
    };
  }, [open, onClose]);

  if (!open) return null;

  return createPortal(
    <>
      <div
        className="modal fade show d-block"
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onMouseDown={(event) => event.target === event.currentTarget && onClose()}
      >
        <div className="modal-dialog modal-dialog-centered" style={{ maxWidth }}>
          <div className="modal-content">
            {title && (
              <div className="modal-header">
                <h2 className="fw-bold mb-0">{title}</h2>
                <button type="button" className="btn btn-sm btn-icon btn-active-color-primary" onClick={onClose} aria-label="Fermer">
                  <X size={22} />
                </button>
              </div>
            )}
            {children}
          </div>
        </div>
      </div>
      <div className="modal-backdrop fade show" />
    </>,
    document.body,
  );
}

type ConfirmProps = {
  open: boolean;
  message: string;
  confirmLabel?: string;
  onConfirm: () => void;
  onCancel: () => void;
};

/** Boîte de confirmation (remplace SweetAlert). */
export function ConfirmDialog({ open, message, confirmLabel = 'Confirmer', onConfirm, onCancel }: ConfirmProps) {
  return (
    <Modal open={open} onClose={onCancel} maxWidth={420}>
      <div className="modal-body text-center py-10 px-8">
        <AlertTriangle size={48} strokeWidth={1.5} className="text-warning mb-5" />
        <div className="fs-5 text-gray-800 mb-8">{message}</div>
        <div className="d-flex justify-content-center gap-3">
          <button type="button" className="btn btn-light" onClick={onCancel}>
            Annuler
          </button>
          <button type="button" className="btn btn-danger" onClick={onConfirm}>
            {confirmLabel}
          </button>
        </div>
      </div>
    </Modal>
  );
}
