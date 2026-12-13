import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

interface DashboardPlaceholderProps {
  accountTypeLabel: 'Customer' | 'Industry';
  fallbackName: string;
  portalDescription: string;
  stageNotice: string;
}

export function DashboardPlaceholder({
  accountTypeLabel,
  fallbackName,
  portalDescription,
  stageNotice,
}: DashboardPlaceholderProps) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login', { replace: true });
  };

  return (
    <section className="dashboard-page">
      <div className="dashboard-card">
        <div className="dashboard-top">
          <div>
            <span className="account-badge">
              Account Type: {accountTypeLabel}
            </span>
            <h1 className="dashboard-title">
              Welcome, {user?.name || fallbackName}
            </h1>
            <p className="dashboard-subtitle">{portalDescription}</p>
          </div>

          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleLogout}
          >
            Logout
          </button>
        </div>

        <div className="dashboard-meta">
          <div className="meta-box">
            <div className="meta-label">Account Type</div>
            <div className="meta-value">{accountTypeLabel}</div>
          </div>
          <div className="meta-box">
            <div className="meta-label">Registered Email</div>
            <div className="meta-value">{user?.email || '—'}</div>
          </div>
        </div>

        <div className="dashboard-notice">{stageNotice}</div>
      </div>
    </section>
  );
}
