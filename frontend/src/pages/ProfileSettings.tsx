import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { API_BASE_URL } from '../services/api';

export function ProfileSettings() {
  const { user, role, tokens, logout } = useAuth();
  const navigate = useNavigate();
  const [confirmLogoutOpen, setConfirmLogoutOpen] = useState(false);

  const handleConfirmLogout = () => {
    logout();
    navigate('/login', { replace: true });
  };

  return (
    <div className="page-stack">
      <div className="two-col-layout equal">
        <section className="panel-card" aria-label="Account profile">
          <div className="panel-card-header">
            <div>
              <h2 className="panel-card-title">Account Information</h2>
              <p className="panel-card-subtitle">
                Authenticated user details from your active JWT session.
              </p>
            </div>
            <StatusBadge label="CUSTOMER" tone="info" />
          </div>

          <div className="profile-fields">
            <div className="meta-box">
              <div className="meta-label">User ID</div>
              <div className="meta-value">{user?.id ?? '—'}</div>
            </div>
            <div className="meta-box">
              <div className="meta-label">Account Role</div>
              <div className="meta-value">
                {role ? role.charAt(0).toUpperCase() + role.slice(1) : '—'}
              </div>
            </div>
            <div className="meta-box">
              <div className="meta-label">Full Name</div>
              <div className="meta-value">{user?.name || '—'}</div>
            </div>
            <div className="meta-box">
              <div className="meta-label">Email Address</div>
              <div className="meta-value">{user?.email || '—'}</div>
            </div>
          </div>
        </section>

        <section className="panel-card" aria-label="Session and API settings">
          <div className="panel-card-header">
            <div>
              <h2 className="panel-card-title">Session &amp; Security</h2>
              <p className="panel-card-subtitle">
                JWT authentication status and backend connection details.
              </p>
            </div>
            <StatusBadge
              label={tokens?.access ? 'AUTHENTICATED' : 'INACTIVE'}
              tone={tokens?.access ? 'success' : 'danger'}
            />
          </div>

          <div className="profile-fields">
            <div className="meta-box">
              <div className="meta-label">Access Token</div>
              <div className="meta-value">
                {tokens?.access ? 'Active in sessionStorage' : 'Not present'}
              </div>
            </div>
            <div className="meta-box">
              <div className="meta-label">Refresh Token</div>
              <div className="meta-value">
                {tokens?.refresh ? 'Present (auto-refresh enabled)' : 'Not present'}
              </div>
            </div>
            <div className="meta-box full-span">
              <div className="meta-label">Configured API Base URL</div>
              <div className="meta-value cell-mono">{API_BASE_URL}</div>
            </div>
          </div>

          <div className="dashboard-notice" style={{ marginTop: 18 }}>
            Profile updates and password changes are not editable here yet
            because <code>/api/accounts/profile/</code> and{' '}
            <code>/api/accounts/change-password/</code> endpoints are not
            implemented in the Django backend.
          </div>

          <div style={{ marginTop: 18 }}>
            <button
              type="button"
              className="btn btn-danger-outline"
              onClick={() => setConfirmLogoutOpen(true)}
            >
              Sign Out of Session
            </button>
          </div>
        </section>
      </div>

      <ConfirmDialog
        open={confirmLogoutOpen}
        title="Sign Out"
        message="Sign out of your IEMS Consumer session? This clears your active JWT tokens from this browser tab."
        confirmLabel="Sign Out"
        variant="danger"
        onConfirm={handleConfirmLogout}
        onCancel={() => setConfirmLogoutOpen(false)}
      />
    </div>
  );
}
