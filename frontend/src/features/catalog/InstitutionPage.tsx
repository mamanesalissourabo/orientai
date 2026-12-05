import { AlertTriangle, ArrowLeft, ExternalLink, MapPin, MessageSquare } from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router';

import { useCurrentUser } from '@/features/auth/AuthProvider';
import { useStudentProfile } from '@/features/profile/api';
import { ApiError } from '@/shared/api/client';
import { formatDate, todayIso } from '@/shared/format';
import { Loading, LoadError, PageShell } from '@/shared/ui/Page';

import { useInstitution, type InstitutionDetail } from './api';
import { ProgramCard } from './components';
import { typeLabel } from './labels';

function Detail({ i, serie }: { i: InstitutionDetail; serie?: string | null }) {
  const navigate = useNavigate();
  const place = [i.city, i.region && i.region !== i.city ? i.region : null, i.country].filter(Boolean).join(', ');
  const expired = i.valid_until !== null && i.valid_until < todayIso();
  const ask = () => navigate('/chat', { state: { prompt: `Que me conseilles-tu de savoir sur ${i.acronym ?? i.name} avant de m'y inscrire ?` } });

  return (
    <>
      <div className="d-flex flex-wrap gap-2 mb-3">
        <span className={`badge fs-7 ${i.type === 'public' ? 'badge-light-primary' : 'badge-light'}`}>Établissement {typeLabel(i.type).toLowerCase()}</span>
      </div>
      <div className="d-inline-flex align-items-center gap-1 text-gray-700 fs-6 mb-6">
        <MapPin size={16} /> {place}
      </div>

      <div className="d-flex flex-wrap gap-2 mb-8">
        {i.website && (
          <a href={i.website} target="_blank" rel="noreferrer noopener" className="btn btn-sm btn-light">
            <ExternalLink size={16} /> Site de l'établissement
          </a>
        )}
        <button type="button" className="btn btn-sm btn-light-primary" onClick={ask}>
          <MessageSquare size={16} /> En parler à l'assistant
        </button>
      </div>

      {(i.freshness.stale || expired) && (
        <div className="alert alert-warning d-flex align-items-center gap-2">
          <AlertTriangle size={18} className="flex-shrink-0" />
          {expired
            ? `Les informations de la source étaient valables jusqu'au ${formatDate(i.valid_until!)} : vérifie qu'elles sont toujours à jour.`
            : `Fiche vérifiée le ${formatDate(i.freshness.verified_on)} : des informations ont pu changer depuis.`}
        </div>
      )}

      {i.description && (
        <section className="mb-8">
          <h2 className="fs-5 fw-bold text-gray-900 mb-3">Présentation</h2>
          <div className="text-gray-800 fs-6 kt-prewrap">{i.description}</div>
        </section>
      )}

      <section className="mb-8">
        <h2 className="fs-5 fw-bold text-gray-900 mb-3">Formations{i.programs.length > 0 && ` (${i.programs.length})`}</h2>
        {i.programs.length === 0 ? (
          <div className="text-gray-600">
            Les formations de cet établissement ne sont pas encore détaillées ici. Consulte son site ou contacte-le directement.
          </div>
        ) : (
          <div className="row g-4">
            {i.programs.map((p) => (
              <div className="col-12 col-lg-6" key={p.id}>
                <ProgramCard program={p} serie={serie} showInstitution={false} />
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="border-top border-gray-200 pt-5 text-gray-600 fs-7">
        <div>
          Source :{' '}
          {i.source.url ? (
            <a href={i.source.url} target="_blank" rel="noreferrer noopener" className="fw-semibold">{i.source.title}</a>
          ) : (
            <span className="fw-semibold">{i.source.title}</span>
          )}
          {i.source.publisher && ` — ${i.source.publisher}`}
        </div>
        <div>Consultée le {formatDate(i.source.consulted_on)} · fiche vérifiée le {formatDate(i.freshness.verified_on)}</div>
      </section>
    </>
  );
}

export function InstitutionPage() {
  const { slug = '' } = useParams();
  const user = useCurrentUser();
  const profile = useStudentProfile(user.roles.includes('bachelier'));
  const query = useInstitution(slug);
  const notFound = query.error instanceof ApiError && query.error.status === 404;
  const title = query.data ? `${query.data.name}${query.data.acronym ? ` (${query.data.acronym})` : ''}` : 'Établissement';

  const back = (
    <Link to="/catalogue" className="btn btn-sm btn-light">
      <ArrowLeft size={16} /> <span className="d-none d-sm-inline">Tous les établissements</span>
    </Link>
  );

  return (
    <PageShell title={title} actions={back}>
      {query.isPending && <Loading />}
      {notFound && <LoadError message="Cet établissement est introuvable." />}
      {query.isError && !notFound && <LoadError />}
      {query.data && <Detail i={query.data} serie={profile.data?.serie} />}
    </PageShell>
  );
}
