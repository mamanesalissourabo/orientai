import { AlertTriangle, CheckCircle2, Info, X, XCircle, type LucideIcon } from 'lucide-react';
import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from 'react';
import { createPortal } from 'react-dom';

export type ToastType = 'success' | 'info' | 'warning' | 'error';
type Notify = (type: ToastType, message: string) => void;
type Toast = { id: number; type: ToastType; message: string };

const STYLES: Record<ToastType, { icon: LucideIcon; className: string }> = {
  success: { icon: CheckCircle2, className: 'text-success' },
  info: { icon: Info, className: 'text-primary' },
  warning: { icon: AlertTriangle, className: 'text-warning' },
  error: { icon: XCircle, className: 'text-danger' },
};

const ToastContext = createContext<Notify>(() => {});

/** Notifications légères (remplace toastr) : const notify = useToast(); notify('success', 'Enregistré.') */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const nextId = useRef(0);

  const dismiss = useCallback((id: number) => setToasts((list) => list.filter((t) => t.id !== id)), []);

  const notify = useCallback<Notify>(
    (type, message) => {
      const id = ++nextId.current;
      setToasts((list) => [...list, { id, type, message }]);
      setTimeout(() => dismiss(id), 4000);
    },
    [dismiss],
  );

  return (
    <ToastContext.Provider value={notify}>
      {children}
      {createPortal(
        <div className="kt-ai-toasts" aria-live="polite">
          {toasts.map(({ id, type, message }) => {
            const { icon: Icon, className } = STYLES[type];
            return (
              <div key={id} className="kt-ai-toast" role="status">
                <Icon size={18} className={className} />
                <span className="flex-grow-1">{message}</span>
                <button type="button" className="btn btn-icon btn-sm w-25px h-25px" onClick={() => dismiss(id)} aria-label="Fermer">
                  <X size={14} />
                </button>
              </div>
            );
          })}
        </div>,
        document.body,
      )}
    </ToastContext.Provider>
  );
}

export const useToast = (): Notify => useContext(ToastContext);
