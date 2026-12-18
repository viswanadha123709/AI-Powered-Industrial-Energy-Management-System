import axios from 'axios';
import type { AxiosError, InternalAxiosRequestConfig } from 'axios';
import type { ApiErrorPayload, StoredAuthSession } from '../types/auth';

const rawBaseUrl = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';
export const API_BASE_URL = rawBaseUrl.replace(/\/+$/, '');

export const AUTH_STORAGE_KEY = 'iems_auth_session';
export const AUTH_EXPIRED_EVENT = 'iems:auth-expired';
const REFRESH_ENDPOINT = '/api/accounts/token/refresh/';

interface RetryableRequestConfig extends InternalAxiosRequestConfig {
  _retry?: boolean;
}

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 15000,
});

function readStoredSession(): StoredAuthSession | null {
  try {
    const rawSession = sessionStorage.getItem(AUTH_STORAGE_KEY);
    if (!rawSession) {
      return null;
    }
    return JSON.parse(rawSession) as StoredAuthSession;
  } catch {
    return null;
  }
}

function clearAndNotifyExpired(): void {
  sessionStorage.removeItem(AUTH_STORAGE_KEY);
  window.dispatchEvent(new CustomEvent(AUTH_EXPIRED_EVENT));
}

api.interceptors.request.use((config) => {
  const session = readStoredSession();
  const accessToken = session?.tokens?.access;
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`;
  }
  return config;
});

let refreshPromise: Promise<string | null> | null = null;

async function attemptTokenRefresh(): Promise<string | null> {
  const session = readStoredSession();
  const refreshToken = session?.tokens?.refresh;
  if (!refreshToken) {
    return null;
  }

  try {
    const response = await axios.post<{ access?: string; refresh?: string }>(
      `${API_BASE_URL}${REFRESH_ENDPOINT}`,
      { refresh: refreshToken },
      { headers: { 'Content-Type': 'application/json' }, timeout: 10000 }
    );

    const newAccess = response.data?.access;
    if (!newAccess) {
      return null;
    }

    const updatedSession: StoredAuthSession = {
      ...session,
      tokens: {
        access: newAccess,
        refresh: response.data?.refresh || refreshToken,
      },
    };
    sessionStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(updatedSession));
    return newAccess;
  } catch {
    return null;
  }
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as RetryableRequestConfig | undefined;
    const status = error.response?.status;
    const url = originalRequest?.url || '';

    const isAuthEndpoint =
      url.includes('/api/accounts/login/') ||
      url.includes('/api/accounts/register/') ||
      url.includes(REFRESH_ENDPOINT);

    if (
      status === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      !isAuthEndpoint
    ) {
      originalRequest._retry = true;

      if (!refreshPromise) {
        refreshPromise = attemptTokenRefresh().finally(() => {
          refreshPromise = null;
        });
      }

      const freshAccess = await refreshPromise;
      if (freshAccess) {
        originalRequest.headers.Authorization = `Bearer ${freshAccess}`;
        return api(originalRequest);
      }

      clearAndNotifyExpired();
    }

    return Promise.reject(error);
  }
);

/**
 * Extracts readable error messages from Axios / Django REST Framework responses,
 * including status-specific fallbacks for 401, 403, 404, and 5xx errors.
 */
export function extractApiErrors(error: unknown): string[] {
  if (axios.isAxiosError<ApiErrorPayload | Record<string, unknown> | string[]>(error)) {
    if (!error.response) {
      return [
        'Unable to connect to the IEMS server. Please verify the backend is running and CORS is configured.',
      ];
    }

    const status = error.response.status;
    const data = error.response.data;

    if (Array.isArray(data) && data.length > 0) {
      return data.map((item) => String(item));
    }

    if (data && typeof data === 'object') {
      const payload = data as ApiErrorPayload & Record<string, unknown>;
      if (Array.isArray(payload.error) && payload.error.length > 0) {
        return payload.error.map((msg) => String(msg));
      }
      if (typeof payload.error === 'string' && payload.error.trim()) {
        return [payload.error];
      }
      if (typeof payload.detail === 'string' && payload.detail.trim()) {
        if (status === 404) {
          return [`Endpoint or record not found (404): ${payload.detail}`];
        }
        return [payload.detail];
      }
      if (typeof payload.message === 'string' && payload.message.trim()) {
        return [payload.message];
      }

      // Parse DRF field-level validation dictionaries, e.g. { device_id: ["Already exists"] }
      const fieldMessages: string[] = [];
      for (const [key, value] of Object.entries(payload)) {
        if (Array.isArray(value)) {
          value.forEach((msg) => {
            fieldMessages.push(
              key === 'non_field_errors' ? String(msg) : `${key}: ${String(msg)}`
            );
          });
        } else if (typeof value === 'string' && value.trim()) {
          fieldMessages.push(`${key}: ${value}`);
        }
      }
      if (fieldMessages.length > 0) {
        return fieldMessages;
      }
    }

    if (status === 401) {
      return ['Authentication failed or session expired (401). Please log in again.'];
    }
    if (status === 403) {
      return ['You do not have permission to perform this action (403).'];
    }
    if (status === 404) {
      return ['Requested API endpoint or resource was not found (404).'];
    }
    if (status >= 500) {
      return [`Server error (${status}). Please check the Django backend logs.`];
    }

    return [`Request failed with status ${status}.`];
  }

  if (error instanceof Error && error.message.trim()) {
    return [error.message];
  }

  return ['An unexpected error occurred. Please try again.'];
}

export function isNotFoundOrUnwiredError(error: unknown): boolean {
  return axios.isAxiosError(error) && error.response?.status === 404;
}

export default api;
