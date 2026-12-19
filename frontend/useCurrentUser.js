import { useEffect, useState } from 'react';
import { getToken, readCurrentUser, swApi } from './swApi';

// Cache the answer per sign-in token so switching accounts never reuses an old role.
let cachedUser = null;
let cachedForToken = '';

/**
 * Returns { user, role, ready } for the signed-in account.
 * Uses the `user` prop when the app passes one that has a role, otherwise asks the
 * server (GET /sales/me) - so the pages never depend on a localStorage key that nothing sets.
 */
export function useCurrentUser(propUser) {
  const token = getToken();
  const usable = propUser && propUser.role ? propUser : null;
  const cached = cachedUser && cachedForToken === token ? cachedUser : null;
  const [user, setUser] = useState(usable || cached || null);

  useEffect(() => {
    if (usable) {
      setUser(usable);
      return undefined;
    }
    if (cachedUser && cachedForToken === getToken()) {
      setUser(cachedUser);
      return undefined;
    }
    let active = true;
    swApi
      .get('/sales/me')
      .then((me) => {
        cachedUser = me;
        cachedForToken = getToken();
        if (active) setUser(me);
      })
      .catch(() => {
        if (active) setUser(readCurrentUser() || {});
      });
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [propUser?.role, token]);

  const safe = user || {};
  return { user: safe, role: String(safe.role || '').toUpperCase(), ready: user !== null };
}
