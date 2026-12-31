// Send damaged or expired goods back to a supplier - Mehedi Hasan Somoy (MVC: View)
import { useEffect, useState } from 'react';
import { Button, Field, Input, Modal, Select, formatDate, money, useFeedback } from '../../shared/components/ui';
import { api } from '../../services/client';

export default function NewReturnModal({ onClose, onSaved }) {
  const [lookups, setLookups] = useState({ suppliers: [], locations: [] });
  const [supplierId, setSupplierId] = useState('');
  const [locationId, setLocationId] = useState('');
  const [reason, setReason] = useState('DAMAGED');
  const [notes, setNotes] = useState('');
  const [products, setProducts] = useState([]);
  const [lines, setLines] = useState([]); // { product_id, quantity, batch_id }
  const [pick, setPick] = useState('');
  const [saving, setSaving] = useState(false);
  const { setError, setNotice } = useFeedback();

  useEffect(() => {
    api
      .get('/fleet/supplier-returns/lookups')
      .then((data) => {
        setLookups(data);
        const primary = data.locations.find((l) => l.kind === 'WAREHOUSE') || data.locations[0];
        if (primary) setLocationId(String(primary.id));
      })
      .catch((err) => setError(err.message));
  }, [setError]);

  useEffect(() => {
    setLines([]);
    setProducts([]);
    if (!supplierId || !locationId) return;
    api
      .get(`/fleet/supplier-returns/products?supplier_id=${supplierId}&location_id=${locationId}`)
      .then(setProducts)
      .catch((err) => setError(err.message));
  }, [supplierId, locationId, setError]);

  const productOf = (id) => products.find((p) => p.product_id === id);
  const addable = products.filter((p) => p.available > 0 && !lines.some((l) => l.product_id === p.product_id));
  const edit = (id, patch) => setLines((current) => current.map((l) => (l.product_id === id ? { ...l, ...patch } : l)));
  const batchesFor = (product) => product.batches.filter((b) => reason !== 'EXPIRED' || b.expired);

  const total = lines.reduce((sum, l) => sum + Number(l.quantity || 0) * Number(productOf(l.product_id)?.unit_price || 0), 0);

  const changeReason = (value) => {
    setReason(value);
    setLines((current) => current.map((l) => ({ ...l, batch_id: '' })));
  };

  const add = (id) => {
    if (!id) return;
    setLines((current) => [...current, { product_id: Number(id), quantity: '1', batch_id: '' }]);
    setPick('');
  };

  const save = async () => {
    if (!supplierId) return setError('Choose the supplier.');
    if (lines.length === 0) return setError('Add at least one product to return.');
    for (const line of lines) {
      const product = productOf(line.product_id);
      const qty = Number(line.quantity);
      const room = line.batch_id ? product.batches.find((b) => String(b.id) === String(line.batch_id))?.quantity : product.available;
      if (!Number.isInteger(qty) || qty < 1) return setError(`Enter a whole quantity for ${product.product_name}.`);
      if (qty > room) return setError(`Only ${room} of ${product.product_name} can be returned${line.batch_id ? ' from that batch' : ' from this location'}.`);
    }
    setSaving(true);
    try {
      const record = await api.post('/fleet/supplier-returns', {
        supplier_id: Number(supplierId),
        location_id: Number(locationId),
        reason,
        notes: notes.trim() || null,
        items: lines.map((l) => ({ product_id: l.product_id, quantity: Number(l.quantity), batch_id: l.batch_id ? Number(l.batch_id) : null })),
      });
      setNotice(`${record.return_number}: ${record.total_quantity} unit(s) returned, ${money(record.total_amount)} credited to ${record.supplier_name}.`);
      onSaved(record);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      title="Return goods to a supplier"
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button disabled={saving || lines.length === 0} onClick={save}>{saving ? 'Saving…' : `Return goods · ${money(total)}`}</Button>
        </>
      }
    >
      <div className="form-grid">
        <Field label="Supplier">
          <Select value={supplierId} onChange={(event) => setSupplierId(event.target.value)}>
            <option value="">Choose…</option>
            {lookups.suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </Select>
        </Field>
        <Field label="Take the stock from">
          <Select value={locationId} onChange={(event) => setLocationId(event.target.value)}>
            {lookups.locations.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
          </Select>
        </Field>
        <Field label="Reason">
          <Select value={reason} onChange={(event) => changeReason(event.target.value)}>
            <option value="DAMAGED">Damaged</option>
            <option value="EXPIRED">Expired</option>
          </Select>
        </Field>
        <Field label="Notes (optional)">
          <Input maxLength={2000} value={notes} onChange={(event) => setNotes(event.target.value)} />
        </Field>
      </div>

      {supplierId && (
        <div style={{ marginTop: 14 }}>
          <Field label="Add a product">
            <Select value={pick} onChange={(event) => add(event.target.value)} disabled={addable.length === 0}>
              <option value="">{products.length === 0 ? 'This supplier has no products here' : addable.length === 0 ? 'Nothing more to add' : 'Choose a product…'}</option>
              {addable.map((p) => <option key={p.product_id} value={p.product_id}>{p.product_name} · {p.available} in stock · {money(p.unit_price)} each</option>)}
            </Select>
          </Field>
          {products.length > 0 && products.every((p) => p.available === 0) && (
            <p className="muted">None of this supplier's products are in stock at this location.</p>
          )}
        </div>
      )}

      {lines.length > 0 && (
        <div className="table-wrap" style={{ marginTop: 12 }}>
          <table className="table">
            <thead><tr><th>Product</th><th>Quantity</th><th>Batch (optional)</th><th className="align-right">Credit</th><th /></tr></thead>
            <tbody>
              {lines.map((line) => {
                const product = productOf(line.product_id);
                const batches = batchesFor(product);
                return (
                  <tr key={line.product_id}>
                    <td>{product.product_name}<div className="cell-sub">{product.available} in stock · {money(product.unit_price)} each</div></td>
                    <td><Input type="number" min="1" style={{ width: 90 }} value={line.quantity} onChange={(event) => edit(line.product_id, { quantity: event.target.value })} /></td>
                    <td>
                      {batches.length === 0 ? (
                        <span className="muted">{reason === 'EXPIRED' && product.batches.length ? 'No expired batch' : '—'}</span>
                      ) : (
                        <Select value={line.batch_id} onChange={(event) => edit(line.product_id, { batch_id: event.target.value })}>
                          <option value="">No batch</option>
                          {batches.map((b) => <option key={b.id} value={b.id}>{b.batch_number} · {b.quantity} left · exp {formatDate(b.expiry_date)}</option>)}
                        </Select>
                      )}
                    </td>
                    <td className="align-right">{money(Number(line.quantity || 0) * Number(product.unit_price))}</td>
                    <td className="align-right"><Button variant="ghost" onClick={() => setLines((current) => current.filter((l) => l.product_id !== line.product_id))}>Remove</Button></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <p className="muted" style={{ marginBottom: 0 }}>
        The units are taken out of stock now, and their value is credited against what you owe this supplier.
      </p>
    </Modal>
  );
}
