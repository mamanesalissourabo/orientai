import { Plus, X } from 'lucide-react';
import { useId, useState, type KeyboardEvent, type ReactNode } from 'react';

/** Libellé + contrôle + aide ou erreur. */
export function Field({ label, htmlFor, hint, error, children }: { label: string; htmlFor?: string; hint?: string; error?: string; children: ReactNode }) {
  return (
    <div className="mb-6">
      <label className="form-label fw-semibold" htmlFor={htmlFor}>{label}</label>
      {children}
      {error ? <div className="invalid-feedback d-block">{error}</div> : hint && <div className="form-text">{hint}</div>}
    </div>
  );
}

/** Choix unique sous forme de pastilles (plus pratique qu'une liste déroulante sur mobile). */
export function ChoiceGroup<T extends string>({ label, value, options, onChange }: { label: string; value: T | ''; options: { value: T; label: string }[]; onChange: (value: T | '') => void }) {
  return (
    <div className="mb-6">
      <div className="form-label fw-semibold">{label}</div>
      <div className="d-flex flex-wrap gap-2" role="radiogroup" aria-label={label}>
        {options.map((o) => (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={value === o.value}
            className={`btn btn-sm kt-choice ${value === o.value ? 'active' : ''}`}
            // Un second clic désélectionne : on peut toujours revenir à « non renseigné ».
            onClick={() => onChange(value === o.value ? '' : o.value)}
          >
            {o.label}
          </button>
        ))}
      </div>
    </div>
  );
}

const MAX_TAGS = 20;

/** Liste de mots-clés : saisie libre (Entrée ou virgule) et suggestions en un clic. */
export function TagInput({ label, values, suggestions, placeholder, hint, onChange }: { label: string; values: string[]; suggestions: string[]; placeholder?: string; hint?: string; onChange: (values: string[]) => void }) {
  const id = useId();
  const [text, setText] = useState('');
  const has = (v: string) => values.some((x) => x.toLowerCase() === v.toLowerCase());
  const full = values.length >= MAX_TAGS;

  const add = (raw: string) => {
    const value = raw.trim().slice(0, 60);
    if (value && !has(value) && !full) onChange([...values, value]);
    setText('');
  };
  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' || e.key === ',') {
      e.preventDefault();
      add(text);
    } else if (e.key === 'Backspace' && !text && values.length) {
      onChange(values.slice(0, -1));
    }
  };
  const remaining = suggestions.filter((s) => !has(s));

  return (
    <div className="mb-6">
      <label className="form-label fw-semibold" htmlFor={id}>{label}</label>
      <div className="form-control form-control-solid d-flex flex-wrap align-items-center gap-2 kt-tags">
        {values.map((v) => (
          <span key={v} className="badge badge-light-primary fs-7 fw-semibold d-inline-flex align-items-center gap-1 py-2">
            {v}
            <button type="button" className="btn btn-icon w-15px h-15px p-0 text-primary" onClick={() => onChange(values.filter((x) => x !== v))} aria-label={`Retirer ${v}`}>
              <X size={12} />
            </button>
          </span>
        ))}
        <input
          id={id}
          className="border-0 bg-transparent flex-grow-1 kt-tags-input"
          value={text}
          placeholder={values.length ? '' : placeholder}
          disabled={full}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={onKeyDown}
          onBlur={() => text.trim() && add(text)}
        />
      </div>
      {hint && <div className="form-text">{hint}</div>}
      {remaining.length > 0 && !full && (
        <div className="d-flex flex-wrap gap-2 mt-3">
          {remaining.map((s) => (
            <button key={s} type="button" className="btn btn-sm kt-choice kt-choice-suggest" onClick={() => add(s)}>
              <Plus size={12} /> {s}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
