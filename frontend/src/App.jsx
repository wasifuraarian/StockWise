import { useEffect, useState } from 'react';
import { api } from './services/client';
import AuthPage from './features/auth/AuthPage.jsx';
import { useAuth } from './features/auth/AuthProvider.jsx';
import { FEATURES, readRoute, routeFor } from './routing/routes';
import { canViewPage } from './shared/permissions';

const initials = (name) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('');

function Shell({ user, onLogout }) {
  // Only the pages this role may open (a supplier or driver sees just their portal).
  const features = FEATURES.filter((feature) => canViewPage(user, feature.key));
  const [activeKey, setActiveKey] = useState(() => readRoute(features));
  const [params, setParams] = useState(null);
  const [navId, setNavId] = useState(0);
  const [health, setHealth] = useState(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);

  useEffect(() => {
    const onHashChange = () => setActiveKey(readRoute(features));
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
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

  return (
    <div className="app-shell">
      {sidebarOpen && <div className="scrim" onClick={() => setSidebarOpen(false)} />}
      <aside className={`sidebar ${sidebarOpen ? 'is-open' : ''}`}>
        <div className="sidebar-brand">
          <div className="brand-mark">SW</div>
          <strong>StockWise</strong>
        </div>

        <nav>
          {features.map((feature) => (
            <button
              key={feature.key}
              type="button"
              className={`nav-item ${feature.key === activeKey ? 'is-active' : ''}`}
              onClick={() => navigate(feature.key)}
            >
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d={feature.icon} />
              </svg>
              {feature.title}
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
          </div>
          <button type="button" className="signout" onClick={onLogout} aria-label="Sign out" title="Sign out">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M9 21H5V3h4M16 17l5-5-5-5M21 12H9" />
            </svg>
          </button>
        </div>

        <div className="sidebar-foot" title={online ? 'API online' : 'API offline'}>
          <span className={`status-dot ${online ? 'is-ok' : 'is-down'}`} />
          {online ? 'Online' : 'Offline'}
        </div>
      </aside>

      <div className="content">
        <header className="topbar">
          <button
            type="button"
            className="menu-toggle"
            onClick={() => setSidebarOpen((open) => !open)}
            aria-label="Toggle navigation"
          >
            ☰
          </button>
          <strong>{active.title}</strong>
        </header>

        <main className="page">
          <ActiveView key={`${activeKey}:${navId}`} onNavigate={navigate} params={params} />
        </main>
      </div>
    </div>
  );
}

/** Shows the sign-in page until there is a valid session, then the app. */
export default function App() {
  const { status, user, logout } = useAuth();

  if (status === 'checking') {
    return (
      <div className="auth-splash" role="status" aria-label="Loading">
        <div className="brand-mark">SW</div>
      </div>
    );
  }
  if (status !== 'authenticated') return <AuthPage />;
  return <Shell user={user} onLogout={logout} />;
}
