import { Navigate } from 'react-router-dom';
import type { ReactNode } from 'react';
import { useAuth } from '../context/AuthContext';
import type { UserRole } from '../types/auth';

interface ProtectedRouteProps {
  allowedRole: UserRole;
  children: ReactNode;
}

export function ProtectedRoute({ allowedRole, children }: ProtectedRouteProps) {
  const { isAuthenticated, role } = useAuth();

  if (!isAuthenticated || !role) {
    return <Navigate to="/login" replace />;
  }

  if (role !== allowedRole) {
    const fallbackPath =
      role === 'industry' ? '/industry/dashboard' : '/customer/dashboard';
    return <Navigate to={fallbackPath} replace />;
  }

  return <>{children}</>;
}
