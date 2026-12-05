import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router';

import { AdminPage } from './AdminPage';
import type { FreshnessItem, Overview } from './api';

const runImport = vi.fn();
const startIngestion = vi.fn();
let roles = ['admin'];
let overview: Overview;
let freshnessArgs: unknown[] = [];

vi.mock('@/features/auth/AuthProvider', () => ({
  useCurrentUser: () => ({ id: 'u', email: 'admin@example.com', full_name: 'Admin', roles, created_at: '' }),
}));
vi.mock('@/shared/ui/Toasts', () => ({ useToast: () => vi.fn() }));

const item: FreshnessItem = {
  kind: 'etablissement', key: 'uam', name: 'Université Abdou Moumouni', verified_on: '2025-01-10',
  age_days: 694, status: 'a_verifier', file: 'datasets/catalog/niger.yaml', url: 'https://uam.edu.ne',
};

vi.mock('./api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('./api')>()),
  useAdminOverview: () => ({ data: overview, isPending: false, isError: false }),
  useFreshness: (...args: unknown[]) => {
    freshnessArgs = args;
    return { data: [item], isPending: false, isError: false };
  },
  useRuns: () => ({ data: [], isPending: false, isError: false }),
  useRunImport: () => ({ mutate: runImport, isPending: false }),
  useStartIngestion: () => ({ mutate: startIngestion, isPending: false }),
}));

const baseOverview = (): Overview => ({
  stats: { bacheliers: 16, parents: 4 },
  datasets: [
    { kind: 'catalogue', changed: true, last_run: null, progress: null },
    { kind: 'opportunites', changed: false, last_run: { id: 'r', kind: 'opportunites', status: 'reussi', started_at: new Date().toISOString(), finished_at: new Date().toISOString(), summary: { opportunities: 9, sources: 5 }, error: null }, progress: null },
    { kind: 'ingestion', changed: true, last_run: null, progress: null },
  ],
  freshness: [{ kind: 'etablissement', total: 3, a_verifier: 1, bientot: 0 }],
  stale_after_days: 365,
  errors: [],
});

const renderPage = (path = '/admin') =>
  render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/admin" element={<AdminPage />} />
        <Route path="/chat" element={<div>Accueil</div>} />
      </Routes>
    </MemoryRouter>,
  );

describe('AdminPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    roles = ['admin'];
    overview = baseOverview();
  });

  it("renvoie vers l'accueil un compte non administrateur", () => {
    roles = ['bachelier'];
    renderPage();
    expect(screen.getByText('Accueil')).toBeTruthy();
  });

  it("affiche l'état des données et lance un import", () => {
    renderPage();
    expect(screen.getByText('16')).toBeTruthy();
    expect(screen.getByText('9 opportunités · 5 sources')).toBeTruthy();
    fireEvent.click(screen.getAllByText('Importer les YAML')[0]!);
    expect(runImport).toHaveBeenCalledWith('catalogue', expect.anything());
  });

  it("demande confirmation avant de relancer l'indexation", () => {
    renderPage();
    fireEvent.click(screen.getByText("Relancer l'indexation"));
    expect(startIngestion).not.toHaveBeenCalled();
    fireEvent.click(screen.getByText('Lancer'));
    expect(startIngestion).toHaveBeenCalledOnce();
  });

  it("suit l'avancement d'une indexation en cours", () => {
    overview.datasets[2] = { kind: 'ingestion', changed: true, last_run: null, progress: { embedded: 250, total: 1000 } };
    renderPage();
    expect(screen.getByText(/250 \/ 1\s000 segments/)).toBeTruthy();
    expect((screen.getByText("Relancer l'indexation").closest('button') as HTMLButtonElement).disabled).toBe(true);
  });

  it('indique le fichier à modifier et filtre depuis l’URL', () => {
    renderPage('/admin?type=etablissement&statut=a_verifier');
    expect(freshnessArgs).toEqual(['etablissement', 'a_verifier']);
    expect(screen.getByText('datasets/catalog/niger.yaml')).toBeTruthy();
    expect(screen.getByText('uam')).toBeTruthy();
  });

  it('signale les fichiers illisibles', () => {
    overview.errors = ['opportunities/bourses.yaml : date invalide'];
    renderPage();
    expect(screen.getByText(/Fichiers illisibles/)).toBeTruthy();
  });
});
