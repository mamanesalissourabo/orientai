import { Bell } from 'lucide-react';
import { NavLink } from 'react-router';

import { useUnreadCount } from './api';

const label = (count: number) => (count > 0 ? `Notifications (${count} non lue${count > 1 ? 's' : ''})` : 'Notifications');
const short = (count: number) => (count > 99 ? '99+' : String(count));

/** Entrée « Notifications » de la barre latérale, avec le nombre de non lues. */
export function NotificationsNavItem({ onNavigate }: { onNavigate: () => void }) {
  const unread = useUnreadCount().data ?? 0;
  return (
    <NavLink to="/notifications" className={({ isActive }) => `kt-ai-history-item mb-1 ${isActive ? 'active' : ''}`} onClick={onNavigate} aria-label={label(unread)}>
      <Bell size={18} strokeWidth={1.8} />
      <span className="flex-grow-1 fw-semibold">Notifications</span>
      {unread > 0 && <span className="badge badge-danger">{short(unread)}</span>}
    </NavLink>
  );
}

/** Cloche avec pastille (rail replié, en-tête mobile). */
export function NotificationBell({ className }: { className: string }) {
  const unread = useUnreadCount().data ?? 0;
  return (
    <NavLink to="/notifications" className={`${className} position-relative`} title={label(unread)} aria-label={label(unread)}>
      <Bell size={20} strokeWidth={1.8} />
      {unread > 0 && <span className="kt-bell-count">{short(unread)}</span>}
    </NavLink>
  );
}
