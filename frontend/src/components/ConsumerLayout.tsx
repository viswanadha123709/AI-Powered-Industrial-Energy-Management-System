import { useCallback, useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { fetchAlerts } from '../services/consumerService';

interface NavItem {
  to: string;
  label: string;
  badgeCount?: number;
  icon: ReactNode;
}

const ROUTE_TITLES: Record<string, string> = {
  '/customer/dashboard': 'Consumer Overview',
  '/customer/live': 'Live Monitoring',
  '/customer/devices': 'Device Management',
  '/customer/channels': 'Channel Management',
  '/customer/appliances': 'Appliance Management',
  '/customer/analytics': 'Energy Analytics',
  '/customer/alerts': 'Alerts & Faults',
  '/customer/assistant': 'Consumer AI Assistant',
  '/customer/profile': 'Profile & Settings',
};

export function ConsumerLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [unreadAlerts, setUnreadAlerts] = useState<number>(0);

  const loadUnreadCount = useCallback(async () => {
    try {
      const alerts = await fetchAlerts();
      setUnreadAlerts(alerts.filter((item) => !item.is_read).length);
    } catch {
      // Keep badge silent if alerts endpoint is unavailable or still loading.
    }
  }, []);

  useEffect(() => {
    void loadUnreadCount();
  }, [loadUnreadCount, location.pathname]);

  const handleLogout = () => {
    logout();
    navigate('/login', { replace: true });
  };

  const navItems: NavItem[] = [
    {
      to: '/customer/dashboard',
      label: 'Dashboard',
      icon: (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <rect x="3" y="3" width="7" height="9" rx="1" />
          <rect x="14" y="3" width="7" height="5" rx="1" />
          <rect x="14" y="12" width="7" height="9" rx="1" />
          <rect x="3" y="16" width="7" height="5" rx="1" />
        </svg>
      ),
    },
    {
      to: '/customer/live',
      label: 'Live Monitoring',
      icon: (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
        </svg>
      ),
    },
    {
      to: '/customer/devices',
      label: 'Devices',
      icon: (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <rect x="4" y="4" width="16" height="16" rx="2" />
          <rect x="9" y="9" width="6" height="6" />
          <line x1="9" y1="1" x2="9" y2="4" />
          <line x1="15" y1="1" x2="15" y2="4" />
          <line x1="9" y1="20" x2="9" y2="23" />
          <line x1="15" y1="20" x2="15" y2="23" />
        </svg>
      ),
    },
    {
      to: '/customer/channels',
      label: 'Channels',
      icon: (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M4 6h16" />
          <path d="M4 12h16" />
          <path d="M4 18h16" />
          <circle cx="8" cy="6" r="2" fill="currentColor" />
          <circle cx="15" cy="12" r="2" fill="currentColor" />
          <circle cx="10" cy="18" r="2" fill="currentColor" />
        </svg>
      ),
    },
    {
      to: '/customer/appliances',
      label: 'Appliances',
      icon: (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M12 2v4" />
          <path d="M6.8 6.8l2.8 2.8" />
          <circle cx="12" cy="14" r="6" />
        </svg>
      ),
    },
    {
      to: '/customer/analytics',
      label: 'Energy Analytics',
      icon: (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <line x1="18" y1="20" x2="18" y2="10" />
          <line x1="12" y1="20" x2="12" y2="4" />
          <line x1="6" y1="20" x2="6" y2="14" />
        </svg>
      ),
    },
    {
      to: '/customer/alerts',
      label: 'Alerts & Faults',
      badgeCount: unreadAlerts,
      icon: (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
          <line x1="12" y1="9" x2="12" y2="13" />
          <line x1="12" y1="17" x2="12.01" y2="17" />
        </svg>
      ),
    },
    {
      to: '/customer/assistant',
      label: 'AI Assistant',
      icon: (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
        </svg>
      ),
    },
    {
      to: '/customer/profile',
      label: 'Profile & Settings',
      icon: (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
          <circle cx="12" cy="7" r="4" />
        </svg>
      ),
    },
  ];

  const pageTitle = ROUTE_TITLES[location.pathname] || 'Consumer Panel';

  return (
    <div className="workspace-shell">
      {sidebarOpen && (
        <div
          className="sidebar-overlay"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside className={`workspace-sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div className="sidebar-brand">
          <Link
            to="/"
            className="brand-link"
            onClick={() => setSidebarOpen(false)}
          >
            <span className="brand-mark" aria-hidden="true">
              <svg
                width="20"
                height="20"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />
              </svg>
            </span>
            <span className="brand-text">
              <span className="brand-name">IEMS</span>
              <span className="brand-sub">Consumer Panel</span>
            </span>
          </Link>
        </div>

        <nav className="sidebar-nav" aria-label="Consumer navigation">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `sidebar-link ${isActive ? 'active' : ''}`
              }
            >
              <span className="sidebar-icon" aria-hidden="true">
                {item.icon}
              </span>
              <span className="sidebar-label">{item.label}</span>
              {item.badgeCount !== undefined && item.badgeCount > 0 && (
                <span className="sidebar-badge">{item.badgeCount}</span>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="sidebar-user">
            <div className="sidebar-user-name">{user?.name || 'Customer'}</div>
            <div className="sidebar-user-email">{user?.email || '—'}</div>
          </div>
          <button
            type="button"
            className="btn btn-outline-light btn-full"
            onClick={handleLogout}
          >
            Logout
          </button>
        </div>
      </aside>

      <div className="workspace-main">
        <header className="workspace-topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="topbar-menu-btn"
              aria-label="Open sidebar navigation"
              onClick={() => setSidebarOpen(true)}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <line x1="3" y1="6" x2="21" y2="6" />
                <line x1="3" y1="12" x2="21" y2="12" />
                <line x1="3" y1="18" x2="21" y2="18" />
              </svg>
            </button>
            <div>
              <h1 className="topbar-title">{pageTitle}</h1>
              <span className="topbar-role">Customer Account</span>
            </div>
          </div>

          <div className="topbar-right">
            <Link to="/customer/alerts" className="topbar-alert-link">
              Alerts
              {unreadAlerts > 0 && (
                <span className="topbar-alert-count">{unreadAlerts}</span>
              )}
            </Link>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={handleLogout}
            >
              Logout
            </button>
          </div>
        </header>

        <main className="workspace-content">
          <Outlet context={{ refreshUnreadCount: loadUnreadCount }} />
        </main>
      </div>
    </div>
  );
}
