import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api, unwrap, type Schemas } from '@/shared/api/client';

export type Opportunity = Schemas['OpportunitySummary'];
export type OpportunityDetail = Schemas['OpportunityDetail'];
export type SavedOpportunity = Schemas['SavedOpportunityRead'];
export type OpportunityKind = Schemas['OpportunityKind'];
export type ApplicationStatus = Schemas['ApplicationStatus'];
export type Eligibility = Schemas['Eligibility'];
export type ProgramLevel = Schemas['ProgramLevel'];

export type OpportunityFilters = {
  kind?: OpportunityKind;
  destination?: string;
  q?: string;
  upcoming?: boolean;
};

export const opportunityKeys = {
  all: ['opportunities'] as const,
  list: (filters: OpportunityFilters) => ['opportunities', 'list', filters] as const,
  detail: (slug: string) => ['opportunities', 'detail', slug] as const,
  saved: ['opportunities', 'saved'] as const,
};

export function useOpportunities(filters: OpportunityFilters) {
  return useQuery({
    queryKey: opportunityKeys.list(filters),
    queryFn: () => unwrap(api.GET('/api/v1/opportunities', { params: { query: { ...filters, limit: 100 } } })),
    // Les résultats précédents restent affichés pendant qu'on change de filtre.
    placeholderData: keepPreviousData,
  });
}

export function useOpportunity(slug: string) {
  return useQuery({
    queryKey: opportunityKeys.detail(slug),
    queryFn: () => unwrap(api.GET('/api/v1/opportunities/{slug}', { params: { path: { slug } } })),
  });
}

/** Opportunités suivies par le bachelier (désactivé pour les autres rôles). */
export function useSavedOpportunities(enabled: boolean) {
  return useQuery({
    queryKey: opportunityKeys.saved,
    queryFn: () => unwrap(api.GET('/api/v1/opportunities/saved')),
    enabled,
  });
}

/** PUT complet : statut ET notes sont remplacés, il faut toujours envoyer les deux. */
export function useSaveOpportunity() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ slug, status, notes }: { slug: string; status: ApplicationStatus; notes: string | null }) =>
      unwrap(api.PUT('/api/v1/opportunities/{slug}/save', { params: { path: { slug } }, body: { status, notes } })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: opportunityKeys.saved }),
  });
}

export function useUnsaveOpportunity() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (slug: string) => unwrap(api.DELETE('/api/v1/opportunities/{slug}/save', { params: { path: { slug } } })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: opportunityKeys.saved }),
  });
}
