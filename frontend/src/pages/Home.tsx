import { useEffect } from 'react';
import type { ReactNode } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

interface FeatureItem {
  title: string;
  description: string;
  icon: ReactNode;
}

const FEATURES: FeatureItem[] = [
  {
    title: 'Smart Energy Monitoring',
    description:
      'Designed to track electricity consumption, generation sources, and storage levels across connected customer and industrial nodes.',
    icon: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
      </svg>
    ),
  },
  {
    title: 'Energy Consumption Analysis',
    description:
      'Planned load breakdown by equipment and time window to help pinpoint usage trends and peak-demand periods.',
    icon: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <line x1="18" y1="20" x2="18" y2="10" />
        <line x1="12" y1="20" x2="12" y2="4" />
        <line x1="6" y1="20" x2="6" y2="14" />
      </svg>
    ),
  },
  {
    title: 'Risk Detection',
    description:
      'Intended to flag abnormal power spikes, supply shortfalls, and storage safety-margin risks before disruptions occur.',
    icon: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
        <line x1="12" y1="9" x2="12" y2="13" />
        <line x1="12" y1="17" x2="12.01" y2="17" />
      </svg>
    ),
  },
  {
    title: 'Energy Bill Estimation',
    description:
      'Planned forecasting tools to estimate upcoming electricity costs based on recorded consumption patterns.',
    icon: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <rect x="2" y="5" width="20" height="14" rx="2" />
        <line x1="2" y1="10" x2="22" y2="10" />
      </svg>
    ),
  },
  {
    title: 'AI-Powered Insights',
    description:
      'Future AI-assisted recommendations to optimize energy distribution, reduce waste, and support operational decisions.',
    icon: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <circle cx="12" cy="12" r="3" />
        <path d="M12 2v3" />
        <path d="M12 19v3" />
        <path d="M4.93 4.93l2.12 2.12" />
        <path d="M16.95 16.95l2.12 2.12" />
        <path d="M2 12h3" />
        <path d="M19 12h3" />
        <path d="M4.93 19.07l2.12-2.12" />
        <path d="M16.95 7.05l2.12-2.12" />
      </svg>
    ),
  },
];

export function Home() {
  const { isAuthenticated, role } = useAuth();
  const { hash } = useLocation();
  const dashboardPath =
    role === 'industry' ? '/industry/dashboard' : '/customer/dashboard';

  useEffect(() => {
    if (!hash) {
      return;
    }
    const target = document.getElementById(hash.slice(1));
    if (target) {
      target.scrollIntoView({ behavior: 'smooth' });
    }
  }, [hash]);

  return (
    <>
      <section className="hero">
        <div className="container hero-grid">
          <div>
            <span className="hero-eyebrow">
              AI-Powered Industrial Energy Management System
            </span>
            <h1 className="hero-title">
              Unified Energy Access for Customers &amp; Industry
            </h1>
            <p className="hero-tagline">
              Intelligent Energy Monitoring and Management
            </p>
            <p className="hero-description">
              IEMS is a modular platform connecting energy consumers and
              industrial producers. Start by creating your role-based account or
              signing in to access your workspace.
            </p>

            <div className="hero-actions">
              {isAuthenticated ? (
                <Link to={dashboardPath} className="btn btn-primary btn-lg">
                  Go to Dashboard
                </Link>
              ) : (
                <>
                  <Link to="/register" className="btn btn-primary btn-lg">
                    Register Account
                  </Link>
                  <Link to="/login" className="btn btn-outline-light btn-lg">
                    Login
                  </Link>
                </>
              )}
            </div>
          </div>

          <aside className="hero-panel" aria-label="Platform Account Roles">
            <div className="hero-panel-header">
              <span className="hero-panel-title">Account Architecture</span>
              <span className="status-pill">Stage 1: Auth</span>
            </div>

            <div className="panel-role-list">
              <div className="panel-role-item">
                <h2 className="panel-role-title">
                  <span className="panel-role-dot" aria-hidden="true" />
                  Customer Portal
                </h2>
                <p className="panel-role-desc">
                  For end users monitoring electricity consumption, connected
                  devices, energy bills, and usage patterns.
                </p>
              </div>

              <div className="panel-role-item">
                <h2 className="panel-role-title">
                  <span className="panel-role-dot" aria-hidden="true" />
                  Industry Portal
                </h2>
                <p className="panel-role-desc">
                  For industrial operators overseeing energy production,
                  consumption, electrical equipment, and distribution.
                </p>
              </div>
            </div>
          </aside>
        </div>
      </section>

      <section id="features" className="section">
        <div className="container">
          <div className="section-header">
            <p className="section-label">Platform Roadmap</p>
            <h2 className="section-title">Core Platform Capabilities</h2>
            <p className="section-subtitle">
              IEMS is being built in stages. The capabilities below represent
              the target system modules planned across upcoming releases.
            </p>
          </div>

          <div className="features-grid">
            {FEATURES.map((feature) => (
              <article key={feature.title} className="feature-card">
                <div className="feature-icon" aria-hidden="true">
                  {feature.icon}
                </div>
                <h3 className="feature-title">{feature.title}</h3>
                <p className="feature-desc">{feature.description}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section id="roles" className="section section-muted">
        <div className="container">
          <div className="section-header">
            <p className="section-label">Role-Based Access</p>
            <h2 className="section-title">Two Dedicated Account Types</h2>
            <p className="section-subtitle">
              Select the account type that matches your operational role during
              registration.
            </p>
          </div>

          <div className="roles-grid">
            <article className="role-card">
              <span className="role-badge">Customer</span>
              <h3 className="role-card-title">Energy Consumers</h3>
              <p className="role-card-text">
                Built for individual and commercial electricity consumers who
                need visibility into daily usage and billing.
              </p>
              <ul className="role-list">
                <li>Electricity consumption tracking</li>
                <li>Electrical device oversight</li>
                <li>Energy bill estimation &amp; consumption patterns</li>
              </ul>
            </article>

            <article className="role-card">
              <span className="role-badge">Industry</span>
              <h3 className="role-card-title">Industrial Operators</h3>
              <p className="role-card-text">
                Built for industrial facilities managing power generation,
                equipment load, and energy distribution.
              </p>
              <ul className="role-list">
                <li>Energy production &amp; consumption tracking</li>
                <li>Industrial electrical equipment oversight</li>
                <li>Energy distribution management</li>
              </ul>
            </article>
          </div>
        </div>
      </section>
    </>
  );
}
