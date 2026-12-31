// Shipment Tracking & Delivery Planning - Mehedi Hasan Somoy (MVC: View)
import { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Card, Chips, EmptyState, Field, Input, Select, formatDate, useFeedback } from '../../shared/components/ui';
import { api } from '../../services/client';
import DriverSchedule from './DriverSchedule';
import ReceiverNotifications from './ReceiverNotifications';

const blank = { source: 'WAREHOUSE', origin_location_id: '', purchase_order_id: '', destination_location_id: '', weight_kg: '' };
const STAGES = ['PACKED', 'DISPATCHED', 'IN_TRANSIT', 'DELIVERED'];

export default function ShipmentsPanel({ vehicles, drivers, onChanged }) {
  const [tab, setTab] = useState('shipments');
  const [shipments, setShipments] = useState([]);
  const [locations, setLocations] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [orders, setOrders] = useState([]);
  const [form, setForm] = useState(blank);
  const [plans, setPlans] = useState({});
  const { setError, setNotice } = useFeedback();

  const load = useCallback(async () => {
    try {
      const [shipmentList, locationList, notificationList, orderList] = await Promise.all([
        api.get('/fleet/shipments'),
        api.get('/fleet/shipments/locations'),
        api.get('/fleet/shipments/notifications'),
        api.get('/fleet/shipments/purchase-orders'),
      ]);
      setShipments(shipmentList);
      setLocations(locationList);
      setNotifications(notificationList);
      setOrders(orderList);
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

  const fromWarehouse = form.source === 'WAREHOUSE';
  const warehouses = locations.filter((location) => location.kind === 'WAREHOUSE');
  const shops = locations.filter((location) => location.kind === 'SHOP');
  const chosenOrder = orders.find((order) => String(order.id) === String(form.purchase_order_id));
  const setForm2 = (patch) => setForm({ ...form, ...patch });

  const create = async (event) => {
    event.preventDefault();
    const payload = fromWarehouse
      ? {
          origin_location_id: Number(form.origin_location_id),
          destination_location_id: Number(form.destination_location_id),
          weight_kg: Number(form.weight_kg),
        }
      : { purchase_order_id: Number(form.purchase_order_id), weight_kg: Number(form.weight_kg) };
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

  const unread = notifications.filter((item) => !item.is_read).length;

  return (
    <>
      <div style={{ marginBottom: 14 }}>
        <Chips
          value={tab}
          onChange={setTab}
          options={[
            { value: 'shipments', label: 'Shipments', count: shipments.length },
            { value: 'schedule', label: 'Driver schedule' },
            { value: 'notifications', label: 'Receiver notifications', count: unread },
          ]}
        />
      </div>

      {tab === 'schedule' && <DriverSchedule drivers={drivers} onChanged={load} />}
      {tab === 'notifications' && (
        <ReceiverNotifications locations={locations} notifications={notifications} onChanged={load} />
      )}

      {tab === 'shipments' && (
        <Card title="Shipments & delivery planning">
          <form onSubmit={create} className="shipment-create-grid">
            <Field label="Shipment type">
              <Select
                value={form.source}
                onChange={(event) => setForm({ ...blank, source: event.target.value })}
              >
                <option value="WAREHOUSE">Warehouse to shop</option>
                <option value="SUPPLIER">Supplier to warehouse (purchase order)</option>
              </Select>
            </Field>
            {fromWarehouse ? (
              <Field label="From (warehouse)">
                <Select required value={form.origin_location_id} onChange={(event) => setForm2({ origin_location_id: event.target.value })}>
                  <option value="">Choose…</option>
                  {warehouses.map((location) => (
                    <option key={location.id} value={location.id}>{location.name}</option>
                  ))}
                </Select>
              </Field>
            ) : (
              <Field label="Purchase order being delivered">
                <Select required value={form.purchase_order_id} onChange={(event) => setForm2({ purchase_order_id: event.target.value })}>
                  <option value="">{orders.length ? 'Choose…' : 'No sent order is waiting for goods'}</option>
                  {orders.map((order) => (
                    <option key={order.id} value={order.id}>{order.po_number} · {order.supplier_name} · {order.total_quantity} units</option>
                  ))}
                </Select>
              </Field>
            )}
            {fromWarehouse ? (
              <Field label="To (shop)">
                <Select required value={form.destination_location_id} onChange={(event) => setForm2({ destination_location_id: event.target.value })}>
                  <option value="">Choose…</option>
                  {shops.map((location) => (
                    <option key={location.id} value={location.id}>{location.name}</option>
                  ))}
                </Select>
              </Field>
            ) : (
              <Field label="Route">
                <Input readOnly value={chosenOrder ? `${chosenOrder.supplier_name} → ${chosenOrder.location_name}` : 'Choose a purchase order'} />
              </Field>
            )}
            <Field label="Weight (kg)">
              <Input required type="number" min="1" value={form.weight_kg} onChange={(event) => setForm2({ weight_kg: event.target.value })} />
            </Field>
            <Button type="submit">Create shipment</Button>
          </form>

          {shipments.length === 0 ? (
            <EmptyState title="No shipments" />
          ) : (
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr><th>Shipment</th><th>Plan</th><th>Timeline</th><th /></tr>
                </thead>
                <tbody>
                  {shipments.map((s) => {
                    const stageIdx = STAGES.indexOf(s.status);
                    return (
                      <tr key={s.id}>
                        <td>
                          <strong className="mono">{s.shipment_number}</strong>
                          <div className="route-track">
                            <span>{s.origin}</span>
                            <span className="route-line" aria-hidden="true" />
                            <span>{s.destination}</span>
                            <span className="mono muted">· {s.weight_kg} kg</span>
                            {s.po_number && <span className="mono muted">· order {s.po_number}</span>}
                          </div>
                        </td>
                        <td>
                          {s.delivery_date && (
                            <div className="cell-sub" style={{ marginBottom: 6 }}>
                              {formatDate(s.delivery_date)} · {s.plate_number} · {s.driver_name}
                            </div>
                          )}
                          {s.status === 'PACKED' && (
                            <div className="row-actions" style={{ justifyContent: 'flex-start' }}>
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
                          <div className="milestone-bar" aria-hidden="true">
                            {STAGES.map((st, idx) => (
                              <span
                                key={st}
                                className={`milestone-step ${idx < stageIdx ? 'is-on' : idx === stageIdx ? 'is-active' : ''}`}
                              />
                            ))}
                          </div>
                          {s.events.map((e) => (
                            <div key={e.status} className="cell-sub">
                              {e.status.replace('_', ' ')} · {new Date(e.created_at).toLocaleString()}
                            </div>
                          ))}
                        </td>
                        <td className="align-right">
                          <div className="row-actions">
                            {s.status !== 'DELIVERED' && (
                              <Button onClick={() => advance(s.id)}>Next status</Button>
                            )}
                            {s.status === 'PACKED' && (
                              <Button variant="danger" onClick={() => run(() => api.del(`/fleet/shipments/${s.id}`), 'Shipment deleted')}>
                                Delete
                              </Button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}
    </>
  );
}
