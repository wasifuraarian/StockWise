import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';

/* ------------------------------------------------------------ brand */
export function BrandMark({ size = 38 }) {
  return (
    <div className="brand-mark" style={size !== 38 ? { width: size, height: size, flexBasis: size } : undefined} aria-hidden="true">
      <svg viewBox="0 0 24 24" fill="none">
        <path d="M12 3L20 7.5V16.5L12 21L4 16.5V7.5L12 3Z" stroke="currentColor" strokeWidth="1.9" strokeLinejoin="round" />
        <path d="M4 7.5L12 12L20 7.5M12 12V21" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" />
        <path d="M8.5 5.2L16.5 9.7" stroke="#FFE1D4" strokeWidth="1.7" strokeLinecap="round" />
      </svg>
    </div>
  );
}

/* ------------------------------------------------------------ layout */
export function PageHeader({ title, actions }) {
  return (
    <header className="page-header">
      <h1>{title}</h1>
      {actions && <div className="page-actions">{actions}</div>}
    </header>
  );
}

export function Card({ title, actions, children, className = '' }) {
  return (
    <section className={`card ${className}`.trim()}>
      {(title || actions) && (
        <div className="card-head">
          {title && <h2>{title}</h2>}
          {actions && <div className="card-actions">{actions}</div>}
        </div>
      )}
      {children}
    </section>
  );
}

/* ---------------------------------------------------------- controls */
export function Button({ variant = 'primary', type = 'button', className = '', ...props }) {
  return <button type={type} className={`btn btn-${variant} ${className}`.trim()} {...props} />;
}

export function Badge({ tone = 'neutral', children }) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

export function Field({ label, children }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      {children}
    </label>
  );
}

export function Input({ className = '', ...props }) {
  return <input className={`input ${className}`.trim()} {...props} />;
}

export function Select({ className = '', children, ...props }) {
  return (
    <select className={`input ${className}`.trim()} {...props}>
      {children}
    </select>
  );
}

export function Textarea({ className = '', ...props }) {
  return <textarea className={`input textarea ${className}`.trim()} {...props} />;
}

export function SearchBox({ value, onChange }) {
  return (
    <div className="search">
      <svg className="search-ico" viewBox="0 0 24 24" aria-hidden="true">
        <circle cx="11" cy="11" r="7" />
        <path d="M20 20l-3.5-3.5" strokeLinecap="round" />
      </svg>
      <Input value={value} placeholder="Search" onChange={(event) => onChange(event.target.value)} />
      {value && (
        <button type="button" className="search-clear" aria-label="Clear search" onClick={() => onChange('')}>
          ✕
        </button>
      )}
    </div>
  );
}

export function Chips({ value, onChange, options }) {
  return (
    <div className="chips">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          className={`chip ${value === option.value ? 'is-active' : ''}`}
          onClick={() => onChange(option.value)}
        >
          {option.label}
          {option.count != null && <span>{option.count}</span>}
        </button>
      ))}
    </div>
  );
}

export function Stepper({ value, onChange, min = 0 }) {
  const n = Number(value) || 0;
  return (
    <div className="stepper">
      <button type="button" aria-label="Decrease" onClick={() => onChange(String(Math.max(min, n - 1)))}>
        −
      </button>
      <input type="number" min={min} required value={value} onChange={(event) => onChange(event.target.value)} />
      <button type="button" aria-label="Increase" onClick={() => onChange(String(n + 1))}>
        +
      </button>
    </div>
  );
}

/* -------------------------------------------------------------- stats */
export function Count({ value }) {
  const [shown, setShown] = useState(0);
  useEffect(() => {
    const target = Number(value) || 0;
    const start = performance.now();
    let frame;
    const tick = (now) => {
      const progress = Math.min(1, (now - start) / 600);
      setShown(Math.round(target * (1 - (1 - progress) ** 3)));
      if (progress < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [value]);
  return <>{shown.toLocaleString()}</>;
}

export function Stat({ label, value, tone, onClick, active }) {
  const Tag = onClick ? 'button' : 'div';
  const toneClass = tone ? `tone-${tone}` : '';
  return (
    <Tag
      type={onClick ? 'button' : undefined}
      className={`stat ${toneClass} ${onClick ? 'is-link' : ''} ${active ? 'is-active' : ''}`.trim()}
      onClick={onClick}
    >
      <span className="stat-label">{label}</span>
      <strong className={tone ? `text-${tone}` : ''}>
        {typeof value === 'number' ? <Count value={value} /> : value}
      </strong>
    </Tag>
  );
}

/* ------------------------------------------------------------ sorting */
export function useSort(initial = { key: null, dir: 'asc' }) {
  const [sort, setSort] = useState(initial);
  const toggle = (key) =>
    setSort((current) =>
      current.key === key
        ? { key, dir: current.dir === 'asc' ? 'desc' : 'asc' }
        : { key, dir: 'asc' }
    );
  const apply = (rows) => {
    if (!sort.key) return rows;
    const direction = sort.dir === 'asc' ? 1 : -1;
    return [...rows].sort((a, b) => {
      const x = a[sort.key];
      const y = b[sort.key];
      if (x == null) return 1;
      if (y == null) return -1;
      if (typeof x === 'number' && typeof y === 'number') return (x - y) * direction;
      return String(x).localeCompare(String(y), undefined, { numeric: true }) * direction;
    });
  };
  return { sort, toggle, apply };
}

export function Th({ sorter, k, className = '', children }) {
  const active = sorter.sort.key === k;
  return (
    <th className={`sortable ${className}`.trim()} onClick={() => sorter.toggle(k)}>
      {children}
      <span className={`sort-arrow ${active ? 'is-on' : ''}`}>
        {active ? (sorter.sort.dir === 'asc' ? '▲' : '▼') : '↕'}
      </span>
    </th>
  );
}

/* ------------------------------------------------------------ feedback */
export function EmptyState({ title, description }) {
  return (
    <div className="empty">
      <strong>{title}</strong>
      {description && <span>{description}</span>}
    </div>
  );
}

export function Skeleton({ rows = 3 }) {
  return (
    <div className="skeleton-list">
      {Array.from({ length: rows }).map((_, index) => (
        <div className="skeleton" key={index} />
      ))}
    </div>
  );
}

const ToastContext = createContext(null);

export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const remove = useCallback((id) => setItems((list) => list.filter((item) => item.id !== id)), []);
  const push = useCallback(
    (tone, message, action) => {
      const id = Math.random().toString(36).slice(2);
      setItems((list) => [...list.slice(-3), { id, tone, message, action }]);
      setTimeout(() => remove(id), action ? 7000 : tone === 'error' ? 6000 : 3200);
    },
    [remove]
  );
  const api = useMemo(
    () => ({
      success: (message, action) => push('success', message, action),
      error: (message) => push('error', message),
    }),
    [push]
  );
  return (
    <ToastContext.Provider value={api}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {items.map((item) => (
          <div key={item.id} className={`toast toast-${item.tone}`} onClick={() => remove(item.id)}>
            <span>{item.message}</span>
            {item.action && (
              <button
                type="button"
                onClick={(event) => {
                  event.stopPropagation();
                  item.action.onClick();
                  remove(item.id);
                }}
              >
                {item.action.label}
              </button>
            )}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

/** Pages report results through toasts instead of inline alert boxes. */
export function useFeedback() {
  const toast = useContext(ToastContext);
  return useMemo(
    () => ({
      setError: (message) => message && toast.error(message),
      setNotice: (message, action) => message && toast.success(message, action),
    }),
    [toast]
  );
}

/* -------------------------------------------------------------- modal */
export function Modal({ title, onClose, children, footer, small = false }) {
  useEffect(() => {
    const onKey = (event) => event.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={onClose}>
      <div
        className={`modal ${small ? 'modal-sm' : ''}`.trim()}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="modal-head">
          <h2>{title}</h2>
          <Button variant="ghost" onClick={onClose} aria-label="Close dialog">
            ✕
          </Button>
        </div>
        {children && <div className="modal-body">{children}</div>}
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>
  );
}

const ConfirmContext = createContext(null);

export function ConfirmProvider({ children }) {
  const [state, setState] = useState(null);
  const confirm = useCallback(
    (message, label = 'Delete') => new Promise((resolve) => setState({ message, label, resolve })),
    []
  );
  const close = (answer) => {
    state.resolve(answer);
    setState(null);
  };
  return (
    <ConfirmContext.Provider value={confirm}>
      {children}
      {state && (
        <Modal
          small
          title={state.message}
          onClose={() => close(false)}
          footer={
            <>
              <Button variant="ghost" onClick={() => close(false)}>
                Cancel
              </Button>
              <Button autoFocus onClick={() => close(true)}>
                {state.label}
              </Button>
            </>
          }
        />
      )}
    </ConfirmContext.Provider>
  );
}

export const useConfirm = () => useContext(ConfirmContext);

/* ------------------------------------------------------------ helpers */
export const money = (value) =>
  `৳${Number(value ?? 0).toLocaleString('en-BD', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export const formatDate = (value) =>
  value ? new Date(value).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }) : '—';
