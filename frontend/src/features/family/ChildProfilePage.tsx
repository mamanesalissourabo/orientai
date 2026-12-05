import { ArrowLeft } from 'lucide-react';
import { Link, useParams } from 'react-router';

import { ProfileSummary } from '@/features/profile/ProfileSummary';
import { ApiError } from '@/shared/api/client';
import { Loading, LoadError, PageShell } from '@/shared/ui/Page';

import { useChildProfile, useChildren } from './api';

/** Profil d'un enfant, consultable tant que l'accès est accordé. */
export function ChildProfilePage() {
  const { studentId = '' } = useParams();
  const profile = useChildProfile(studentId);
  const children = useChildren();
  const name = children.data?.find((l) => l.student_id === studentId)?.student_name;
  // 404 : accès jamais accordé, refusé ou retiré depuis (le serveur ne distingue pas).
  const denied = profile.error instanceof ApiError && profile.error.status === 404;

  const back = (
    <Link to="/famille" className="btn btn-sm btn-light">
      <ArrowLeft size={16} /> <span className="d-none d-sm-inline">Mes demandes</span>
    </Link>
  );

  return (
    <PageShell title={name ? `Profil de ${name}` : 'Profil de mon enfant'} subtitle="Lecture seule : seul ton enfant peut le modifier." actions={back}>
      {profile.isPending && <Loading />}
      {denied && <LoadError message="Ce profil n'est pas (ou plus) accessible : l'accès a peut-être été retiré." />}
      {profile.isError && !denied && <LoadError />}
      {profile.data && <ProfileSummary profile={profile.data} />}
    </PageShell>
  );
}
