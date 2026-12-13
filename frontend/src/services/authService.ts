import api, { AUTH_STORAGE_KEY } from './api';
import type {
  LoginPayload,
  LoginResponse,
  RegisterPayload,
  RegisterResponse,
  StoredAuthSession,
  UserRole,
} from '../types/auth';

const REGISTER_ENDPOINT = '/api/accounts/register/';
const LOGIN_ENDPOINT = '/api/accounts/login/';

function isValidRole(role: unknown): role is UserRole {
  return role === 'customer' || role === 'industry';
}

export async function registerUser(
  payload: RegisterPayload
): Promise<RegisterResponse> {
  const response = await api.post<RegisterResponse>(REGISTER_ENDPOINT, payload);
  return response.data;
}

export async function loginUser(payload: LoginPayload): Promise<LoginResponse> {
  const response = await api.post<LoginResponse>(LOGIN_ENDPOINT, payload);
  const data = response.data;

  if (!isValidRole(data.role)) {
    throw new Error('Account role is unrecognized. Please contact support.');
  }

  if (!data.tokens?.access || !data.tokens?.refresh) {
    throw new Error('Authentication tokens were not returned by the server.');
  }

  return data;
}

export function saveAuthSession(session: StoredAuthSession): void {
  sessionStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(session));
}

export function getStoredAuthSession(): StoredAuthSession | null {
  try {
    const raw = sessionStorage.getItem(AUTH_STORAGE_KEY);
    if (!raw) {
      return null;
    }

    const parsed = JSON.parse(raw) as Partial<StoredAuthSession>;
    if (
      !parsed ||
      !isValidRole(parsed.role) ||
      !parsed.user?.email ||
      !parsed.tokens?.access ||
      !parsed.tokens?.refresh
    ) {
      clearAuthSession();
      return null;
    }

    return parsed as StoredAuthSession;
  } catch {
    clearAuthSession();
    return null;
  }
}

export function clearAuthSession(): void {
  sessionStorage.removeItem(AUTH_STORAGE_KEY);
}
