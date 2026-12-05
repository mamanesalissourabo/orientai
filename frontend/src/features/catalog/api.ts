import { useInfiniteQuery, useQuery } from '@tanstack/react-query';

import { api, unwrap, type Schemas } from '@/shared/api/client';

export type InstitutionSummary = Schemas['InstitutionSummary'];
export type InstitutionDetail = Schemas['InstitutionDetail'];
export type Program = Schemas['ProgramRead'];
export type InstitutionType = Schemas['InstitutionType'];
export type AccessMode = Schemas['AccessMode'];
export type ProgramLevel = Schemas['ProgramLevel'];

export type InstitutionFilters = { q?: string; country?: string; region?: string; city?: string; type?: InstitutionType; with_programs?: boolean };
export type ProgramFilters = { q?: string; country?: string; level?: ProgramLevel };

export const PAGE_SIZE = 30;

export const catalogKeys = {
  institutions: (filters: InstitutionFilters) => ['catalog', 'institutions', filters] as const,
  institution: (slug: string) => ['catalog', 'institution', slug] as const,
  programs: (filters: ProgramFilters) => ['catalog', 'programs', filters] as const,
  cities: (country: string) => ['catalog', 'cities', country] as const,
  regions: (country: string) => ['catalog', 'regions', country] as const,
};

// Page suivante tant que la dernière était pleine.
const nextOffset = (last: unknown[], all: unknown[][]) => (last.length < PAGE_SIZE ? undefined : all.length * PAGE_SIZE);

export function useInstitutions(filters: InstitutionFilters) {
  return useInfiniteQuery({
    queryKey: catalogKeys.institutions(filters),
    queryFn: ({ pageParam }) =>
      unwrap(api.GET('/api/v1/catalog/institutions', { params: { query: { ...filters, limit: PAGE_SIZE, offset: pageParam } } })),
    initialPageParam: 0,
    getNextPageParam: nextOffset,
  });
}

/** Villes des établissements d'un pays (filtre « ville »). */
export function useCities(country: string | undefined) {
  return useQuery({
    queryKey: catalogKeys.cities(country ?? ''),
    queryFn: () => unwrap(api.GET('/api/v1/catalog/cities', { params: { query: { country } } })),
    enabled: !!country,
    staleTime: Infinity,
  });
}

/** Régions des établissements d'un pays (filtre « région »). */
export function useRegions(country: string | undefined) {
  return useQuery({
    queryKey: catalogKeys.regions(country ?? ''),
    queryFn: () => unwrap(api.GET('/api/v1/catalog/regions', { params: { query: { country } } })),
    enabled: !!country,
    staleTime: Infinity,
  });
}

export function useInstitution(slug: string) {
  return useQuery({
    queryKey: catalogKeys.institution(slug),
    queryFn: () => unwrap(api.GET('/api/v1/catalog/institutions/{slug}', { params: { path: { slug } } })),
  });
}

export function usePrograms(filters: ProgramFilters) {
  return useInfiniteQuery({
    queryKey: catalogKeys.programs(filters),
    queryFn: ({ pageParam }) =>
      unwrap(api.GET('/api/v1/catalog/programs', { params: { query: { ...filters, limit: PAGE_SIZE, offset: pageParam } } })),
    initialPageParam: 0,
    getNextPageParam: nextOffset,
  });
}
