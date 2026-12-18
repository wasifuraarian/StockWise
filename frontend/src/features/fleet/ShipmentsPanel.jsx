// Shipment Tracking & Delivery Planning - Mehedi Hasan Somoy (MVC: View)
import { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Card, EmptyState, Field, Input, Select, formatDate, useFeedback } from '../../shared/components/ui';
import { api } from '../../services/client';

const blank = { origin: '', destination: '', weight_kg: '' };

export default function ShipmentsPanel({ vehicles, onChanged }) {
  const [shipments, setShipments] = useState([]);
  const [form, setForm] = useState(blank);
  const [plans, setPlans] = useState({});
  const [day, setDay] = useState('');
  const { setError, setNotice } = useFeedback();

  const load = useCallback(async () => {
    try {
      setShipments(await api.get('/fleet/shipments'));
    } catch (err) {
      setError(err.message);
    }
  }, [setError]);

  useEffect(() => {
    load();
  }, [load]);

  const run = async (action, message) => {
    setError('');
    try {
      await action();
      setNotice(message);
      await load();
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    }
  };

  const create = async (event) => {
    event.preventDefault();
    const payload = { ...form, weight_kg: Number(form.weight_kg) };
    if (await run(() => api.post('/fleet/shipments', payload), 'Shipment created')) setForm(blank);
  };

  const plan = (id) =>
    run(
      () => api.patch(`/fleet/shipments/${id}/plan`, {
        vehicle_id: Number(plans[id]?.vehicle_id),
        delivery_date: plans[id]?.delivery_date,
      }),
      'Delivery planned'
    );

  const advance = async (id) => {
    if (await run(() => api.patch(`/fleet/shipments/${id}/advance`), 'Status updated')) onChanged();
  };

  const setPlan = (id, key, value) =>
    setPlans((current) => ({ ...current, [id]: { ...current[id], [key]: value } }));

  // Picking a date turns the list into that day's driver schedule.
  const visible = day
    ? shipments
        .filter((s) => s.delivery_date === day)
        .sort((a, b) => (a.driver_name || '').localeCompare(b.driver_name || ''))
    : shipments;

  return (
    <Card title="Shipments & delivery planning">
      <form onSubmit={create} className="form-stack">
        {[['origin', 'From'], ['destination', 'To'], ['weight_kg', 'Weight (kg)']].map(([key, label]) => (
          <Field key={key} label={label}>
            <Input
              required
              type={key === 'weight_kg' ? 'number' : 'text'}
              min="1"
              value={form[key]}
              onChange={(event) => setForm({ ...form, [key]: event.target.value })}
            />
          </Field>
        ))}
        <Button type="submit">Create shipment</Button>
      </form>

      <Field label="Driver schedule for date">
        <Input type="date" value={day} onChange={(event) => setDay(event.target.value)} />
      </Field>

      {visible.length === 0 ? (
        <EmptyState title="No shipments" />
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr><th>Shipment</th><th>Plan</th><th>Timeline</th><th /></tr>
            </thead>
            <tbody>
              {visible.map((s) => (
                <tr key={s.id}>
                  <td>
                    <strong className="mono">{s.shipment_number}</strong>
                    <div className="cell-sub">{s.origin} → {s.destination} · {s.weight_kg} kg</div>
                  </td>
                  <td>
                    {s.delivery_date && (
                      <div>{formatDate(s.delivery_date)} · {s.plate_number} · {s.driver_name}</div>
                    )}
                    {s.status === 'PACKED' && (
                      <div className="row-actions">
                        <Select value={plans[s.id]?.vehicle_id || ''} onChange={(e) => setPlan(s.id, 'vehicle_id', e.target.value)}>
                          <option value="">Vehicle</option>
                          {vehicles.map((v) => (
                            <option key={v.id} value={v.id}>{v.plate_number} ({v.capacity_kg} kg)</option>
                          ))}
                        </Select>
                        <Input type="date" value={plans[s.id]?.delivery_date || ''} onChange={(e) => setPlan(s.id, 'delivery_date', e.target.value)} />
                        <Button variant="ghost" disabled={!plans[s.id]?.vehicle_id || !plans[s.id]?.delivery_date} onClick={() => plan(s.id)}>
                          Plan
                        </Button>
                      </div>
                    )}
                  </td>
                  <td>
                    <Badge tone={s.status === 'DELIVERED' ? 'ok' : 'info'}>{s.status.replace('_', ' ')}</Badge>
                    {s.events.map((e) => (
                      <div key={e.status} className="cell-sub">
                        {e.status.replace('_', ' ')} · {new Date(e.created_at).toLocaleString()}
                      </div>
                    ))}
                  </td>
                  <td className="align-right">
                    {s.status !== 'DELIVERED' && (
                      <Button onClick={() => advance(s.id)}>Next status</Button>
                    )}
                    {s.status === 'PACKED' && (
                      <Button variant="danger" onClick={() => run(() => api.del(`/fleet/shipments/${s.id}`), 'Shipment deleted')}>
                        Delete
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
