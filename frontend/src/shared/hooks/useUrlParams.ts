import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router';

import { useDebounced } from './useDebounced';

/**
 * Filtres gardés dans l'URL : partageables, et retrouvés en revenant en arrière.
 * `set('pays', 'Maroc')` ou, pour changer plusieurs filtres à la fois (deux appels successifs
 * ne se cumulent pas), `set({ pays: 'Maroc', region: null })`.
 */
export function useUrlParams() {
  const [params, setParams] = useSearchParams();
  const set = useCallback(
    (nameOrValues: string | Record<string, string | null>, value: string | null = null) =>
      setParams(
        (current) => {
          const next = new URLSearchParams(current);
          const values = typeof nameOrValues === 'string' ? { [nameOrValues]: value } : nameOrValues;
          for (const [name, v] of Object.entries(values)) {
            if (v) next.set(name, v);
            else next.delete(name);
          }
          return next;
        },
        { replace: true },
      ),
    [setParams],
  );
  return [params, set] as const;
}

/** Texte de recherche : saisie immédiate, valeur appliquée (et écrite dans l'URL) après une pause. */
export function useUrlSearch(name = 'q') {
  const [params, set] = useUrlParams();
  const [text, setText] = useState(params.get(name) ?? '');
  const value = useDebounced(text.trim());
  useEffect(() => set(name, value || null), [name, value, set]);
  return { text, setText, value: value || undefined };
}
