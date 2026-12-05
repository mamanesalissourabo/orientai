import { BellOff, CalendarClock, CheckCheck, HeartHandshake, ShieldOff, UserCheck, UserX, type LucideIcon } from 'lucide-react';
import { useNavigate } from 'react-router';

import { formatRelative } from '@/shared/format';
import { Loading, LoadError, PageShell } from '@/shared/ui/Page';
import { useToast } from '@/shared/ui/Toasts';

import { useMarkAllRead, useMarkRead, useNotifications, type Notification, type NotificationKind } from './api';

const KINDS: Record<NotificationKind, { icon: LucideIcon; tone: string }> = {
  demande_acces: { icon: HeartHandshake, tone: 'primary' },
  acces_accepte: { icon: UserCheck, tone: 'success' },
  acces_refuse: { icon: UserX, tone: 'danger' },
  acces_retire: { icon: ShieldOff, tone: 'warning' },
  echeance: { icon: CalendarClock, tone: 'warning' },
};

function Item({ notification: n }: { notification: Notification }) {
  const navigate = useNavigate();
  const markRead = useMarkRead();
  const { icon: Icon, tone } = KINDS[n.kind];
  const unread = n.read_at === null;

  // Ouvrir une notification la marque comme lue, puis mène à l'écran concerné.
  const open = () => {
    if (unread) markRead.mutate(n.id);
    if (n.link) navigate(n.link);
  };

  return (
    <button type="button" onClick={open} className={`kt-notif w-100 text-start d-flex gap-4 ${unread ? 'kt-notif-unread' : ''}`}>
      <span className="symbol symbol-40px flex-shrink-0">
        <span className={`symbol-label bg-light-${tone}`}><Icon size={20} strokeWidth={1.8} className={`text-${tone}`} /></span>
      </span>
      <span className="d-flex flex-column flex-grow-1 min-w-0">
        <span className={`fs-6 text-gray-900 ${unread ? 'fw-bold' : 'fw-semibold'}`}>{n.title}</span>
        {n.body && <span className="fs-7 text-gray-600">{n.body}</span>}
        <span className="fs-8 text-muted mt-1">{formatRelative(n.created_at)}</span>
      </span>
      {unread && <span className="kt-notif-dot flex-shrink-0" aria-label="Non lue" />}
    </button>
  );
}

export function NotificationsPage() {
  const notifications = useNotifications();
  const markAll = useMarkAllRead();
  const notify = useToast();
  const hasUnread = notifications.data?.some((n) => n.read_at === null) ?? false;

  const readAll = () => markAll.mutate(undefined, { onError: () => notify('error', 'Action impossible pour le moment.') });

  const actions = hasUnread && (
    <button type="button" className="btn btn-sm btn-light" onClick={readAll} disabled={markAll.isPending}>
      <CheckCheck size={16} /> <span className="d-none d-sm-inline">Tout marquer comme lu</span>
    </button>
  );

  return (
    <PageShell title="Notifications" subtitle="Ce qui demande ton attention." actions={actions || undefined}>
      {notifications.isPending && <Loading />}
      {notifications.isError && <LoadError />}
      {notifications.data?.length === 0 && (
        <div className="text-center py-10 text-gray-600">
          <BellOff size={32} className="mb-3 text-gray-400" />
          <div className="fs-5 fw-semibold text-gray-800 mb-1">Aucune notification</div>
          <div>Demandes d'accès, réponses et rappels d'échéance des bourses suivies arriveront ici.</div>
        </div>
      )}
      <div className="d-flex flex-column gap-2">
        {notifications.data?.map((n) => <Item key={n.id} notification={n} />)}
      </div>
    </PageShell>
  );
}
