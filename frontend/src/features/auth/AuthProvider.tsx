import { useQueryClient } from '@tanstack/react-query';
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

import { api, unwrap, type Schemas } from '@/shared/api/client';
import { onSessionExpired, refreshSession, setAccessToken } from '@/shared/api/session';

export type User = Schemas['UserRead'];
export type RegisterData = Schemas['RegisterRequest'];

type AuthState =
  | { status: 'loading'; user: null }
  | { status: 'anonymous'; user: null }
  | { status: 'authenticated'; user: User };

type AuthContextValue = AuthState & {
  login: (email: string, password: string) => Promise<void>;
  register: (data: RegisterData) => Promise<void>;
  logout: () => Promise<void>;
  /** Remplace l'utilisateur affiché après une modification de son compte. */
  updateUser: (user: User) => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

const fetchMe = () => unwrap(api.GET('/api/v1/users/me'));

// Une seule restauration de session par chargement de page (StrictMode monte deux fois).
let restoring: Promise<User | null> | null = null;
const restoreSession = () =>
  (restoring ??= (async () => ((await refreshSession()) ? fetchMe().catch(() => null) : null))());

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [state, setState] = useState<AuthState>({ status: 'loading', user: null });

  const signedOut = useCallback(() => {
    setAccessToken(null);
    queryClient.clear();
    setState({ status: 'anonymous', user: null });
  }, [queryClient]);

  useEffect(() => {
    let active = true;
    restoreSession().then((user) => {
      if (active) setState(user ? { status: 'authenticated', user } : { status: 'anonymous', user: null });
    });
    const unsubscribe = onSessionExpired(signedOut);
    return () => {
      active = false;
      unsubscribe();
    };
  }, [signedOut]);

  const login = useCallback(async (email: string, password: string) => {
    const tokens = await unwrap(api.POST('/api/v1/auth/login', { body: { email, password } }));
    setAccessToken(tokens.access_token);
    restoring = null;
    setState({ status: 'authenticated', user: await fetchMe() });
  }, []);

  const register = useCallback(
    async (data: RegisterData) => {
      await unwrap(api.POST('/api/v1/auth/register', { body: data }));
      await login(data.email, data.password);
    },
    [login],
  );

  const logout = useCallback(async () => {
    try {
      await api.POST('/api/v1/auth/logout');
    } finally {
      restoring = null;
      signedOut();
    }
  }, [signedOut]);

  const updateUser = useCallback((user: User) => setState({ status: 'authenticated', user }), []);

  const value = useMemo(
    () => ({ ...state, login, register, logout, updateUser }),
    [state, login, register, logout, updateUser],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth doit être utilisé sous <AuthProvider>');
  return context;
}

/** Utilisateur connecté (à n'utiliser que sous une route protégée). */
export function useCurrentUser(): User {
  const auth = useAuth();
  if (auth.status !== 'authenticated') throw new Error('Aucun utilisateur connecté');
  return auth.user;
}
