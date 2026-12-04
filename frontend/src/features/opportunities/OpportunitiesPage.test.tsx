import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';

import type { Opportunity, SavedOpportunity } from './api';
import { OpportunitiesPage } from './OpportunitiesPage';

const mutateAsync = vi.fn();

const opportunity = (slug: string, status: 'eligible' | 'non_eligible'): Opportunity => ({
  slug,
  kind: 'bourse',
  title: `Bourse ${slug}`,
  provider: 'ANAB',
  destination: 'Maroc',
  levels: ['licence'],
  key_date: null,
  freshness: { verified_on: '2026-07-02', stale: false },
  eligibility: { status, reasons: [], missing: [], to_confirm: [] },
});

const saved: SavedOpportunity[] = [
  { opportunity: opportunity('amci', 'eligible'), status: 'interesse', notes: 'Mes pièces', saved_at: '', updated_at: '' },
];

vi.mock('@/features/auth/AuthProvider', () => ({
  useCurrentUser: () => ({ id: 'u', email: 'e@example.com', full_name: 'Aïcha Moussa', roles: ['bachelier'], created_at: '' }),
}));

vi.mock('./api', () => ({
  useOpportunities: () => ({ data: [opportunity('amci', 'eligible'), opportunity('turquie', 'non_eligible')], isPending: false, isError: false, isFetching: false }),
  useSavedOpportunities: () => ({ data: saved, isPending: false, isError: false }),
  useSaveOpportunity: () => ({ mutateAsync, isPending: false }),
  useUnsaveOpportunity: () => ({ mutateAsync: vi.fn(), isPending: false }),
}));

const renderAt = (url: string) =>
  render(
    <MemoryRouter initialEntries={[url]}>
      <OpportunitiesPage />
    </MemoryRouter>,
  );

describe('OpportunitiesPage', () => {
  beforeEach(() => mutateAsync.mockReset());

  it('masque les opportunités inaccessibles quand le filtre est actif', () => {
    renderAt('/bourses?eligible=1');
    expect(screen.getByText('Bourse amci')).toBeTruthy();
    expect(screen.queryByText('Bourse turquie')).toBeNull();
  });

  it('garde les notes quand on change le statut (le PUT remplace tout)', () => {
    renderAt('/bourses?vue=suivi');
    fireEvent.change(screen.getByLabelText('Où en es-tu ?'), { target: { value: 'deposee' } });
    expect(mutateAsync).toHaveBeenCalledWith({ slug: 'amci', status: 'deposee', notes: 'Mes pièces' });
  });

  it("n'enregistre les notes que si elles ont changé", () => {
    renderAt('/bourses?vue=suivi');
    const notes = screen.getByLabelText('Mes notes');
    fireEvent.blur(notes);
    expect(mutateAsync).not.toHaveBeenCalled();
    fireEvent.change(notes, { target: { value: 'Passeport à refaire' } });
    fireEvent.blur(notes);
    expect(mutateAsync).toHaveBeenCalledWith({ slug: 'amci', status: 'interesse', notes: 'Passeport à refaire' });
  });
});
