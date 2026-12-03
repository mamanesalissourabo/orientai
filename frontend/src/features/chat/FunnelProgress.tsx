import { FUNNEL_STEPS, stepIndex, type StepId } from './model';

/** Étape du parcours d'orientation : « Étape 2/7 · Choix de la filière » + barre segmentée. */
export function FunnelProgress({ step }: { step: StepId | undefined }) {
  const current = stepIndex(step);
  const title = FUNNEL_STEPS[current]?.title;
  return (
    <div className="kt-funnel" aria-label={`Étape ${current + 1} sur ${FUNNEL_STEPS.length} : ${title}`}>
      <div className="fs-7 text-muted mb-1">
        Étape {current + 1}/{FUNNEL_STEPS.length} · <span className="fw-semibold text-gray-800">{title}</span>
      </div>
      <div className="d-flex gap-1" aria-hidden="true">
        {FUNNEL_STEPS.map((s, index) => (
          <span key={s.id} title={s.title} className={`kt-funnel-segment ${index < current ? 'done' : index === current ? 'current' : ''}`} />
        ))}
      </div>
    </div>
  );
}
