import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode, type RefObject } from 'react';
import { createPortal } from 'react-dom';

export type Placement = 'top-start' | 'bottom-start' | 'bottom-end' | 'right-start' | 'right-end';

type Props = {
  open: boolean;
  onClose: () => void;
  anchorRef: RefObject<HTMLElement | null>;
  placement?: Placement;
  /** [décalage, distance] en px, comme data-kt-menu-offset de Metronic. */
  offset?: [number, number];
  className?: string;
  style?: CSSProperties;
  children: ReactNode;
};

/**
 * Menu déroulant au style Metronic (remplace le JavaScript KTMenu). Rendu dans un
 * portail en position fixe : jamais coupé par un parent qui défile.
 */
export function Dropdown({ open, onClose, anchorRef, placement = 'bottom-start', offset = [0, 8], className = '', style, children }: Props) {
  const menuRef = useRef<HTMLDivElement>(null);
  const [position, setPosition] = useState<{ top: number; left: number } | null>(null);
  const [skid, dist] = offset;

  useLayoutEffect(() => {
    // Fermé : rien à positionner (recalculé avant l'affichage à la réouverture).
    if (!open) return undefined;
    const update = () => {
      const anchor = anchorRef.current?.getBoundingClientRect();
      const menu = menuRef.current?.getBoundingClientRect();
      if (!anchor || !menu) return;
      let top: number;
      let left: number;
      switch (placement) {
        case 'top-start':
          top = anchor.top - menu.height - dist;
          left = anchor.left + skid;
          break;
        case 'right-start':
          top = anchor.top + skid;
          left = anchor.right + dist;
          break;
        case 'right-end':
          top = anchor.bottom - menu.height + skid;
          left = anchor.right + dist;
          break;
        case 'bottom-end':
          top = anchor.bottom + dist;
          left = anchor.right - menu.width + skid;
          break;
        default:
          top = anchor.bottom + dist;
          left = anchor.left + skid;
      }
      top = Math.max(8, Math.min(top, window.innerHeight - menu.height - 8));
      left = Math.max(8, Math.min(left, window.innerWidth - menu.width - 8));
      setPosition({ top, left });
    };
    update();
    window.addEventListener('resize', update);
    window.addEventListener('scroll', update, true);
    return () => {
      window.removeEventListener('resize', update);
      window.removeEventListener('scroll', update, true);
    };
  }, [open, placement, anchorRef, skid, dist]);

  useEffect(() => {
    if (!open) return undefined;
    const onPointerDown = (event: MouseEvent) => {
      const target = event.target as Node;
      if (menuRef.current?.contains(target) || anchorRef.current?.contains(target)) return;
      onClose();
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    document.addEventListener('mousedown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('mousedown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [open, onClose, anchorRef]);

  if (!open) return null;

  return createPortal(
    <div
      ref={menuRef}
      role="menu"
      className={`menu menu-sub menu-sub-dropdown menu-column menu-rounded show ${className}`}
      style={{
        position: 'fixed',
        zIndex: 1060,
        top: position?.top ?? 0,
        left: position?.left ?? 0,
        visibility: position ? 'visible' : 'hidden',
        ...style,
      }}
    >
      {children}
    </div>,
    document.body,
  );
}
