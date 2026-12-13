export type UserRole = 'customer' | 'industry';

export interface CustomerRegisterPayload {
  name: string;
  email: string;
  password: string;
  role: 'customer';
  age: number;
}

export interface IndustryRegisterPayload {
  name: string;
  email: string;
  password: string;
  role: 'industry';
  industry_id: string;
}

export type RegisterPayload = CustomerRegisterPayload | IndustryRegisterPayload;

export interface RegisterResponse {
  message: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface AuthUser {
  id: number;
  name: string;
  email: string;
}

export interface AuthTokens {
  access: string;
  refresh: string;
}

export interface LoginResponse {
  message: string;
  role: UserRole;
  user: AuthUser;
  tokens: AuthTokens;
}

export interface StoredAuthSession {
  role: UserRole;
  user: AuthUser;
  tokens: AuthTokens;
}

export interface ApiErrorPayload {
  error?: string | string[];
  detail?: string;
  message?: string;
}
