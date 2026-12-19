import { useCallback, useEffect, useMemo, useState } from 'react';
import { api } from '../../services/client';
import {
  Badge,
  Button,
  Card,
  Chips,
  EmptyState,
  Field,
  Input,
  Modal,
  SearchBox,
  Select,
  Skeleton,
  useConfirm,
  useFeedback,
} from '../../shared/components/ui';
import './alerts.css';

const EMPTY_FORM = {
  id: null,
  product_id: '',
  location_id: '',
  batch_number: '',
  quantity: '',
  expiry_date: '',
  received_on: '',
};

const dateLabel = (value) => (value ? new Date(`${value}T00:00:00`).toLocaleDateString() : '—');

function ExpiryBadge({ batch }) {
  if (batch.status === 'EXPIRED') return <Badge tone="danger">Expired {Math.abs(batch.days_to_expiry)} d ago</Badge>;
  if (batch.status === 'EXPIRING')
    return <Badge tone="warn">{batch.days_to_expiry === 0 ? 'Expires today' : `${batch.days_to_expiry} d left`}</Badge>;
  if (batch.status === 'EMPTY') return <Badge tone="neutral">Empty</Badge>;
  return <Badge tone="ok">{batch.days_to_expiry} d left</Badge>;
}

/** Batches of expiry-tracked products, each with its own expiry date. */
export default function BatchesPanel({ canEdit, onChanged }) {
  const { setError, setNotice } = useFeedback();
  const confirm = useConfirm();
  const [batches, setBatches] = useState(null);
  const [locations, setLocations] = useState([]);
  const [tracked, setTracked] = useState([]);
  const [locationId, setLocationId] = useState('');
  const [status, setStatus] = useState('');
  const [search, setSearch] = useState('');
  const [form, setForm] = useState(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try {
      const [list, places, products] = await Promise.all([
        api.get('/alerts/batches'),
        api.get('/stock/locations'),
        api.get('/products?expiry=tracked'),
      ]);
      setBatches(list);
      setLocations(places);
      setTracked(products);
    } catch (error) {
      setError(error.message);
      setBatches([]);
    }
  }, [setError]);

  useEffect(() => {
    load();
  }, [load]);

  const counts = useMemo(() => {
    const list = (batches || []).filter((batch) => !locationId || String(batch.location_id) === locationId);
    return {
      all: list.length,
      EXPIRING: list.filter((batch) => batch.status === 'EXPIRING').length,
      EXPIRED: list.filter((batch) => batch.status === 'EXPIRED').length,
      OK: list.filter((batch) => batch.status === 'OK').length,
    };
  }, [batches, locationId]);

  const visible = useMemo(() => {
    const needle = search.trim().toLowerCase();
    return (batches || []).filter(
      (batch) =>
        (!locationId || String(batch.location_id) === locationId) &&
        (!status || batch.status === status) &&
        (!needle || `${batch.product_name} ${batch.product_sku} ${batch.batch_number}`.toLowerCase().includes(needle))
    );
  }, [batches, locationId, status, search]);

  const openAdd = () =>
    setForm({
      ...EMPTY_FORM,
      location_id: String((locations.find((place) => place.is_primary) || locations[0] || {}).id || ''),
    });

  const openEdit = (batch) =>
    setForm({
      id: batch.id,
      product_id: String(batch.product_id),
      location_id: String(batch.location_id),
      batch_number: batch.batch_number,
      quantity: String(batch.quantity),
      expiry_date: batch.expiry_date,
      received_on: batch.received_on || '',
    });

  const save = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      if (form.id) {
        await api.patch(`/alerts/batches/${form.id}`, {
          batch_number: form.batch_number,
          quantity: Number(form.quantity),
          expiry_date: form.expiry_date,
          received_on: form.received_on || null,
        });
      } else {
        await api.post('/alerts/batches', {
          product_id: Number(form.product_id),
          location_id: Number(form.location_id),
          batch_number: form.batch_number,
          quantity: Number(form.quantity),
          expiry_date: form.expiry_date,
          received_on: form.received_on || null,
        });
      }
      setNotice(form.id ? 'Batch updated.' : 'Batch added.');
      setForm(null);
      await load();
      onChanged?.();
    } catch (error) {
      setError(error.message);
    } finally {
      setSaving(false);
    }
  };

  const remove = async (batch) => {
    if (!(await confirm(`Delete batch ${batch.batch_number} of ${batch.product_name}?`))) return;
    try {
      await api.del(`/alerts/batches/${batch.id}`);
      setNotice('Batch deleted.');
      await load();
      onChanged?.();
    } catch (error) {
      setError(error.message);
    }
  };

  const setField = (key) => (event) => setForm({ ...form, [key]: event.target.value });

  return (
    <Card
      title="Batches and expiry dates"
      actions={
        canEdit && (
          <Button onClick={openAdd} disabled={tracked.length === 0}>
            Add batch
          </Button>
        )
      }
    >
      <p className="alert-panel-intro">
        Record each delivered batch with its own expiry date. A product that has batches is checked batch by batch;
        without batches, the single expiry date on the product is used. Stock is assumed to be sold earliest-expiry
        first, so an alert counts only the units still on hand.
      </p>
      <div className="alert-panel-bar">
        <Select value={locationId} onChange={(event) => setLocationId(event.target.value)} aria-label="Location">
          <option value="">All locations</option>
          {locations.map((place) => (
            <option key={place.id} value={place.id}>
              {place.name}
            </option>
          ))}
        </Select>
        <SearchBox value={search} onChange={setSearch} />
      </div>
      <Chips
        value={status}
        onChange={setStatus}
        options={[
          { value: '', label: 'All', count: counts.all },
          { value: 'EXPIRING', label: 'Expiring soon', count: counts.EXPIRING },
          { value: 'EXPIRED', label: 'Expired', count: counts.EXPIRED },
          { value: 'OK', label: 'OK', count: counts.OK },
        ]}
      />
      {batches === null ? (
        <Skeleton rows={4} />
      ) : tracked.length === 0 ? (
        <EmptyState
          title="No products track expiry yet"
          description="Turn on expiry tracking for a product in the Product Catalogue, then add its batches here."
        />
      ) : visible.length === 0 ? (
        <EmptyState title="No batches to show" description="Add a batch to start watching its expiry date." />
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Product</th>
                <th>Location</th>
                <th>Batch</th>
                <th className="align-right">Quantity</th>
                <th>Expiry date</th>
                <th>Status</th>
                {canEdit && <th className="align-right">Actions</th>}
              </tr>
            </thead>
            <tbody>
              {visible.map((batch) => (
                <tr key={batch.id}>
                  <td>
                    <div className="cell-title">{batch.product_name}</div>
                    <div className="cell-sub">{batch.product_sku}</div>
                  </td>
                  <td>{batch.location_name}</td>
                  <td className="mono">{batch.batch_number}</td>
                  <td className="align-right mono">
                    {batch.quantity} {batch.unit_symbol || ''}
                  </td>
                  <td>{dateLabel(batch.expiry_date)}</td>
                  <td>
                    <ExpiryBadge batch={batch} />
                  </td>
                  {canEdit && (
                    <td className="align-right">
                      <div className="row-actions">
                        <Button variant="secondary" onClick={() => openEdit(batch)}>
                          Edit
                        </Button>
                        <Button variant="ghost" onClick={() => remove(batch)}>
                          Delete
                        </Button>
                      </div>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {!canEdit && (
        <p className="alert-panel-note">Only an Owner, Warehouse Manager or Shop Manager can record batches.</p>
      )}

      {form && (
        <Modal title={form.id ? 'Edit batch' : 'Add batch'} onClose={() => setForm(null)}>
          <form onSubmit={save} className="form-stack">
            <div className="form-grid">
              <Field label="Product">
                <Select required disabled={!!form.id} value={form.product_id} onChange={setField('product_id')}>
                  <option value="">Choose a product</option>
                  {tracked.map((product) => (
                    <option key={product.id} value={product.id}>
                      {product.name} ({product.sku})
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Location">
                <Select required disabled={!!form.id} value={form.location_id} onChange={setField('location_id')}>
                  {locations.map((place) => (
                    <option key={place.id} value={place.id}>
                      {place.name}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Batch number">
                <Input required maxLength={40} value={form.batch_number} onChange={setField('batch_number')} />
              </Field>
              <Field label="Quantity">
                <Input required type="number" min="0" step="1" value={form.quantity} onChange={setField('quantity')} />
              </Field>
              <Field label="Expiry date">
                <Input required type="date" value={form.expiry_date} onChange={setField('expiry_date')} />
              </Field>
              <Field label="Received on (optional)">
                <Input type="date" value={form.received_on} onChange={setField('received_on')} />
              </Field>
            </div>
            <div className="form-actions">
              <Button variant="secondary" onClick={() => setForm(null)}>
                Cancel
              </Button>
              <Button type="submit" disabled={saving}>
                {saving ? 'Saving…' : 'Save batch'}
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </Card>
  );
}
