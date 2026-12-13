import { useState } from 'react';
import type { ChangeEvent, FormEvent } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import { FormInput } from '../components/FormInput';
import { useAuth } from '../context/AuthContext';
import { extractApiErrors } from '../services/api';

interface LoginFormState {
  email: string;
  password: string;
}

type FieldErrors = Partial<Record<keyof LoginFormState, string>>;

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function Login() {
  const { isAuthenticated, role, login } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState<LoginFormState>({
    email: '',
    password: '',
  });
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [apiErrors, setApiErrors] = useState<string[]>([]);
  const [isSubmitting, setIsSubmitting] = useState(false);

  if (isAuthenticated && role) {
    const target =
      role === 'industry' ? '/industry/dashboard' : '/customer/dashboard';
    return <Navigate to={target} replace />;
  }

  const handleInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    const { name, value } = event.target;
    const key = name as keyof LoginFormState;

    setForm((prev) => ({ ...prev, [key]: value }));
    setFieldErrors((prev) => ({ ...prev, [key]: undefined }));
    setApiErrors([]);
  };

  const validateForm = (): FieldErrors => {
    const errors: FieldErrors = {};

    const trimmedEmail = form.email.trim();
    if (!trimmedEmail) {
      errors.email = 'Email address is required.';
    } else if (!EMAIL_REGEX.test(trimmedEmail)) {
      errors.email = 'Please enter a valid email address.';
    }

    if (!form.password) {
      errors.password = 'Password is required.';
    }

    return errors;
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setApiErrors([]);

    const errors = validateForm();
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    setIsSubmitting(true);
    try {
      const response = await login({
        email: form.email.trim(),
        password: form.password,
      });

      const destination =
        response.role === 'industry'
          ? '/industry/dashboard'
          : '/customer/dashboard';
      navigate(destination, { replace: true });
    } catch (error) {
      setApiErrors(extractApiErrors(error));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <section className="auth-page">
      <div className="auth-card">
        <div className="auth-header">
          <p className="auth-eyebrow">Secure Sign In</p>
          <h1 className="auth-title">Login to IEMS</h1>
          <p className="auth-subtitle">
            Enter your registered email and password to access your account.
          </p>
        </div>

        <form className="auth-form" onSubmit={handleSubmit} noValidate>
          {apiErrors.length > 0 && (
            <div className="alert alert-error" role="alert">
              {apiErrors.length === 1 ? (
                apiErrors[0]
              ) : (
                <ul className="alert-list">
                  {apiErrors.map((err, idx) => (
                    <li key={idx}>{err}</li>
                  ))}
                </ul>
              )}
            </div>
          )}

          <FormInput
            id="login-email"
            name="email"
            label="Email Address"
            type="email"
            value={form.email}
            onChange={handleInputChange}
            placeholder="name@example.com"
            required
            disabled={isSubmitting}
            error={fieldErrors.email}
            autoComplete="email"
          />

          <FormInput
            id="login-password"
            name="password"
            label="Password"
            type="password"
            value={form.password}
            onChange={handleInputChange}
            placeholder="Enter your password"
            required
            disabled={isSubmitting}
            error={fieldErrors.password}
            autoComplete="current-password"
          />

          <button
            type="submit"
            className="btn btn-primary btn-lg btn-full"
            disabled={isSubmitting}
          >
            {isSubmitting ? (
              <>
                <span className="spinner" aria-hidden="true" />
                Signing In...
              </>
            ) : (
              'Sign In'
            )}
          </button>
        </form>

        <p className="auth-footer-note">
          Don&apos;t have an account?{' '}
          <Link to="/register" className="text-link">
            Register now
          </Link>
        </p>
      </div>
    </section>
  );
}
