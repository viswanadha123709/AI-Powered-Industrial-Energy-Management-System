import { useState } from 'react';
import type { ChangeEvent, FormEvent } from 'react';
import { Link, Navigate } from 'react-router-dom';
import { FormInput } from '../components/FormInput';
import { useAuth } from '../context/AuthContext';
import { extractApiErrors } from '../services/api';
import { registerUser } from '../services/authService';
import type { RegisterPayload, UserRole } from '../types/auth';

interface RegisterFormState {
  name: string;
  email: string;
  password: string;
  confirmPassword: string;
  role: UserRole;
  age: string;
  industryId: string;
}

type FieldErrors = Partial<Record<keyof RegisterFormState, string>>;

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const INITIAL_FORM: RegisterFormState = {
  name: '',
  email: '',
  password: '',
  confirmPassword: '',
  role: 'customer',
  age: '',
  industryId: '',
};

export function Register() {
  const { isAuthenticated, role: activeRole } = useAuth();
  const [form, setForm] = useState<RegisterFormState>(INITIAL_FORM);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [apiErrors, setApiErrors] = useState<string[]>([]);
  const [successMessage, setSuccessMessage] = useState<string>('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  if (isAuthenticated && activeRole) {
    const target =
      activeRole === 'industry' ? '/industry/dashboard' : '/customer/dashboard';
    return <Navigate to={target} replace />;
  }

  const handleInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    const { name, value } = event.target;
    const key = name as keyof RegisterFormState;

    setForm((prev) => ({ ...prev, [key]: value }));
    setFieldErrors((prev) => ({ ...prev, [key]: undefined }));
    setApiErrors([]);
  };

  const handleRoleChange = (nextRole: UserRole) => {
    setForm((prev) => ({
      ...prev,
      role: nextRole,
    }));
    setFieldErrors((prev) => ({
      ...prev,
      age: undefined,
      industryId: undefined,
    }));
    setApiErrors([]);
  };

  const validateForm = (): FieldErrors => {
    const errors: FieldErrors = {};

    if (!form.name.trim()) {
      errors.name = 'Full name is required.';
    }

    const trimmedEmail = form.email.trim();
    if (!trimmedEmail) {
      errors.email = 'Email address is required.';
    } else if (!EMAIL_REGEX.test(trimmedEmail)) {
      errors.email = 'Please enter a valid email address.';
    }

    if (!form.password) {
      errors.password = 'Password is required.';
    } else if (form.password.length < 8) {
      errors.password = 'Password must be at least 8 characters long.';
    }

    if (!form.confirmPassword) {
      errors.confirmPassword = 'Please confirm your password.';
    } else if (form.password !== form.confirmPassword) {
      errors.confirmPassword = 'Passwords do not match.';
    }

    if (form.role === 'customer') {
      if (!form.age.trim()) {
        errors.age = 'Age is required for customer accounts.';
      } else {
        const numericAge = Number(form.age);
        if (!Number.isInteger(numericAge) || numericAge < 1 || numericAge > 120) {
          errors.age = 'Please enter a valid whole number age between 1 and 120.';
        }
      }
    } else if (!form.industryId.trim()) {
      errors.industryId = 'Industry ID is required for industry accounts.';
    }

    return errors;
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setApiErrors([]);
    setSuccessMessage('');

    const errors = validateForm();
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      return;
    }

    const payload: RegisterPayload =
      form.role === 'customer'
        ? {
            name: form.name.trim(),
            email: form.email.trim(),
            password: form.password,
            role: 'customer',
            age: Number(form.age),
          }
        : {
            name: form.name.trim(),
            email: form.email.trim(),
            password: form.password,
            role: 'industry',
            industry_id: form.industryId.trim(),
          };

    setIsSubmitting(true);
    try {
      const response = await registerUser(payload);
      setSuccessMessage(
        response.message || 'Registration successful. You can now log in.'
      );
      setForm({ ...INITIAL_FORM, role: form.role });
      setFieldErrors({});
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
          <p className="auth-eyebrow">Create Account</p>
          <h1 className="auth-title">Register for IEMS</h1>
          <p className="auth-subtitle">
            Choose your account type and complete your registration details.
          </p>
        </div>

        <form className="auth-form" onSubmit={handleSubmit} noValidate>
          {successMessage && (
            <div className="alert alert-success" role="status">
              <strong>{successMessage}</strong>{' '}
              <Link to="/login" className="text-link">
                Proceed to Login
              </Link>
            </div>
          )}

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

          <div className="form-field">
            <span className="form-label">
              Account Type
              <span className="required-mark" aria-hidden="true">
                *
              </span>
            </span>
            <div className="role-selector" role="radiogroup" aria-label="Account Type">
              <button
                type="button"
                role="radio"
                aria-checked={form.role === 'customer'}
                className={`role-option ${form.role === 'customer' ? 'selected' : ''}`}
                onClick={() => handleRoleChange('customer')}
                disabled={isSubmitting}
              >
                <span className="role-option-title">Customer</span>
                <span className="role-option-sub">Usage &amp; bill tracking</span>
              </button>

              <button
                type="button"
                role="radio"
                aria-checked={form.role === 'industry'}
                className={`role-option ${form.role === 'industry' ? 'selected' : ''}`}
                onClick={() => handleRoleChange('industry')}
                disabled={isSubmitting}
              >
                <span className="role-option-title">Industry</span>
                <span className="role-option-sub">Production &amp; grid</span>
              </button>
            </div>
          </div>

          <FormInput
            id="register-name"
            name="name"
            label={form.role === 'industry' ? 'Full Name / Organization' : 'Full Name'}
            type="text"
            value={form.name}
            onChange={handleInputChange}
            placeholder={form.role === 'industry' ? 'ABC Industries' : 'Ravi'}
            required
            disabled={isSubmitting}
            error={fieldErrors.name}
            autoComplete="name"
          />

          <FormInput
            id="register-email"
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

          {form.role === 'customer' ? (
            <FormInput
              id="register-age"
              name="age"
              label="Age"
              type="number"
              value={form.age}
              onChange={handleInputChange}
              placeholder="25"
              required
              min={1}
              max={120}
              step={1}
              disabled={isSubmitting}
              error={fieldErrors.age}
            />
          ) : (
            <FormInput
              id="register-industry-id"
              name="industryId"
              label="Industry ID"
              type="text"
              value={form.industryId}
              onChange={handleInputChange}
              placeholder="IND001"
              required
              maxLength={150}
              disabled={isSubmitting}
              error={fieldErrors.industryId}
              hint="Unique identifier assigned to your industrial facility."
            />
          )}

          <FormInput
            id="register-password"
            name="password"
            label="Password"
            type="password"
            value={form.password}
            onChange={handleInputChange}
            placeholder="Minimum 8 characters"
            required
            disabled={isSubmitting}
            error={fieldErrors.password}
            autoComplete="new-password"
          />

          <FormInput
            id="register-confirm-password"
            name="confirmPassword"
            label="Confirm Password"
            type="password"
            value={form.confirmPassword}
            onChange={handleInputChange}
            placeholder="Re-enter your password"
            required
            disabled={isSubmitting}
            error={fieldErrors.confirmPassword}
            autoComplete="new-password"
          />

          <button
            type="submit"
            className="btn btn-primary btn-lg btn-full"
            disabled={isSubmitting}
          >
            {isSubmitting ? (
              <>
                <span className="spinner" aria-hidden="true" />
                Creating Account...
              </>
            ) : (
              'Create Account'
            )}
          </button>
        </form>

        <p className="auth-footer-note">
          Already have an account?{' '}
          <Link to="/login" className="text-link">
            Login here
          </Link>
        </p>
      </div>
    </section>
  );
}
