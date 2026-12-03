/**
 * Session côté navigateur.
 *
 * - Le jeton d'accès (15 min) reste en mémoire : jamais dans localStorage (vol par XSS).
 * - Le jeton de rafraîchissement est un cookie httpOnly envoyé seulement à /api/v1/auth.
 * - Le serveur fait tourner le jeton à chaque rafraîchissement et révoque toutes les
 *   sessions s'il voit un ancien jeton réutilisé : deux rafraîchissements simultanés
 *   (onglets, StrictMode, requêtes parallèles) seraient pris pour un vol. D'où une seule
 *   promesse de rafraîchissement partagée.
 */

const REFRESH_URL = '/api/v1/auth/refresh';

let accessToken: string | null = null;
let refreshing: Promise<boolean> | null = null;
const expiredListeners = new Set<() => void>();

export const getAccessToken = (): string | null => accessToken;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

/** Prévenu quand la session ne peut plus être prolongée (déconnexion forcée). */
export function onSessionExpired(listener: () => void): () => void {
  expiredListeners.add(listener);
  return () => expiredListeners.delete(listener);
}

export function refreshSession(): Promise<boolean> {
  refreshing ??= (async () => {
    try {
      const response = await fetch(REFRESH_URL, { method: 'POST', credentials: 'same-origin' });
      if (!response.ok) {
        setAccessToken(null);
        return false;
      }
      const body = (await response.json()) as { access_token: string };
      setAccessToken(body.access_token);
      return true;
    } catch {
      return false; // réseau coupé : on garde l'état, la prochaine requête réessaiera
    } finally {
      refreshing = null;
    }
  })();
  return refreshing;
}

const isAuthEndpoint = (url: string) => new URL(url, window.location.origin).pathname.startsWith('/api/v1/auth/');

/**
 * fetch authentifié : ajoute le jeton, et sur un 401 tente un rafraîchissement puis
 * rejoue la requête une seule fois.
 */
export async function authFetch(request: Request): Promise<Response> {
  const retry = request.clone();
  const response = await fetch(withToken(request));
  if (response.status !== 401 || isAuthEndpoint(request.url)) return response;

  if (await refreshSession()) return fetch(withToken(retry));
  setAccessToken(null);
  expiredListeners.forEach((listener) => listener());
  return response;
}

function withToken(request: Request): Request {
  if (!accessToken) return request;
  const headers = new Headers(request.headers);
  headers.set('Authorization', `Bearer ${accessToken}`);
  return new Request(request, { headers });
}
