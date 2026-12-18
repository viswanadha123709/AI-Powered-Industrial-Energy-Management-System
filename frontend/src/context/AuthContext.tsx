import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';
import type { ReactNode } from 'react';
import { AUTH_EXPIRED_EVENT } from '../services/api';
import {
  clearAuthSession,
  getStoredAuthSession,
  loginUser,
  saveAuthSession,
} from '../services/authService';
import type {
  AuthTokens,
  AuthUser,
  LoginPayload,
  LoginResponse,
  UserRole,
} from '../types/auth';

interface AuthContextValue {
  user: AuthUser | null;
  role: UserRole | null;
  tokens: AuthTokens | null;
  isAuthenticated: boolean;
  login: (payload: LoginPayload) => Promise<LoginResponse>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

interface AuthProviderProps {
  children: ReactNode;
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [session, setSession] = useState(() => getStoredAuthSession());

  const login = useCallback(async (payload: LoginPayload): Promise<LoginResponse> => {
    const response = await loginUser(payload);
    const nextSession = {
      role: response.role,
      user: response.user,
      tokens: response.tokens,
    };

    saveAuthSession(nextSession);
    setSession(nextSession);
    return response;
  }, []);

  const logout = useCallback(() => {
    clearAuthSession();
    setSession(null);
  }, []);

  useEffect(() => {
    const handleExpired = () => {
      clearAuthSession();
      setSession(null);
    };

    window.addEventListener(AUTH_EXPIRED_EVENT, handleExpired);
    return () => {
      window.removeEventListener(AUTH_EXPIRED_EVENT, handleExpired);
    };
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user: session?.user ?? null,
      role: session?.role ?? null,
      tokens: session?.tokens ?? null,
      isAuthenticated: Boolean(session?.tokens?.access && session?.role),
      login,
      logout,
    }),
    [session, login, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider.');
  }
  return context;
}
