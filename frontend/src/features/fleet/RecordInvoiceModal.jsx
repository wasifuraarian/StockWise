// Record a supplier invoice; the server checks it against the order and received goods
// - Mehedi Hasan Somoy (MVC: View)
import { useEffect, useState } from 'react';
import { Button, Field, Input, Modal, Select, money, useFeedback } from '../../shared/components/ui';
import { api } from '../../services/client';
import { todayISO } from './InvoiceStatus';

const linesFor = (order) =>
  order.items.map((item) => {
    const room = Math.max(item.received - item.already_invoiced, 0);
    return {
      product_id: item.product_id,
      include: room > 0,
      quantity: String(room || item.received || item.ordered),
      unit_price: Number(item.unit_price).toFixed(2),
    };
  });

export default function RecordInvoiceModal({ onClose, onSaved }) {
  const [orders, setOrders] = useState([]);
  const [orderId, setOrderId] = useState('');
  const [number, setNumber] = useState('');
  const [date, setDate] = useState(todayISO());
  const [notes, setNotes] = useState('');
  const [lines, setLines] = useState([]);
  const [saving, setSaving] = useState(false);
  const { setError, setNotice } = useFeedback();

  useEffect(() => {
    api.get('/fleet/invoices/purchase-orders').then(setOrders).catch((err) => setError(err.message));
  }, [setError]);

  const order = orders.find((o) => String(o.id) === orderId);

  const choose = (id) => {
    setOrderId(id);
    const picked = orders.find((o) => String(o.id) === id);
    setLines(picked ? linesFor(picked) : []);
  };
  const edit = (productId, patch) =>
    setLines((current) => current.map((line) => (line.product_id === productId ? { ...line, ...patch } : line)));

  const chosen = lines.filter((line) => line.include && Number(line.quantity) > 0);
  const total = chosen.reduce((sum, line) => sum + Number(line.quantity) * Number(line.unit_price || 0), 0);

  const save = async (event) => {
    event.preventDefault();
    if (!order) return setError('Choose the purchase order this invoice is for.');
    if (!number.trim()) return setError("Enter the supplier's invoice number.");
    if (chosen.length === 0) return setError('Include at least one product.');
    setSaving(true);
    try {
      const invoice = await api.post('/fleet/invoices', {
        purchase_order_id: order.id,
        supplier_invoice_number: number.trim(),
        invoice_date: date,
        notes: notes.trim() || null,
        items: chosen.map((line) => ({
          product_id: line.product_id,
          quantity: Number(line.quantity),
          unit_price: Number(line.unit_price || 0).toFixed(2),
        })),
      });
      setNotice(
        invoice.status === 'APPROVED'
          ? `${invoice.invoice_number} matches the order and was approved.`
          : `${invoice.invoice_number} recorded. ${invoice.flagged_lines} line(s) do not match, so it waits for the owner's review.`
      );
      onSaved(invoice);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      title="Record supplier invoice"
      onClose={onClose}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button onClick={save} disabled={saving}>{saving ? 'Checking…' : 'Record & check'}</Button>
        </>
      }
    >
      <form onSubmit={save} className="form-grid">
        <Field label="Purchase order">
          <Select required value={orderId} onChange={(event) => choose(event.target.value)}>
            <option value="">Choose…</option>
            {orders.map((o) => (
              <option key={o.id} value={o.id}>{o.po_number} · {o.supplier_name} · {o.status.replace('_', ' ').toLowerCase()}</option>
            ))}
          </Select>
        </Field>
        <Field label="Supplier's invoice number">
          <Input required maxLength={60} value={number} onChange={(event) => setNumber(event.target.value)} />
        </Field>
        <Field label="Invoice date">
          <Input required type="date" max={todayISO()} value={date} onChange={(event) => setDate(event.target.value)} />
        </Field>
        <Field label="Notes (optional)">
          <Input maxLength={2000} value={notes} onChange={(event) => setNotes(event.target.value)} />
        </Field>
      </form>

      {order && (
        <>
          <p className="muted" style={{ margin: '14px 0 6px' }}>
            Enter the quantities and prices exactly as printed on the supplier's bill. They are compared with the order
            and with what the warehouse received.
          </p>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr><th /><th>Product</th><th className="align-right">Ordered</th><th className="align-right">Received</th><th className="align-right">Invoiced before</th><th>Qty on bill</th><th>Price on bill</th></tr>
              </thead>
              <tbody>
                {order.items.map((item) => {
                  const line = lines.find((l) => l.product_id === item.product_id);
                  if (!line) return null;
                  return (
                    <tr key={item.product_id}>
                      <td><input type="checkbox" checked={line.include} onChange={(event) => edit(item.product_id, { include: event.target.checked })} /></td>
                      <td>{item.product_name}<div className="cell-sub">{item.sku} · order price {money(item.unit_price)}</div></td>
                      <td className="align-right">{item.ordered}</td>
                      <td className="align-right">{item.received}</td>
                      <td className="align-right">{item.already_invoiced}</td>
                      <td><Input type="number" min="1" max="1000000" style={{ width: 90 }} disabled={!line.include} value={line.quantity} onChange={(event) => edit(item.product_id, { quantity: event.target.value })} /></td>
                      <td><Input type="number" min="0" step="0.01" style={{ width: 110 }} disabled={!line.include} value={line.unit_price} onChange={(event) => edit(item.product_id, { unit_price: event.target.value })} /></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p style={{ textAlign: 'right', margin: '10px 0 0' }}>Invoice total <strong>{money(total)}</strong></p>
        </>
      )}
    </Modal>
  );
}
