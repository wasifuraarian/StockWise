import { useEffect, useRef, useState } from 'react';
import { BrandMark } from '../../shared/components/ui';
import { useAuth } from './AuthProvider';
import './auth.css';

const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const STRENGTH_LABELS = ['', 'Weak', 'Fair', 'Good', 'Strong'];

// Shop staff first, then the two outside logins (supplier portal, delivery panel).
const LOGIN_ROLES = [
  { value: 'OWNER', label: 'Owner', hint: 'Full access' },
  { value: 'WAREHOUSE_MANAGER', label: 'Warehouse manager', hint: 'Stock, suppliers, dispatch' },
  { value: 'SHOP_MANAGER', label: 'Shop manager', hint: 'Shop orders and counts' },
  { value: 'CASHIER', label: 'Cashier', hint: 'Billing and returns' },
  { value: 'SUPPLIER', label: 'Supplier', hint: 'Quotes and orders' },
  { value: 'DRIVER', label: 'Delivery driver', hint: 'Daily deliveries' },
];
const ROLE_KEY = 'stockwise.loginAs';

function savedRole() {
  try {
    const value = localStorage.getItem(ROLE_KEY);
    return LOGIN_ROLES.some((role) => role.value === value) ? value : 'OWNER';
  } catch {
    return 'OWNER';
  }
}

const MODES = {
  login: {
    title: 'Welcome back',
    sub: 'Sign in to pick up where the last count left off.',
    submit: 'Sign in',
  },
  register: {
    title: 'Create your account',
    sub: 'Set up access for your shop in under a minute.',
    submit: 'Create account',
  },
};

function passwordChecks(password) {
  return {
    length: password.length >= 8,
    letter: /[A-Za-z]/.test(password),
    digit: /\d/.test(password),
  };
}

function passwordScore(password) {
  if (!password) return 0;
  const checks = passwordChecks(password);
  if (!checks.length || !checks.letter || !checks.digit) return 1;
  let score = 2;
  if (/[a-z]/.test(password) && /[A-Z]/.test(password)) score += 1;
  if (/[^A-Za-z0-9]/.test(password) || password.length >= 12) score += 1;
  return Math.min(score, 4);
}

function validate(mode, values) {
  const errors = {};
  if (mode === 'register' && values.fullName.trim().length < 2) errors.fullName = 'Enter your full name.';
  if (!values.email.trim()) errors.email = 'Enter your email address.';
  else if (!EMAIL_RE.test(values.email.trim())) errors.email = 'That email address does not look right.';
  if (!values.password) errors.password = 'Enter your password.';
  else if (mode === 'register') {
    const checks = passwordChecks(values.password);
    if (!checks.length || !checks.letter || !checks.digit) {
      errors.password = 'Use 8+ characters with a letter and a number.';
    }
  }
  if (mode === 'register' && values.confirm !== values.password) errors.confirm = 'Passwords do not match.';
  return errors;
}

/* ------------------------------------------------------------- pieces */
function Icon({ d }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className="auth-icon">
      <path d={d} />
    </svg>
  );
}

const ICONS = {
  user: 'M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2M12 11a4 4 0 100-8 4 4 0 000 8z',
  mail: 'M3 5h18v14H3zM3 7l9 6 9-6',
  lock: 'M5 11h14v10H5zM8 11V7a4 4 0 018 0v4',
  eye: 'M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12zM12 15a3 3 0 100-6 3 3 0 000 6z',
  eyeOff: 'M17.9 17.9A10.9 10.9 0 0112 19C5 19 1 12 1 12a18 18 0 015.1-5.9M9.9 5.1A10 10 0 0112 5c7 0 11 7 11 7a18 18 0 01-2.2 3.2M1 1l22 22M14.1 14.1a3 3 0 01-4.2-4.2',
  check: 'M5 12l5 5L20 7',
};

function AuthField({ label, icon, error, children }) {
  return (
    <label className={`auth-field ${error ? 'has-error' : ''}`}>
      <span className="auth-label">{label}</span>
      <span className="auth-control">
        <Icon d={ICONS[icon]} />
        {children}
      </span>
      {error && (
        <span className="auth-error" role="alert">
          {error}
        </span>
      )}
    </label>
  );
}

function PasswordInput({ value, onChange, onBlur, autoComplete, invalid, placeholder, onCaps, id }) {
  const [shown, setShown] = useState(false);
  return (
    <>
      <input
        id={id}
        type={shown ? 'text' : 'password'}
        value={value}
        placeholder={placeholder}
        autoComplete={autoComplete}
        aria-invalid={invalid || undefined}
        onChange={onChange}
        onBlur={(event) => {
          onCaps?.(false);
          onBlur?.(event);
        }}
        onKeyUp={(event) => onCaps?.(event.getModifierState?.('CapsLock') ?? false)}
      />
      <button
        type="button"
        className="auth-peek"
        aria-label={shown ? 'Hide password' : 'Show password'}
        aria-pressed={shown}
        onClick={() => setShown((current) => !current)}
      >
        <Icon d={shown ? ICONS.eyeOff : ICONS.eye} />
      </button>
    </>
  );
}

function StrengthMeter({ password }) {
  const score = passwordScore(password);
  const checks = passwordChecks(password);
  return (
    <div className="strength" aria-live="polite">
      <div className="strength-bars" data-score={score}>
        {[1, 2, 3, 4].map((step) => (
          <i key={step} className={score >= step ? 'on' : ''} />
        ))}
        <span className="strength-label">{STRENGTH_LABELS[score]}</span>
      </div>
      <ul className="rules">
        <li className={checks.length ? 'met' : ''}>8+ characters</li>
        <li className={checks.letter ? 'met' : ''}>A letter</li>
        <li className={checks.digit ? 'met' : ''}>A number</li>
      </ul>
    </div>
  );
}

// Isometric crate stack: [column, row, height in crates]. Back (small column+row) is drawn first.
const STACKS = [
  [0, 0, 3], [1, 0, 2], [2, 0, 1],
  [0, 1, 2], [1, 1, 3], [2, 1, 1],
  [0, 2, 1], [1, 2, 1],
];
const LOW_CRATE = '2-1-0'; // the amber one that needs a reorder
const PALETTES = [
  ['#f28c6a', '#d94e1f', '#9c3211'],
  ['#6cc5a7', '#0f6b4e', '#0a4834'],
  ['#e8e2d5', '#c8bfa9', '#998f7a'],
];
const AMBER = ['#fde68a', '#f59e0b', '#b45309'];
const W = 46;
const T = W * 0.577;
const H = 44;

function buildCrates() {
  const crates = [];
  STACKS.forEach(([i, j, height]) => {
    for (let k = 0; k < height; k += 1) crates.push({ i, j, k, id: `${i}-${j}-${k}` });
  });
  crates.sort((a, b) => a.i + a.j - (b.i + b.j) || a.k - b.k);
  return crates.map((crate, order) => {
    const cx = 260 + (crate.i - crate.j) * W;
    const cy = 150 + (crate.i + crate.j) * T - crate.k * H;
    const [top, left, right] = crate.id === LOW_CRATE ? AMBER : PALETTES[(crate.i + crate.j * 2 + crate.k) % 3];
    const pt = (x, y) => `${x},${y}`;
    return {
      ...crate,
      order,
      low: crate.id === LOW_CRATE,
      top: [pt(cx, cy), pt(cx + W, cy + T), pt(cx, cy + 2 * T), pt(cx - W, cy + T)].join(' '),
      left: [pt(cx - W, cy + T), pt(cx, cy + 2 * T), pt(cx, cy + 2 * T + H), pt(cx - W, cy + T + H)].join(' '),
      right: [pt(cx + W, cy + T), pt(cx, cy + 2 * T), pt(cx, cy + 2 * T + H), pt(cx + W, cy + T + H)].join(' '),
      tape: { x1: cx - W / 2, y1: cy + T / 2, x2: cx + W / 2, y2: cy + 1.5 * T },
      colors: { top, left, right },
    };
  });
}

const CRATES = buildCrates();

function ShelfPanel({ activeRole, mode }) {
  const selectedRole = LOGIN_ROLES.find((r) => r.value === activeRole) || LOGIN_ROLES[0];
  return (
    <aside className="auth-hero" aria-hidden="true">
      <div className="hero-glow hero-glow-a" />
      <div className="hero-glow hero-glow-b" />

      <div className="hero-top-bar">
        <div className="hero-brand">
          <BrandMark />
          <strong>StockWise</strong>
        </div>
        <span className="hero-coord">BAY-04 // LIVE LEDGER</span>
      </div>

      <div className="hero-copy">
        <span className="hero-eyebrow">Shop · Warehouse · Fleet Dispatch</span>
        <h2>Every shelf, counted.</h2>
        <p>Track stock levels, approve restocks and send out deliveries from one place.</p>
      </div>

      <div className="hero-stage">
        <svg viewBox="0 0 520 430" className="crates" role="presentation">
          <defs>
            <radialGradient id="floor" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="#d94e1f" stopOpacity="0.42" />
              <stop offset="100%" stopColor="#d94e1f" stopOpacity="0" />
            </radialGradient>
          </defs>
          <ellipse cx="260" cy="300" rx="235" ry="92" fill="url(#floor)" className="floor" />
          <g className="crate-float">
            {CRATES.map((crate) => (
              <g
                key={crate.id}
                className={`crate ${crate.low ? 'is-low' : ''}`}
                style={{ '--d': `${0.15 + crate.order * 0.07}s` }}
              >
                <polygon points={crate.left} fill={crate.colors.left} />
                <polygon points={crate.right} fill={crate.colors.right} />
                <polygon points={crate.top} fill={crate.colors.top} />
                <line {...crate.tape} className="tape" />
                <polygon points={crate.top} className="edge" />
                <polygon points={crate.left} className="edge" />
                <polygon points={crate.right} className="edge" />
              </g>
            ))}
          </g>
        </svg>

        <div className="chip-float chip-a">
          <span className="chip-ico ok">✓</span>
          <div>
            <strong>Restock approved</strong>
            <small>RST-2026-0012 · 24 items</small>
          </div>
        </div>
        <div className="chip-float chip-b">
          <span className="chip-ico warn">!</span>
          <div>
            <strong>Low stock</strong>
            <small>Dish Wash Liquid · 6 left</small>
          </div>
        </div>
        <div className="chip-float chip-c">
          <span className="chip-ico info">→</span>
          <div>
            <strong>Delivery dispatched</strong>
            <small>Van DH-1234 · Uttara</small>
          </div>
        </div>
      </div>

      <div className="hero-footer-strip">
        <span>{mode === 'login' ? 'SELECTED ACCESS' : 'NEW OPERATOR'}</span>
        <span className="hero-tier-badge">
          {mode === 'login' ? `${selectedRole.label.toUpperCase()} · ${selectedRole.hint}` : 'SHOP ACCOUNT SETUP'}
        </span>
      </div>
    </aside>
  );
}

/* --------------------------------------------------------------- page */
export default function AuthPage() {
  const { login, register } = useAuth();
  const [mode, setMode] = useState('login');
  const [values, setValues] = useState({ fullName: '', email: '', password: '', confirm: '' });
  const [remember, setRemember] = useState(true);
  const [loginAs, setLoginAs] = useState(savedRole);
  const [touched, setTouched] = useState({});
  const [attempted, setAttempted] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [serverError, setServerError] = useState('');
  const [capsOn, setCapsOn] = useState(false);
  const formRef = useRef(null);
  const cardRef = useRef(null);

  const shake = () =>
    cardRef.current?.animate(
      [
        { transform: 'translateX(0)' },
        { transform: 'translateX(-7px)' },
        { transform: 'translateX(6px)' },
        { transform: 'translateX(-4px)' },
        { transform: 'translateX(2px)' },
        { transform: 'translateX(0)' },
      ],
      { duration: 380, easing: 'ease' }
    );

  const errors = validate(mode, values);
  const showError = (field) => (touched[field] || attempted) && errors[field];
  const set = (field) => (event) => {
    setValues((current) => ({ ...current, [field]: event.target.value }));
    if (serverError) setServerError('');
  };
  const blur = (field) => () => setTouched((current) => ({ ...current, [field]: true }));

  useEffect(() => {
    document.title = `${MODES[mode].submit} - StockWise`;
  }, [mode]);

  const switchMode = (next) => {
    if (next === mode || submitting) return;
    setMode(next);
    setServerError('');
    setTouched({});
    setAttempted(false);
    setCapsOn(false);
    setValues((current) => ({ ...current, password: '', confirm: '' }));
  };

  const rejectForm = () => {
    shake();
    requestAnimationFrame(() => formRef.current?.querySelector('[aria-invalid="true"]')?.focus());
  };

  const submit = async (event) => {
    event.preventDefault();
    if (submitting) return;
    setAttempted(true);
    if (Object.keys(errors).length) {
      rejectForm();
      return;
    }
    setSubmitting(true);
    setServerError('');
    try {
      const email = values.email.trim().toLowerCase();
      if (mode === 'login') {
        try {
          localStorage.setItem(ROLE_KEY, loginAs);
        } catch {
          /* remembering the choice is optional */
        }
        await login({ email, password: values.password, remember, loginAs });
      } else {
        await register({ fullName: values.fullName.trim(), email, password: values.password, remember });
      }
    } catch (error) {
      setServerError(error.message);
      shake();
      setSubmitting(false);
    }
  };

  const copy = MODES[mode];
  const invalid = (field) => Boolean(showError(field));

  return (
    <div className="auth-shell">
      <ShelfPanel activeRole={loginAs} mode={mode} />

      <main className="auth-side">
        <div className="auth-card" ref={cardRef}>
          <div className="auth-mobile-brand">
            <BrandMark />
            <strong>StockWise</strong>
          </div>

          <div className="auth-tabs" role="tablist" aria-label="Account">
            <span className="auth-tabs-pill" data-mode={mode} />
            {Object.keys(MODES).map((key) => (
              <button
                key={key}
                type="button"
                role="tab"
                aria-selected={mode === key}
                className={mode === key ? 'is-active' : ''}
                onClick={() => switchMode(key)}
              >
                {key === 'login' ? 'Sign in' : 'Create account'}
              </button>
            ))}
          </div>

          <form key={mode} ref={formRef} className="auth-form" onSubmit={submit} noValidate>
            <header>
              <h1>{copy.title}</h1>
              <p>{copy.sub}</p>
            </header>

            {serverError && (
              <div className="auth-alert" role="alert">
                {serverError}
              </div>
            )}

            {mode === 'login' && (
              <div className="auth-role" role="radiogroup" aria-label="Sign in as">
                <span className="auth-role-label">Sign in as</span>
                <div className="auth-role-options">
                  {LOGIN_ROLES.map((role) => (
                    <button
                      key={role.value}
                      type="button"
                      role="radio"
                      aria-checked={loginAs === role.value}
                      className={loginAs === role.value ? 'is-active' : ''}
                      onClick={() => {
                        setLoginAs(role.value);
                        if (serverError) setServerError('');
                      }}
                    >
                      <strong>{role.label}</strong>
                      <small>{role.hint}</small>
                    </button>
                  ))}
                </div>
                <span className="auth-role-note">Pick the role your account was given. It must match.</span>
              </div>
            )}

            {mode === 'register' && (
              <AuthField label="Full name" icon="user" error={showError('fullName')}>
                <input
                  type="text"
                  value={values.fullName}
                  placeholder="Rakib Ahmed"
                  autoComplete="name"
                  autoFocus
                  aria-invalid={invalid('fullName') || undefined}
                  onChange={set('fullName')}
                  onBlur={blur('fullName')}
                />
              </AuthField>
            )}

            <AuthField label="Email" icon="mail" error={showError('email')}>
              <input
                type="email"
                value={values.email}
                placeholder="you@yourshop.com"
                autoComplete="email"
                autoFocus={mode === 'login'}
                aria-invalid={invalid('email') || undefined}
                onChange={set('email')}
                onBlur={blur('email')}
              />
            </AuthField>

            <AuthField label="Password" icon="lock" error={showError('password')}>
              <PasswordInput
                value={values.password}
                placeholder={mode === 'login' ? 'Your password' : 'Create a password'}
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                invalid={invalid('password')}
                onChange={set('password')}
                onBlur={blur('password')}
                onCaps={setCapsOn}
              />
            </AuthField>
            {capsOn && <p className="auth-hint">Caps Lock is on.</p>}

            {mode === 'register' && (
              <>
                <StrengthMeter password={values.password} />
                <AuthField label="Confirm password" icon="lock" error={showError('confirm')}>
                  <PasswordInput
                    value={values.confirm}
                    placeholder="Type it again"
                    autoComplete="new-password"
                    invalid={invalid('confirm')}
                    onChange={set('confirm')}
                    onBlur={blur('confirm')}
                  />
                  {values.confirm && values.confirm === values.password && (
                    <Icon d={ICONS.check} />
                  )}
                </AuthField>
              </>
            )}

            <label className="auth-remember">
              <input type="checkbox" checked={remember} onChange={(event) => setRemember(event.target.checked)} />
              <span>Keep me signed in on this device</span>
            </label>

            <button type="submit" className="auth-submit" disabled={submitting}>
              {submitting ? (
                <>
                  <span className="spinner" aria-hidden="true" />
                  {mode === 'login' ? 'Signing in…' : 'Creating account…'}
                </>
              ) : (
                copy.submit
              )}
            </button>

            <p className="auth-switch">
              {mode === 'login' ? 'New to StockWise?' : 'Already have an account?'}{' '}
              <button type="button" onClick={() => switchMode(mode === 'login' ? 'register' : 'login')}>
                {mode === 'login' ? 'Create an account' : 'Sign in'}
              </button>
            </p>
          </form>
        </div>
      </main>
    </div>
  );
}
