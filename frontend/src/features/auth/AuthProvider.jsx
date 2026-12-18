import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api, onUnauthorized, session } from '../../services/client';
import { useFeedback } from '../../shared/components/ui';

const AuthContext = createContext(null);

/**
 * Holds the signed-in user for the whole app.
 * status: 'checking' (verifying a saved token) | 'anonymous' | 'authenticated'
 */
export function AuthProvider({ children }) {
  const { setNotice, setError } = useFeedback();
  const [state, setState] = useState({ status: session.get() ? 'checking' : 'anonymous', user: null });

  const signedOut = useCallback(() => {
    session.clear();
    setState({ status: 'anonymous', user: null });
  }, []);

  // Resume a saved session on page load.
  useEffect(() => {
    if (!session.get()) return undefined;
    let active = true;
    api
      .get('/auth/me')
      .then((user) => active && setState({ status: 'authenticated', user }))
      .catch((error) => {
        if (!active) return;
        if (error.status === 401) session.clear();
        setState({ status: 'anonymous', user: null });
      });
    return () => {
      active = false;
    };
  }, []);

  // Any request that comes back 401 while signed in ends the session.
  useEffect(() => {
    onUnauthorized(() => {
      signedOut();
      setError('Your session has expired. Please sign in again.');
    });
    return () => onUnauthorized(null);
  }, [signedOut, setError]);

  const finish = useCallback((data, remember) => {
    session.set(data.access_token, remember);
    setState({ status: 'authenticated', user: data.user });
    return data.user;
  }, []);

  const value = useMemo(
    () => ({
      ...state,
      async login({ email, password, remember, loginAs }) {
        const user = finish(
          await api.post('/auth/login', { email, password, login_as: loginAs }),
          remember
        );
        setNotice(`Welcome back, ${user.full_name.split(' ')[0]}.`);
      },
      async register({ fullName, email, password, remember }) {
        const user = finish(
          await api.post('/auth/register', { full_name: fullName, email, password }),
          remember
        );
        setNotice(`Account created. Welcome to StockWise, ${user.full_name.split(' ')[0]}.`);
      },
      logout() {
        signedOut();
        setNotice('You have been signed out.');
      },
    }),
    [state, finish, signedOut, setNotice]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
