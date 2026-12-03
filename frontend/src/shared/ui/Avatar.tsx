/** Logo OrientAI : boussole stylisée sur le dégradé de la marque. */
export function BrandLogo({ size = 40 }: { size?: number }) {
  return (
    <div className={`symbol symbol-${size}px symbol-circle`}>
      <span className="symbol-label kt-ai-gradient">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <circle cx="12" cy="12" r="9" />
          <path d="m15.5 8.5-2 5-5 2 2-5z" />
        </svg>
      </span>
    </div>
  );
}

const initials = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join('');

/** Avatar à initiales (aucune photo n'est demandée aux utilisateurs). */
export function InitialsAvatar({ name, size = 40, className = '' }: { name: string; size?: number; className?: string }) {
  return (
    <div className={`symbol symbol-${size}px symbol-circle ${className}`}>
      <span className="symbol-label bg-light-primary text-primary fw-bold">{initials(name) || '?'}</span>
    </div>
  );
}
