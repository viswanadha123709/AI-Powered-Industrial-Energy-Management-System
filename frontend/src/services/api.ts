import axios from 'axios';
import type { ApiErrorPayload } from '../types/auth';

const rawBaseUrl = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000';
export const API_BASE_URL = rawBaseUrl.replace(/\/+$/, '');

export const AUTH_STORAGE_KEY = 'iems_auth_session';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 15000,
});

api.interceptors.request.use((config) => {
  try {
    const rawSession = sessionStorage.getItem(AUTH_STORAGE_KEY);
    if (rawSession) {
      const parsed = JSON.parse(rawSession) as { tokens?: { access?: string } };
      const accessToken = parsed?.tokens?.access;
      if (accessToken) {
        config.headers.Authorization = `Bearer ${accessToken}`;
      }
    }
  } catch {
    // Ignore malformed storage data; auth state handles cleanup.
  }
  return config;
});

/**
 * Extracts readable error messages from Axios / Django REST Framework responses.
 */
export function extractApiErrors(error: unknown): string[] {
  if (axios.isAxiosError<ApiErrorPayload>(error)) {
    if (!error.response) {
      return [
        'Unable to connect to the IEMS server. Please ensure the backend is running and CORS is configured.',
      ];
    }

    const data = error.response.data;
    if (data) {
      if (Array.isArray(data.error) && data.error.length > 0) {
        return data.error.map((msg) => String(msg));
      }
      if (typeof data.error === 'string' && data.error.trim()) {
        return [data.error];
      }
      if (typeof data.detail === 'string' && data.detail.trim()) {
        return [data.detail];
      }
      if (typeof data.message === 'string' && data.message.trim()) {
        return [data.message];
      }
    }

    return [`Request failed with status ${error.response.status}.`];
  }

  if (error instanceof Error && error.message.trim()) {
    return [error.message];
  }

  return ['An unexpected error occurred. Please try again.'];
}

export default api;
