// Thin HTTP client shared by every view. Business rules stay on the server.
const BASE_URL = import.meta.env.VITE_API_URL || '/api';

function readableError(payload) {
  if (!payload) return 'Request failed. Is the API running?';
  const { detail } = payload;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => `${(item.loc || []).slice(1).join('.') || 'field'}: ${item.msg}`)
      .join(', ');
  }
  return 'Request failed.';
}

const TOKEN_KEY = 'stockwise.token';

/** Sign-in token storage: localStorage when "Keep me signed in" is ticked, else this tab only. */
export const session = {
  get() {
    try {
      return localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY);
    } catch {
      return null;
    }
  },
  set(token, remember = true) {
    this.clear();
    try {
      (remember ? localStorage : sessionStorage).setItem(TOKEN_KEY, token);
    } catch {
      /* storage blocked: the user simply has to sign in again next visit */
    }
  },
  clear() {
    try {
      localStorage.removeItem(TOKEN_KEY);
      sessionStorage.removeItem(TOKEN_KEY);
    } catch {
      /* ignore */
    }
  },
};

let unauthorizedHandler = null;
/** AuthProvider registers one callback that runs when a signed-in request gets a 401. */
export const onUnauthorized = (handler) => {
  unauthorizedHandler = handler;
};

async function request(path, { method = 'GET', body } = {}) {
  const token = session.get();
  const headers = {};
  if (body) headers['Content-Type'] = 'application/json';
  if (token) headers.Authorization = `Bearer ${token}`;

  const response = await fetch(`${BASE_URL}${path}`, {
    method,
    cache: 'no-store',
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });

  if (response.status === 204) return null;

  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    const isCredentialCheck = path.startsWith('/auth/login') || path.startsWith('/auth/register');
    if (response.status === 401 && token && !isCredentialCheck && unauthorizedHandler) {
      unauthorizedHandler();
    }
    const error = new Error(readableError(payload));
    error.status = response.status;
    throw error;
  }
  if (payload === null) {
    // A 2xx without a JSON body means something other than the API answered,
    // e.g. the dev server's HTML fallback served while the API was down.
    throw new Error('The API did not return JSON. Is the backend running on port 8001?');
  }
  return payload;
}

export const api = {
  get: (path) => request(path),
  post: (path, body) => request(path, { method: 'POST', body }),
  patch: (path, body) => request(path, { method: 'PATCH', body }),
  del: (path) => request(path, { method: 'DELETE' }),
};
