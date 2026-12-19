import { useAuth } from '../auth/AuthProvider';

// Resolves the signed-in user for feature pages.
// Prefers a `user` prop passed by the parent, falling back to the AuthProvider context.
export function useCurrentUser(propUser) {
  const auth = useAuth();
  const user = propUser || auth?.user || null;
  const role = String(user?.role || '').toUpperCase();
  const ready = Boolean(user) || auth?.status === 'anonymous';
  return { user, role, ready };
}

export default useCurrentUser;
