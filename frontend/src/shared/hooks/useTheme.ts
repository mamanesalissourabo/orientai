import { useCallback, useState } from 'react';

const STORAGE_KEY = 'data-bs-theme'; // même clé que le modèle Metronic

const readTheme = () => (document.documentElement.getAttribute('data-bs-theme') === 'dark' ? 'dark' : 'light');

/** Thème clair / sombre, piloté par l'attribut `data-bs-theme` de Metronic sur <html>. */
export function useTheme() {
  const [theme, setTheme] = useState<'light' | 'dark'>(readTheme);

  const toggleTheme = useCallback(() => {
    const next = readTheme() === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-bs-theme', next);
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      /* navigation privée */
    }
    setTheme(next);
  }, []);

  return { theme, isDark: theme === 'dark', toggleTheme };
}
