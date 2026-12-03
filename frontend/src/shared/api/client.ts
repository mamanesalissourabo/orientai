import createClient from 'openapi-fetch';

import type { components, paths } from './schema';
import { authFetch } from './session';

/** Client typé, généré depuis l'OpenAPI de FastAPI (npm run api-types). */
export const api = createClient<paths>({
  baseUrl: window.location.origin,
  credentials: 'same-origin',
  fetch: authFetch,
});

export type Schemas = components['schemas'];

/** Erreur d'API normalisée : { error: { code, message } } ou validation FastAPI (422). */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

type ErrorBody = {
  error?: { code?: string; message?: string };
  detail?: string | { msg?: string; loc?: (string | number)[] }[];
};

export function toApiError(status: number, body: unknown): ApiError {
  const data = (body ?? {}) as ErrorBody;
  if (data.error?.message) return new ApiError(status, data.error.code ?? 'error', data.error.message);
  if (Array.isArray(data.detail)) {
    const first = data.detail[0];
    const field = first?.loc?.slice(1).join('.');
    return new ApiError(status, 'validation', field ? `${field} : ${first?.msg}` : (first?.msg ?? 'Données invalides'));
  }
  if (typeof data.detail === 'string') return new ApiError(status, 'error', data.detail);
  return new ApiError(status, 'error', status >= 500 ? 'Le serveur est momentanément indisponible.' : 'La requête a échoué.');
}

/** Déballe une réponse openapi-fetch : renvoie les données ou lève une ApiError. */
export async function unwrap<T>(call: Promise<{ data?: T; error?: unknown; response: Response }>): Promise<T> {
  const { data, error, response } = await call;
  if (error !== undefined || !response.ok) throw toApiError(response.status, error);
  return data as T;
}
