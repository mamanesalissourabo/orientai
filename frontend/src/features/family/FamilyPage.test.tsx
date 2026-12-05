import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router';

import type { LinkForParent, LinkForStudent } from './api';
import { FamilyPage } from './FamilyPage';

let roles = ['parent'];
const decide = vi.fn();
const requestAccess = vi.fn();

const children: LinkForParent[] = [
  { id: 'l1', status: 'en_attente', requested_email: 'fils@example.com', student_id: null, student_name: null, requested_at: '2026-12-01T10:00:00Z', responded_at: null, revoked_at: null },
  { id: 'l2', status: 'acceptee', requested_email: 'fille@example.com', student_id: 's2', student_name: 'Aïcha', requested_at: '2026-11-01T10:00:00Z', responded_at: '2026-11-02T10:00:00Z', revoked_at: null },
];
const parents: LinkForStudent[] = [
  { id: 'p1', status: 'en_attente', parent_name: 'Moussa', parent_email: 'moussa@example.com', requested_at: '2026-12-01T10:00:00Z', responded_at: null, revoked_at: null },
];

vi.mock('@/features/auth/AuthProvider', () => ({
  useCurrentUser: () => ({ id: 'u', email: 'e@example.com', full_name: 'Test', roles, created_at: '' }),
}));
vi.mock('./api', () => ({
  useChildren: () => ({ data: children, isPending: false, isError: false }),
  useParents: () => ({ data: parents, isPending: false, isError: false }),
  useRequestAccess: () => ({ mutateAsync: requestAccess, isPending: false }),
  useWithdraw: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useDecide: () => ({ mutateAsync: decide, isPending: false }),
}));

const renderPage = () => render(<MemoryRouter><FamilyPage /></MemoryRouter>);

describe('FamilyPage — parent', () => {
  beforeEach(() => {
    roles = ['parent'];
    requestAccess.mockReset();
  });

  it("identifie chaque demande par l'e-mail saisi, le nom n'apparaissant qu'une fois l'accès accordé", () => {
    renderPage();
    expect(screen.getByText('fils@example.com')).toBeTruthy();
    expect(screen.getByText('Aïcha')).toBeTruthy();
    const profileLinks = screen.getAllByRole('link', { name: /Voir son profil/ });
    expect(profileLinks).toHaveLength(1);
    expect(profileLinks[0]!.getAttribute('href')).toBe('/famille/s2');
  });

  it('affiche la réponse neutre du serveur après une demande', async () => {
    requestAccess.mockResolvedValue({ message: 'Si un compte bachelier correspond…' });
    renderPage();
    fireEvent.change(screen.getByLabelText(/E-mail du compte/), { target: { value: ' enfant@example.com ' } });
    fireEvent.click(screen.getByRole('button', { name: 'Demander l’accès' }));
    await waitFor(() => expect(screen.getByText('Si un compte bachelier correspond…')).toBeTruthy());
    expect(requestAccess).toHaveBeenCalledWith('enfant@example.com');
  });
});

describe('FamilyPage — bachelier', () => {
  beforeEach(() => {
    roles = ['bachelier'];
    decide.mockReset().mockResolvedValue({});
  });

  it('accepte une demande en attente', async () => {
    renderPage();
    expect(screen.getByText('moussa@example.com', { exact: false })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: /Accepter/ }));
    await waitFor(() => expect(decide).toHaveBeenCalledWith({ linkId: 'p1', decision: 'accept' }));
  });
});
