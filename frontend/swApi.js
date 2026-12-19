// Self-contained HTTP & formatting helpers aligned with StockWise client.js / ui.jsx.
// Uses VITE_API_URL (default '/api') and the 'stockwise.token' Bearer header.

const API_BASE = (import.meta.env.VITE_API_URL || '/api').replace(/\/+$/, '');
export const TOKEN_KEY = 'stockwise.token';

// "Keep me signed in" stores the token in localStorage; otherwise it lives in sessionStorage.
// Both places must be checked or every request is sent without a token (401).
export function getToken() {
  try {
    return localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY) || '';
  } catch {
    return '';
  }
}

function buildUrl(path, params) {
  const url = `${API_BASE}${path.startsWith('/') ? path : `/${path}`}`;
  if (!params) return url;
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v === undefined || v === null || v === '') return;
    qs.append(k, String(v));
  });
  const str = qs.toString();
  return str ? `${url}?${str}` : url;
}

function errorMessage(data, status) {
  const detail =
    (data && typeof data === 'object' && (data.detail || data.message)) ||
    (typeof data === 'string' && data.slice(0, 180)) ||
    `Request failed (${status})`;
  return Array.isArray(detail) ? detail.map((d) => d.msg || String(d)).join('; ') : String(detail);
}

async function request(method, path, { params, body, expect = 'json' } = {}) {
  const token = getToken();
  const headers = { Accept: expect === 'text' ? 'text/html,application/json' : 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers['Content-Type'] = 'application/json';

  const res = await fetch(buildUrl(path, params), {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (res.status === 204) return null;

  const contentType = res.headers.get('content-type') || '';
  const isJson = contentType.includes('application/json');
  const data = isJson ? await res.json().catch(() => null) : await res.text().catch(() => '');

  if (!res.ok) {
    const err = new Error(errorMessage(data, res.status));
    err.status = res.status;
    err.data = data;
    throw err;
  }

  if (expect === 'text') return typeof data === 'string' ? data : JSON.stringify(data);
  if (!isJson) {
    throw new Error('Server returned a non-JSON response.');
  }
  return data;
}

export const swApi = {
  get: (path, params) => request('GET', path, { params }),
  // Plain text / HTML (used for the printable receipt).
  getText: (path, params) => request('GET', path, { params, expect: 'text' }),
  post: (path, body, params) => request('POST', path, { body, params }),
  patch: (path, body, params) => request('PATCH', path, { body, params }),
  del: (path, params) => request('DELETE', path, { params }),
};

export function money(value) {
  const num = Number(value ?? 0);
  const safe = Number.isFinite(num) ? num : 0;
  return `৳${safe.toLocaleString('en-BD', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function fmtDateTime(iso) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  return d.toLocaleString('en-BD', {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function fmtDate(iso) {
  if (!iso) return '—';
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00` : iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  return d.toLocaleDateString('en-BD', {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
  });
}

// Last-resort fallback only. The pages normally learn the role from GET /sales/me
// (see useCurrentUser.js), which is always correct for the signed-in account.
export function readCurrentUser() {
  try {
    const raw = localStorage.getItem('stockwise.user') || sessionStorage.getItem('stockwise.user');
    if (raw) return JSON.parse(raw);
  } catch {
    // fall through
  }
  try {
    const token = getToken();
    if (!token || !token.includes('.')) return null;
    const payload = JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')));
    return {
      role: payload.role || '',
      full_name: payload.name || payload.full_name || payload.sub || '',
    };
  } catch {
    return null;
  }
}

export function openPrintableHtml(htmlContent) {
  const win = window.open('', '_blank', 'width=460,height=700');
  if (!win) {
    window.print();
    return;
  }
  win.document.open();
  win.document.write(htmlContent);
  win.document.close();
  win.focus();
  setTimeout(() => win.print(), 250);
}
