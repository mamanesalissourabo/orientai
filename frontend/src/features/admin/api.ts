import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api, unwrap, type Schemas } from '@/shared/api/client';

export type Overview = Schemas['Overview'];
export type DatasetState = Schemas['DatasetState'];
export type Run = Schemas['RunRead'];
export type RunKind = Schemas['RunKind'];
export type FreshnessItem = Schemas['FreshnessItemRead'];
export type ItemKind = Schemas['ItemKind'];
export type FreshnessStatus = Schemas['FreshnessStatus'];
export type ImportKind = Exclude<RunKind, 'ingestion'>;

export const adminKeys = {
  all: ['admin'] as const,
  overview: ['admin', 'overview'] as const,
  freshness: (kind?: ItemKind, status?: FreshnessStatus) => ['admin', 'freshness', kind ?? null, status ?? null] as const,
  runs: ['admin', 'runs'] as const,
};

/** Une ingestion tourne : l'aperçu est rafraîchi pour suivre l'avancement. */
export const isRunning = (overview?: Overview) =>
  overview?.datasets.some((d) => Boolean(d.progress) || d.last_run?.status === 'en_cours') ?? false;

export function useAdminOverview(enabled = true) {
  return useQuery({
    enabled,
    queryKey: adminKeys.overview,
    queryFn: () => unwrap(api.GET('/api/v1/admin/overview')),
    refetchInterval: (query) => (isRunning(query.state.data) ? 3_000 : false),
  });
}

export function useFreshness(kind?: ItemKind, status?: FreshnessStatus) {
  return useQuery({
    queryKey: adminKeys.freshness(kind, status),
    queryFn: () => unwrap(api.GET('/api/v1/admin/freshness', { params: { query: { kind, status } } })),
  });
}

export function useRuns(refresh: boolean) {
  return useQuery({
    queryKey: adminKeys.runs,
    queryFn: () => unwrap(api.GET('/api/v1/admin/runs')),
    refetchInterval: refresh ? 3_000 : false,
  });
}

export function useRunImport() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (kind: ImportKind) => unwrap(api.POST('/api/v1/admin/imports/{kind}', { params: { path: { kind } } })),
    // Un import refusé est aussi journalisé : on rafraîchit dans tous les cas.
    onSettled: () => queryClient.invalidateQueries({ queryKey: adminKeys.all }),
  });
}

export function useStartIngestion() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => unwrap(api.POST('/api/v1/admin/ingestion')),
    onSettled: () => queryClient.invalidateQueries({ queryKey: adminKeys.all }),
  });
}
