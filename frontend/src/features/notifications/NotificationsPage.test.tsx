import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';

import type { Notification } from './api';
import { NotificationsPage } from './NotificationsPage';

const markRead = vi.fn();
const markAll = vi.fn();
let items: Notification[] = [];

vi.mock('./api', () => ({
  useNotifications: () => ({ data: items, isPending: false, isError: false }),
  useMarkRead: () => ({ mutate: markRead }),
  useMarkAllRead: () => ({ mutate: markAll, isPending: false }),
}));

const notification = (id: string, read: boolean, link: string | null): Notification => ({
  id, kind: 'echeance', title: `Rappel ${id}`, body: null, link,
  created_at: new Date().toISOString(), read_at: read ? new Date().toISOString() : null,
});

const renderPage = () =>
  render(
    <MemoryRouter initialEntries={['/notifications']}>
      <Routes>
        <Route path="/notifications" element={<NotificationsPage />} />
        <Route path="/bourses/:slug" element={<div>Fiche bourse</div>} />
      </Routes>
    </MemoryRouter>,
  );

describe('NotificationsPage', () => {
  beforeEach(() => vi.clearAllMocks());

  it("marque comme lue puis ouvre l'écran concerné", () => {
    items = [notification('a', false, '/bourses/x')];
    renderPage();
    fireEvent.click(screen.getByText('Rappel a'));
    expect(markRead).toHaveBeenCalledWith('a');
    expect(screen.getByText('Fiche bourse')).toBeTruthy();
  });

  it('ne remarque pas une notification déjà lue', () => {
    items = [notification('b', true, null)];
    renderPage();
    fireEvent.click(screen.getByText('Rappel b'));
    expect(markRead).not.toHaveBeenCalled();
    expect(screen.queryByText('Tout marquer comme lu')).toBeNull();
  });

  it('propose de tout marquer comme lu quand il en reste', () => {
    items = [notification('c', false, null), notification('d', true, null)];
    renderPage();
    fireEvent.click(screen.getByText('Tout marquer comme lu'));
    expect(markAll).toHaveBeenCalledOnce();
  });
});
