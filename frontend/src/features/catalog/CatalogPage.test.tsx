import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';

import { CatalogPage } from './CatalogPage';

const fetchNextPage = vi.fn();
const useInstitutions = vi.fn();
const usePrograms = vi.fn();
const useCities = vi.fn();
const useRegions = vi.fn();

const institution = (slug: string) => ({
  slug, name: `École ${slug}`, acronym: null, type: 'public', country: 'Niger', region: 'Maradi', city: 'Maradi', cities: ['Maradi'],
  program_count: 0, freshness: { verified_on: '2026-07-02', stale: false },
});

const infinite = (items: unknown[], hasNextPage: boolean) => ({
  isPending: false, isError: false, isFetching: false, isFetchingNextPage: false,
  data: { pages: [items], pageParams: [0] }, hasNextPage, fetchNextPage,
});

vi.mock('@/features/auth/AuthProvider', () => ({
  useCurrentUser: () => ({ id: 'u', email: 'e@example.com', full_name: 'Aïcha', roles: ['bachelier'], created_at: '' }),
}));
vi.mock('@/features/profile/api', () => ({ useStudentProfile: () => ({ data: { serie: 'D' } }) }));
vi.mock('./api', () => ({
  useInstitutions: (filters: unknown) => useInstitutions(filters),
  usePrograms: (filters: unknown) => usePrograms(filters),
  useCities: (country: unknown) => useCities(country),
  useRegions: (country: unknown) => useRegions(country),
}));

describe('CatalogPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useInstitutions.mockReturnValue(infinite([institution('a'), institution('b')], true));
    usePrograms.mockReturnValue(infinite([], false));
    useCities.mockReturnValue({ data: ['Agadir', 'Fès', 'Rabat'] });
    useRegions.mockReturnValue({ data: ['Bretagne', 'Île-de-France'] });
  });

  it('applique les filtres de l’URL et charge la page suivante à la demande', () => {
    render(<MemoryRouter initialEntries={['/catalogue?region=Maradi&statut=public&q=ecole']}><CatalogPage /></MemoryRouter>);
    // Niger par défaut (pays de l'élève).
    expect(useInstitutions).toHaveBeenLastCalledWith({ q: 'ecole', country: 'Niger', region: 'Maradi', city: undefined, type: 'public', with_programs: undefined });
    expect(screen.getByText('2+ résultats')).toBeTruthy();
    fireEvent.click(screen.getByText('Voir plus'));
    expect(fetchNextPage).toHaveBeenCalledOnce();
  });

  it('choisir le Maroc retire le filtre de région du Niger', () => {
    render(<MemoryRouter initialEntries={['/catalogue?region=Maradi']}><CatalogPage /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText('Pays'), { target: { value: 'Maroc' } });
    expect(useInstitutions).toHaveBeenLastCalledWith({ q: undefined, country: 'Maroc', region: undefined, city: undefined, type: undefined, with_programs: undefined });
    expect(screen.queryByLabelText('Région du Niger')).toBeNull();
    expect(useCities).toHaveBeenLastCalledWith('Maroc');
  });

  it('filtre le Maroc par ville, et oublie la ville en changeant de pays', () => {
    render(<MemoryRouter initialEntries={['/catalogue?pays=Maroc']}><CatalogPage /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText('Ville'), { target: { value: 'Fès' } });
    expect(useInstitutions).toHaveBeenLastCalledWith({ q: undefined, country: 'Maroc', region: undefined, city: 'Fès', type: undefined, with_programs: undefined });
    fireEvent.change(screen.getByLabelText('Pays'), { target: { value: 'Niger' } });
    expect(useInstitutions).toHaveBeenLastCalledWith({ q: undefined, country: 'Niger', region: undefined, city: undefined, type: undefined, with_programs: undefined });
    expect(screen.queryByLabelText('Ville')).toBeNull();
    expect(screen.getByLabelText('Région du Niger')).toBeTruthy();
  });

  it('filtre la France par région, avec les régions fournies par le serveur', () => {
    render(<MemoryRouter initialEntries={['/catalogue?pays=Maroc&ville=Fès']}><CatalogPage /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText('Pays'), { target: { value: 'France' } });
    expect(useRegions).toHaveBeenLastCalledWith('France');
    expect(screen.queryByLabelText('Ville')).toBeNull();
    fireEvent.change(screen.getByLabelText('Région'), { target: { value: 'Bretagne' } });
    expect(useInstitutions).toHaveBeenLastCalledWith({ q: undefined, country: 'France', region: 'Bretagne', city: undefined, type: undefined, with_programs: undefined });
  });

  it('propose « Tous les pays » malgré le Niger par défaut', () => {
    render(<MemoryRouter initialEntries={['/catalogue']}><CatalogPage /></MemoryRouter>);
    expect((screen.getByLabelText('Pays') as HTMLSelectElement).value).toBe('Niger');
    fireEvent.change(screen.getByLabelText('Pays'), { target: { value: 'tous' } });
    expect(useInstitutions).toHaveBeenLastCalledWith({ q: undefined, country: undefined, region: undefined, city: undefined, type: undefined, with_programs: undefined });
    fireEvent.change(screen.getByLabelText('Pays'), { target: { value: 'Niger' } });
    expect(useInstitutions).toHaveBeenLastCalledWith({ q: undefined, country: 'Niger', region: undefined, city: undefined, type: undefined, with_programs: undefined });
  });

  it("repart de filtres vides en changeant d'onglet", () => {
    render(<MemoryRouter initialEntries={['/catalogue?region=Maradi&q=ecole']}><CatalogPage /></MemoryRouter>);
    fireEvent.click(screen.getByRole('tab', { name: 'Formations' }));
    expect(usePrograms).toHaveBeenLastCalledWith({ q: undefined, country: undefined, level: undefined });
    expect(screen.getByText('Aucune formation ne correspond.')).toBeTruthy();
  });
});
