import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { api, unwrap, type Schemas } from '@/shared/api/client';

export type StudentProfile = Schemas['StudentProfileRead'];
export type StudentProfileUpdate = Schemas['StudentProfileUpdate'];
export type SchoolResultIn = Schemas['SchoolResultIn'];
export type ParentProfile = Schemas['ParentProfileRead'];
export type Aisance = Schemas['Aisance'];
export type LienParental = Schemas['LienParental'];

export const profileKeys = {
  student: ['profile', 'student'] as const,
  parent: ['profile', 'parent'] as const,
};

export function useStudentProfile(enabled = true) {
  return useQuery({
    queryKey: profileKeys.student,
    queryFn: () => unwrap(api.GET('/api/v1/profiles/me/student')),
    enabled,
  });
}

/** Enregistre les champs modifiés puis, si besoin, les notes par matière. */
export function useSaveStudentProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ update, results }: { update: StudentProfileUpdate; results?: SchoolResultIn[] }) => {
      let profile: StudentProfile | undefined;
      if (Object.keys(update).length > 0) {
        profile = await unwrap(api.PATCH('/api/v1/profiles/me/student', { body: update }));
      }
      if (results) {
        profile = await unwrap(api.PUT('/api/v1/profiles/me/student/results', { body: results }));
      }
      return profile;
    },
    onSuccess: (profile) => {
      if (profile) queryClient.setQueryData(profileKeys.student, profile);
    },
  });
}

export function useParentProfile(enabled = true) {
  return useQuery({
    queryKey: profileKeys.parent,
    queryFn: () => unwrap(api.GET('/api/v1/profiles/me/parent')),
    enabled,
  });
}

export function useSaveParentProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (update: Schemas['ParentProfileUpdate']) => unwrap(api.PATCH('/api/v1/profiles/me/parent', { body: update })),
    onSuccess: (profile) => queryClient.setQueryData(profileKeys.parent, profile),
  });
}
