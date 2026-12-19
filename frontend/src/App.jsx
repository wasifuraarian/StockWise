import { useEffect, useState } from 'react';
import { api } from './services/client';
import AuthPage from './features/auth/AuthPage.jsx';
import { useAuth } from './features/auth/AuthProvider.jsx';
import { FEATURES, readRoute, routeFor } from './routing/routes';
import { ROLE_LABELS, canViewPage } from './shared/permissions';
import { BrandMark } from './shared/components/ui';
import AlertBell from './features/alerts/AlertBell.jsx';

const initials = (name) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('');

function CommandPalette({ features, activeKey, onSelect, onClose }) {
  const [q, setQ] = useState('');
  const needle = q.trim().toLowerCase();
  const matches = features.filter(
    (feature) => !needle || `${feature.title} ${feature.key}`.toLowerCase().includes(needle)
  );

  useEffect(() => {
    const onKey = (event) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  return (
    <div className="cmd-backdrop" role="presentation" onMouseDown={onClose}>
      <div className="cmd-box" role="dialog" aria-modal="true" aria-label="Quick navigation" onMouseDown={(e) => e.stopPropagation()}>
        <div className="cmd-input-row">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
            <circle cx="11" cy="11" r="7" />
            <path d="M20 20l-3.5-3.5" strokeLinecap="round" />
          </svg>
          <input
            autoFocus
            value={q}
            onChange={(event) => setQ(event.target.value)}
            placeholder="Jump to workspace module…"
          />
          <span className="kbd">ESC</span>
        </div>
        <div className="cmd-list">
          {matches.map((feature, index) => (
            <button
              key={feature.key}
              type="button"
              className={`cmd-item ${feature.key === activeKey ? 'is-current' : ''}`}
              onClick={() => {
                onSelect(feature.key);
                onClose();
              }}
            >
              <span className="cmd-item-left">
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d={feature.icon} />
                </svg>
                <span>{feature.title}</span>
              </span>
              <span className="kbd">{String(index + 1).padStart(2, '0')}</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

function Shell({ user, onLogout }) {
  // Only the pages this role may open (a supplier or driver sees just their portal).
  const features = FEATURES.filter((feature) => canViewPage(user, feature.key));
  const [activeKey, setActiveKey] = useState(() => readRoute(features));
  const [params, setParams] = useState(null);
  const [navId, setNavId] = useState(0);
  const [health, setHealth] = useState(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);

  useEffect(() => {
    const onHashChange = () => setActiveKey(readRoute(features));
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
  }, []);

  useEffect(() => {
    const onKeyDown = (event) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        setPaletteOpen((open) => !open);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  useEffect(() => {
    let active = true;
    api
      .get('/health')
      .then((data) => active && setHealth(data))
      .catch(() => active && setHealth({ status: 'down' }));
    return () => {
      active = false;
    };
  }, []);

  const navigate = (key, extra = null) => {
    setParams(extra);
    setNavId((id) => id + 1);
    window.location.hash = key;
    setActiveKey(key);
    setSidebarOpen(false);
  };

  const active = routeFor(activeKey, features);
  const ActiveView = active.component;
  const online = health?.status === 'ok';
  const roleLabel = ROLE_LABELS[(user?.role || '').toUpperCase()] || user?.role || 'Staff';

  return (
    <div className="app-shell">
      {sidebarOpen && <div className="scrim" onClick={() => setSidebarOpen(false)} />}
      <aside className={`sidebar ${sidebarOpen ? 'is-open' : ''} ${collapsed ? 'is-collapsed' : ''}`}>
        <div className="sidebar-head">
          <div className="sidebar-brand">
            <BrandMark />
            <div className="sidebar-brand-text">
              <strong>StockWise</strong>
              <span>Ops Ledger</span>
            </div>
          </div>
          <button
            type="button"
            className="rail-toggle"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? '»' : '«'}
          </button>
        </div>

        <div className="nav-section-label">Modules</div>
        <nav>
          {features.map((feature, index) => (
            <button
              key={feature.key}
              type="button"
              title={collapsed ? feature.title : undefined}
              className={`nav-item ${feature.key === activeKey ? 'is-active' : ''}`}
              onClick={() => navigate(feature.key)}
            >
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d={feature.icon} />
              </svg>
              <span className="nav-label">{feature.title}</span>
              <span className="nav-idx">{String(index + 1).padStart(2, '0')}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-user">
          <div className="avatar" aria-hidden="true">
            {initials(user.full_name)}
          </div>
          <div className="sidebar-user-text">
            <strong title={user.full_name}>{user.full_name}</strong>
            <span title={user.email}>{user.email}</span>
            <span className="role-pill-dark">{roleLabel}</span>
          </div>
          <button type="button" className="signout" onClick={onLogout} aria-label="Sign out" title="Sign out">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M9 21H5V3h4M16 17l5-5-5-5M21 12H9" />
            </svg>
          </button>
        </div>

        <div className="sidebar-foot" title={online ? 'API online' : 'API offline'}>
          <span className={`status-dot ${online ? 'is-ok' : 'is-down'}`} />
          <span className="sidebar-foot-text">{online ? 'API · Online' : 'API · Offline'}</span>
        </div>
      </aside>

      <div className="content">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="menu-toggle"
              onClick={() => setSidebarOpen((open) => !open)}
              aria-label="Toggle navigation"
            >
              ☰
            </button>
            <div className="topbar-crumb">
              <span className="topbar-crumb-tag">{active.key}</span>
              <strong>{active.title}</strong>
            </div>
          </div>

          <div className="topbar-right">
            <button type="button" className="cmd-trigger" onClick={() => setPaletteOpen(true)}>
              <span>Quick jump…</span>
              <span className="kbd">Ctrl K</span>
            </button>
            {canViewPage(user, 'alerts') && <AlertBell onNavigate={navigate} />}
            <div className="telemetry-pill" title={online ? 'API online' : 'API offline'}>
              <span className={`status-dot ${online ? 'is-ok' : 'is-down'}`} />
              <span>{online ? 'Synced' : 'Offline'}</span>
            </div>
          </div>
        </header>

        <main className="page">
          <ActiveView key={`${activeKey}:${navId}`} onNavigate={navigate} params={params} />
        </main>
      </div>

      {paletteOpen && (
        <CommandPalette
          features={features}
          activeKey={activeKey}
          onSelect={(key) => navigate(key)}
          onClose={() => setPaletteOpen(false)}
        />
      )}
    </div>
  );
}

/** Shows the sign-in page until there is a valid session, then the app. */
export default function App() {
  const { status, user, logout } = useAuth();

  if (status === 'checking') {
    return (
      <div className="auth-splash" role="status" aria-label="Loading">
        <BrandMark size={44} />
      </div>
    );
  }
  if (status !== 'authenticated') return <AuthPage />;
  return <Shell user={user} onLogout={logout} />;
}
