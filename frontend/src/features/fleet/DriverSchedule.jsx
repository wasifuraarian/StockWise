// Driver daily schedule + status updates - Mehedi Hasan Somoy (MVC: View)
// Used by managers (pick any driver) and, with `mine`, by a signed-in driver.
import { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Card, EmptyState, Field, Input, Select, useFeedback } from '../../shared/components/ui';
import { api } from '../../services/client';

export const NEXT_LABEL = { PACKED: 'Mark dispatched', DISPATCHED: 'Mark in transit', IN_TRANSIT: 'Mark delivered' };
const today = () => new Date().toLocaleDateString('en-CA'); // local YYYY-MM-DD

export default function DriverSchedule({ drivers = [], mine = false, onChanged }) {
  const [driverId, setDriverId] = useState('');
  const [day, setDay] = useState(today());
  const [stops, setStops] = useState([]);
  const { setError, setNotice } = useFeedback();

  useEffect(() => {
    if (!mine && !driverId && drivers.length) setDriverId(String(drivers[0].id));
  }, [drivers, driverId, mine]);

  const load = useCallback(async () => {
    if (!mine && !driverId) return;
    try {
      setStops(
        await api.get(
          mine
            ? `/fleet/shipments/my-schedule?day=${day}`
            : `/fleet/shipments/schedule?driver_id=${driverId}&day=${day}`
        )
      );
      setError('');
    } catch (err) {
      setStops([]);
      setError(err.message);
    }
  }, [mine, driverId, day, setError]);

  useEffect(() => {
    load();
  }, [load]);

  const advance = async (stop) => {
    try {
      await api.patch(`/fleet/shipments/${stop.id}/advance`);
      setNotice(`${stop.shipment_number} updated.`);
      await load();
      onChanged?.();
    } catch (err) {
      setError(err.message);
    }
  };

  const totalKg = stops.reduce((sum, stop) => sum + stop.weight_kg, 0);
  const vehicle = stops.find((stop) => stop.plate_number)?.plate_number;

  return (
    <Card title={mine ? 'My deliveries' : 'Driver daily schedule'}>
      <div className="toolbar">
        {!mine && (
          <Field label="Driver">
            <Select value={driverId} onChange={(event) => setDriverId(event.target.value)}>
              {drivers.map((driver) => (
                <option key={driver.id} value={driver.id}>{driver.full_name}</option>
              ))}
            </Select>
          </Field>
        )}
        <Field label="Date">
          <Input type="date" value={day} onChange={(event) => setDay(event.target.value || today())} />
        </Field>
      </div>

      {stops.length === 0 ? (
        <EmptyState title="No deliveries on this date" />
      ) : (
        <>
          <div className="schedule-summary-strip">
            <span>{stops.length} stop{stops.length > 1 ? 's' : ''}</span>
            <span>·</span>
            <span>{totalKg} kg total</span>
            {vehicle && (
              <>
                <span>·</span>
                <span className="plate-tag">{vehicle}</span>
              </>
            )}
          </div>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr><th>#</th><th>Shipment</th><th>Status</th><th /></tr>
              </thead>
              <tbody>
                {stops.map((stop, index) => (
                  <tr key={stop.id}>
                    <td className="mono muted">{String(index + 1).padStart(2, '0')}</td>
                    <td>
                      <strong className="mono">{stop.shipment_number}</strong>
                      <div className="route-track">
                        <span>{stop.origin}</span>
                        <span className="route-line" aria-hidden="true" />
                        <span>{stop.destination}</span>
                        <span className="mono muted">· {stop.weight_kg} kg</span>
                      </div>
                    </td>
                    <td>
                      <Badge tone={stop.status === 'DELIVERED' ? 'ok' : 'info'}>{stop.status.replace('_', ' ')}</Badge>
                    </td>
                    <td className="align-right">
                      {NEXT_LABEL[stop.status] && <Button onClick={() => advance(stop)}>{NEXT_LABEL[stop.status]}</Button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </Card>
  );
}
