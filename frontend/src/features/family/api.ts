import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api, unwrap, type Schemas } from '@/shared/api/client';

export type LinkForParent = Schemas['LinkForParent'];
export type LinkForStudent = Schemas['LinkForStudent'];
export type LinkStatus = Schemas['LinkStatus'];

export const familyKeys = {
  children: ['family', 'children'] as const,
  childProfile: (studentId: string) => ['family', 'children', studentId, 'profile'] as const,
  parents: ['family', 'parents'] as const,
};

// --- Parent -----------------------------------------------------------------

export function useChildren() {
  return useQuery({ queryKey: familyKeys.children, queryFn: () => unwrap(api.GET('/api/v1/family/children')) });
}

export function useRequestAccess() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (studentEmail: string) => unwrap(api.POST('/api/v1/family/requests', { body: { student_email: studentEmail } })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: familyKeys.children }),
  });
}

export function useWithdraw() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (linkId: string) => unwrap(api.POST('/api/v1/family/children/{link_id}/withdraw', { params: { path: { link_id: linkId } } })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: familyKeys.children }),
  });
}

export function useChildProfile(studentId: string) {
  return useQuery({
    queryKey: familyKeys.childProfile(studentId),
    queryFn: () => unwrap(api.GET('/api/v1/family/children/{student_id}/profile', { params: { path: { student_id: studentId } } })),
  });
}

// --- Bachelier --------------------------------------------------------------

export function useParents(enabled = true) {
  return useQuery({
    queryKey: familyKeys.parents,
    queryFn: () => unwrap(api.GET('/api/v1/family/parents')),
    enabled,
    // Une nouvelle demande d'un parent apparaît (badge du menu) sans recharger la page.
    refetchInterval: 60_000,
  });
}

export type StudentDecision = 'accept' | 'refuse' | 'revoke';

export function useDecide() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ linkId, decision }: { linkId: string; decision: StudentDecision }) => {
      const params = { params: { path: { link_id: linkId } } };
      if (decision === 'accept') return unwrap(api.POST('/api/v1/family/parents/{link_id}/accept', params));
      if (decision === 'refuse') return unwrap(api.POST('/api/v1/family/parents/{link_id}/refuse', params));
      return unwrap(api.POST('/api/v1/family/parents/{link_id}/revoke', params));
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: familyKeys.parents }),
  });
}
