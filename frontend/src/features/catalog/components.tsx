import { BookOpen, Building2, Clock, DoorOpen, MapPin } from 'lucide-react';
import { Link } from 'react-router';

import type { InstitutionSummary, Program } from './api';
import { ACCESS_MODES, cityLabel, LEVELS, serieMatch, typeBadge, typeLabel } from './labels';

/** Série du bachelier face aux séries admises (affiché seulement si on peut conclure). */
export function SerieBadge({ admitted, serie }: { admitted: string[]; serie: string | null | undefined }) {
  const match = serieMatch(admitted, serie);
  if (match === 'unknown') return null;
  return match === 'listed' ? (
    <span className="badge badge-light-success fs-8">Ta série ({serie}) est admise</span>
  ) : (
    <span className="badge badge-light-warning fs-8">Ta série ({serie}) n'est pas listée</span>
  );
}

export function InstitutionCard({ institution: i }: { institution: InstitutionSummary }) {
  // Le pays n'est rappelé que hors du Niger (pays de l'élève).
  const city = cityLabel(i);
  const place = [city, i.region && i.region !== i.city ? i.region : null, i.country !== 'Niger' || !city ? i.country : null].filter(Boolean).join(', ');
  return (
    <Link to={`/catalogue/${i.slug}`} className="kt-opp-card h-100 d-flex flex-column text-reset">
      <div className="d-flex flex-wrap gap-2 mb-2">
        <span className={`badge fs-8 ${typeBadge(i.type)}`}>{typeLabel(i.type)}</span>
        {i.program_count > 0 && (
          <span className="badge badge-light-success fs-8">
            {i.program_count} formation{i.program_count > 1 ? 's' : ''} détaillée{i.program_count > 1 ? 's' : ''}
          </span>
        )}
      </div>
      <span className="fs-5 fw-bold text-gray-900 mb-1">
        {i.name}
        {i.acronym && <span className="text-gray-600 fw-semibold"> ({i.acronym})</span>}
      </span>
      <span className="d-inline-flex align-items-center gap-1 text-gray-700 fs-7 mt-auto pt-2">
        <MapPin size={14} /> {place}
      </span>
    </Link>
  );
}

export function ProgramCard({ program: p, serie, showInstitution = true }: { program: Program; serie?: string | null; showInstitution?: boolean }) {
  return (
    <div className="kt-opp-card h-100 d-flex flex-column">
      <div className="d-flex flex-wrap gap-2 mb-2">
        <span className="badge badge-light-primary fs-8">{LEVELS[p.level]}</span>
        <span className={`badge fs-8 ${p.access_mode === 'concours' ? 'badge-light-info' : 'badge-light'}`}>{ACCESS_MODES[p.access_mode]}</span>
        <SerieBadge admitted={p.series} serie={serie} />
      </div>
      <span className="fs-5 fw-bold text-gray-900 mb-1">{p.name}</span>
      <span className="text-gray-600 fs-7 mb-3">{p.domain}</span>
      {showInstitution && (
        <Link to={`/catalogue/${p.institution_slug}`} className="d-inline-flex align-items-center gap-1 fs-7 fw-semibold mb-2">
          <Building2 size={14} /> {p.institution_name}
        </Link>
      )}
      <div className="d-flex flex-column gap-1 fs-7 text-gray-700">
        <span className="d-inline-flex align-items-center gap-1">
          <DoorOpen size={14} /> Séries : {p.series.length ? p.series.join(', ') : 'non précisées'}
        </span>
        {p.duration_years !== null && (
          <span className="d-inline-flex align-items-center gap-1">
            <Clock size={14} /> {p.duration_years} an{p.duration_years > 1 ? 's' : ''}
          </span>
        )}
        {p.careers.length > 0 && (
          <span className="d-inline-flex align-items-start gap-1">
            <BookOpen size={14} className="flex-shrink-0 mt-1" /> Débouchés : {p.careers.join(', ')}
          </span>
        )}
      </div>
      {p.admission_notes && <div className="text-gray-600 fs-7 mt-3 kt-prewrap">{p.admission_notes}</div>}
    </div>
  );
}
