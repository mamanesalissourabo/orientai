import { authFetch, getAccessToken, onSessionExpired, refreshSession, setAccessToken } from './session';

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

describe('session', () => {
  const fetchMock = vi.fn<typeof fetch>();

  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal('fetch', fetchMock);
    setAccessToken(null);
  });

  afterEach(() => vi.unstubAllGlobals());

  it('ne lance qu’un seul rafraîchissement pour des appels simultanés (rotation du jeton)', async () => {
    fetchMock.mockResolvedValue(json(200, { access_token: 'nouveau' }));
    const results = await Promise.all([refreshSession(), refreshSession(), refreshSession()]);
    expect(results).toEqual([true, true, true]);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(getAccessToken()).toBe('nouveau');
  });

  it('ajoute le jeton, rafraîchit sur 401 puis rejoue la requête une fois', async () => {
    setAccessToken('expiré');
    fetchMock
      .mockResolvedValueOnce(json(401, {}))
      .mockResolvedValueOnce(json(200, { access_token: 'frais' }))
      .mockResolvedValueOnce(json(200, { ok: true }));

    const response = await authFetch(new Request('http://localhost/api/v1/users/me'));

    expect(response.status).toBe(200);
    const [first, , replay] = fetchMock.mock.calls.map(([input]) => input as Request);
    expect(first?.headers.get('Authorization')).toBe('Bearer expiré');
    expect(replay?.headers.get('Authorization')).toBe('Bearer frais');
  });

  it('prévient la déconnexion quand le rafraîchissement échoue', async () => {
    setAccessToken('expiré');
    const expired = vi.fn();
    const unsubscribe = onSessionExpired(expired);
    fetchMock.mockResolvedValueOnce(json(401, {})).mockResolvedValueOnce(json(401, {}));

    const response = await authFetch(new Request('http://localhost/api/v1/users/me'));

    expect(response.status).toBe(401);
    expect(expired).toHaveBeenCalledOnce();
    expect(getAccessToken()).toBeNull();
    unsubscribe();
  });

  it('ne tente pas de rafraîchir sur les routes d’authentification', async () => {
    fetchMock.mockResolvedValueOnce(json(401, { error: { code: 'unauthenticated', message: 'Identifiants invalides' } }));
    const response = await authFetch(new Request('http://localhost/api/v1/auth/login', { method: 'POST' }));
    expect(response.status).toBe(401);
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
