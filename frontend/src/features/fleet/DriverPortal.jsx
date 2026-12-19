// The signed-in driver's own page: profile, delivery plan and status updates (MVC: View).
import { useCallback, useEffect, useState } from 'react';
import { Card, EmptyState } from '../../shared/components/ui';
import { api } from '../../services/client';
import DriverProfile from './DriverProfile';
import DriverSchedule from './DriverSchedule';

export default function DriverPortal() {
  const [profile, setProfile] = useState(null);
  const [problem, setProblem] = useState('');

  const load = useCallback(async () => {
    try {
      setProfile(await api.get('/fleet/shipments/my-profile'));
      setProblem('');
    } catch (err) {
      setProfile(null);
      setProblem(err.message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (!profile) {
    return (
      <Card title="My profile">
        <EmptyState title={problem || 'Loading…'} />
      </Card>
    );
  }

  return (
    <>
      <DriverProfile profile={profile} />
      <DriverSchedule mine onChanged={load} />
    </>
  );
}
