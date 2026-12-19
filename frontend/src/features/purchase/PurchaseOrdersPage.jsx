import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Badge,
  Button,
  Card,
  Chips,
  EmptyState,
  Field,
  Input,
  Modal,
  PageHeader,
  SearchBox,
  Select,
  Skeleton,
  Stat,
  Textarea,
  Th,
  formatDate,
  money,
  useConfirm,
  useFeedback,
  useSort,
} from '../../shared/components/ui';
import { api } from '../../services/client';

// Feature 12 - Purchase Orders & Goods Receiving.
// Draft -> Sent -> Partially received -> Received (a draft or sent order can be cancelled).

const FLOW = ['DRAFT', 'SENT', 'PARTIALLY_RECEIVED', 'RECEIVED'];

const LABEL = {
  DRAFT: 'Draft',
  SENT: 'Sent',
  PARTIALLY_RECEIVED: 'Partially received',
  RECEIVED: 'Received',
  CANCELLED: 'Cancelled',
};

const TONE = {
  DRAFT: 'neutral',
  SENT: 'info',
  PARTIALLY_RECEIVED: 'warn',
  RECEIVED: 'ok',
  CANCELLED: 'danger',
};

const day = (value) => (value ? formatDate(value.length === 10 ? `${value}T00:00:00` : value) : '—');

const todayIso = () => new Date().toISOString().slice(0, 10);

const isOverdue = (order) =>
  ['SENT', 'PARTIALLY_RECEIVED'].includes(order.status) &&
  order.expected_date &&
  order.expected_date < todayIso();

const blankLine = { product_id: '', quantity: '1', unit_price: '' };
const blankForm = { id: null, supplier_id: '', location_id: '', expected_date: '', notes: '', items: [{ ...blankLine }] };

export default function PurchaseOrdersPage({ params }) {
  const [orders, setOrders] = useState([]);
  const [options, setOptions] = useState({ suppliers: [], warehouses: [], products: [] });
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('');
  const [query, setQuery] = useState('');
  const [detail, setDetail] = useState(null);
  const [form, setForm] = useState(null); // create / edit dialog
  const [receiving, setReceiving] = useState(null); // goods receiving dialog
  const [saving, setSaving] = useState(false);
  const sorter = useSort({ key: 'created_at', dir: 'desc' });
  const { setError, setNotice } = useFeedback();
  const confirm = useConfirm();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [list, formOptions] = await Promise.all([
        api.get('/purchase-orders?limit=500'),
        api.get('/purchase-orders/options'),
      ]);
      setOrders(list);
      setOptions(formOptions);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (params?.orderId) {
      api.get(`/purchase-orders/${params.orderId}`).then(setDetail).catch((err) => setError(err.message));
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const productById = useMemo(() => new Map(options.products.map((p) => [p.id, p])), [options.products]);
  const supplierById = useMemo(() => new Map(options.suppliers.map((s) => [s.id, s])), [options.suppliers]);

  const counts = useMemo(() => {
    const out = {};
    orders.forEach((order) => {
      out[order.status] = (out[order.status] || 0) + 1;
    });
    return out;
  }, [orders]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return orders.filter(
      (order) =>
        (!statusFilter || order.status === statusFilter) &&
        (!needle || `${order.po_number} ${order.supplier_name}`.toLowerCase().includes(needle))
    );
  }, [orders, statusFilter, query]);

  /** Put a fresh copy of one order into the list and the open detail dialog. */
  const replaceOrder = (updated) => {
    setOrders((current) => {
      const exists = current.some((order) => order.id === updated.id);
      return exists ? current.map((order) => (order.id === updated.id ? updated : order)) : [updated, ...current];
    });
    setDetail((current) => (current && current.id === updated.id ? updated : current));
  };

  const openDetail = async (order) => {
    setDetail(order);
    try {
      setDetail(await api.get(`/purchase-orders/${order.id}`));
    } catch (err) {
      setError(err.message);
    }
  };

  /* ----------------------------------------------------------- order form */
  const priceFor = (supplierId, productId) => {
    const link = supplierById.get(Number(supplierId))?.products.find((p) => p.product_id === Number(productId));
    if (link && link.supplier_price != null) return String(link.supplier_price);
    const product = productById.get(Number(productId));
    return product ? String(product.cost_price) : '';
  };

  const openCreate = () => setForm({ ...blankForm, items: [{ ...blankLine }] });

  const openEdit = (order) => {
    setForm({
      id: order.id,
      supplier_id: String(order.supplier_id),
      location_id: String(order.location_id),
      expected_date: order.expected_date || '',
      notes: order.notes || '',
      items: order.items.map((item) => ({
        product_id: String(item.product_id),
        quantity: String(item.quantity),
        unit_price: String(item.unit_price),
      })),
    });
  };

  const setLine = (index, patch) =>
    setForm((current) => ({
      ...current,
      items: current.items.map((line, i) => (i === index ? { ...line, ...patch } : line)),
    }));

  const changeSupplier = (supplierId) =>
    setForm((current) => ({
      ...current,
      supplier_id: supplierId,
      // Prices follow the chosen supplier's price list.
      items: current.items.map((line) =>
        line.product_id ? { ...line, unit_price: priceFor(supplierId, line.product_id) } : line
      ),
    }));

  const formTotal = form
    ? form.items.reduce((sum, line) => sum + (Number(line.quantity) || 0) * (Number(line.unit_price) || 0), 0)
    : 0;

  const submitForm = async (event) => {
    event.preventDefault();
    const ids = form.items.map((line) => line.product_id);
    if (new Set(ids).size !== ids.length) {
      setError('The same product appears more than once.');
      return;
    }
    const body = {
      supplier_id: Number(form.supplier_id),
      location_id: form.location_id ? Number(form.location_id) : null,
      expected_date: form.expected_date || null,
      notes: form.notes.trim() || null,
      items: form.items.map((line) => ({
        product_id: Number(line.product_id),
        quantity: Number(line.quantity),
        unit_price: line.unit_price === '' ? null : Number(line.unit_price),
      })),
    };
    setSaving(true);
    try {
      const saved = form.id
        ? await api.patch(`/purchase-orders/${form.id}`, body)
        : await api.post('/purchase-orders', body);
      replaceOrder(saved);
      setForm(null);
      setDetail(saved);
      setNotice(form.id ? `${saved.po_number} updated.` : `${saved.po_number} saved as a draft.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  /* ------------------------------------------------------------- workflow */
  const act = async (order, path, success) => {
    try {
      const updated = await api.post(`/purchase-orders/${order.id}/${path}`, {});
      replaceOrder(updated);
      setNotice(success(updated));
    } catch (err) {
      setError(err.message);
    }
  };

  const sendOrder = async (order) => {
    if (!(await confirm(`Send ${order.po_number} to ${order.supplier_name}? It can no longer be edited.`, 'Send'))) return;
    act(order, 'send', (u) => `${u.po_number} sent to ${u.supplier_name}.`);
  };

  const cancelOrder = async (order) => {
    if (!(await confirm(`Cancel ${order.po_number}?`, 'Cancel order'))) return;
    act(order, 'cancel', (u) => `${u.po_number} cancelled.`);
  };

  const deleteOrder = async (order) => {
    if (!(await confirm(`Delete ${order.po_number}?`))) return;
    try {
      await api.del(`/purchase-orders/${order.id}`);
      setOrders((current) => current.filter((item) => item.id !== order.id));
      setDetail(null);
      setNotice(`${order.po_number} deleted.`);
    } catch (err) {
      setError(err.message);
    }
  };

  /* ------------------------------------------------------- goods receiving */
  const openReceive = (order) =>
    setReceiving({
      order,
      delivery_note: '',
      notes: '',
      quantities: Object.fromEntries(order.items.map((item) => [item.id, String(item.remaining_quantity)])),
    });

  const submitReceive = async (event) => {
    event.preventDefault();
    const items = receiving.order.items
      .map((item) => ({ item_id: item.id, quantity: Number(receiving.quantities[item.id]) || 0 }))
      .filter((entry) => entry.quantity > 0);
    if (items.length === 0) {
      setError('Enter the quantity that arrived for at least one product.');
      return;
    }
    setSaving(true);
    try {
      const updated = await api.post(`/purchase-orders/${receiving.order.id}/receive`, {
        items,
        delivery_note: receiving.delivery_note.trim() || null,
        notes: receiving.notes.trim() || null,
      });
      replaceOrder(updated);
      setReceiving(null);
      setNotice(
        updated.status === 'RECEIVED'
          ? `${updated.po_number} fully received - stock updated.`
          : `Delivery recorded for ${updated.po_number} - stock updated.`
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  /* ---------------------------------------------------------------- render */
  const supplierProducts = form ? supplierById.get(Number(form.supplier_id))?.products || [] : [];
  const supplierProductIds = new Set(supplierProducts.map((p) => p.product_id));

  return (
    <>
      <PageHeader title="Purchase Orders" actions={<Button onClick={openCreate}>+ New purchase order</Button>} />

      <div className="stat-grid">
        {FLOW.map((status) => (
          <Stat
            key={status}
            label={LABEL[status]}
            tone={status === 'RECEIVED' ? 'ok' : status === 'PARTIALLY_RECEIVED' ? 'warn' : ''}
            value={counts[status] || 0}
            active={statusFilter === status}
            onClick={() => setStatusFilter(statusFilter === status ? '' : status)}
          />
        ))}
      </div>

      <Card>
        <div className="toolbar">
          <Chips
            value={statusFilter}
            onChange={setStatusFilter}
            options={[
              { value: '', label: 'All', count: orders.length },
              ...[...FLOW, 'CANCELLED'].map((status) => ({
                value: status,
                label: LABEL[status],
                count: counts[status] || 0,
              })),
            ]}
          />
          <SearchBox value={query} onChange={setQuery} />
        </div>

        {loading ? (
          <Skeleton rows={4} />
        ) : filtered.length === 0 ? (
          <EmptyState
            title="No purchase orders"
            description={orders.length === 0 ? 'Create the first order to a supplier.' : 'Nothing matches this filter.'}
          />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <Th sorter={sorter} k="po_number">Order</Th>
                  <Th sorter={sorter} k="supplier_name">Supplier</Th>
                  <Th sorter={sorter} k="location_name">Warehouse</Th>
                  <Th sorter={sorter} k="expected_date">Expected</Th>
                  <th className="align-right">Received</th>
                  <Th sorter={sorter} k="total_amount" className="align-right">Total</Th>
                  <Th sorter={sorter} k="status">Status</Th>
                  <th className="align-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {sorter.apply(filtered).map((order) => (
                  <tr key={order.id} className="is-clickable" onClick={() => openDetail(order)}>
                    <td className="mono">{order.po_number}</td>
                    <td>{order.supplier_name}</td>
                    <td className="muted">{order.location_name}</td>
                    <td>
                      {day(order.expected_date)} {isOverdue(order) && <Badge tone="danger">Overdue</Badge>}
                    </td>
                    <td className="align-right mono">
                      {order.total_received_quantity} / {order.total_quantity}
                    </td>
                    <td className="align-right mono">{money(order.total_amount)}</td>
                    <td>
                      <Badge tone={TONE[order.status] || 'neutral'}>{LABEL[order.status] || order.status}</Badge>
                    </td>
                    <td className="align-right">
                      <div className="row-actions" onClick={(event) => event.stopPropagation()}>
                        <Button variant="ghost" onClick={() => openDetail(order)}>
                          Open
                        </Button>
                        {['SENT', 'PARTIALLY_RECEIVED'].includes(order.status) && (
                          <Button variant="secondary" onClick={() => openReceive(order)}>
                            Receive
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* ------------------------------------------------------------ detail */}
      {detail && (
        <Modal title={`${detail.po_number} · ${detail.supplier_name}`} onClose={() => setDetail(null)}>
          <div className="detail-head">
            <Badge tone={TONE[detail.status] || 'neutral'}>{LABEL[detail.status] || detail.status}</Badge>
            <span className="muted mono">
              {detail.total_received_quantity} / {detail.total_quantity} units received
            </span>
            <span className="mono">{money(detail.total_amount)}</span>
          </div>

          {detail.status !== 'CANCELLED' && (
            <ol className="steps">
              {FLOW.map((step, index) => {
                const at = FLOW.indexOf(detail.status);
                return (
                  <li key={step} className={index < at ? 'is-done' : index === at ? 'is-current' : ''}>
                    <span>{index < at ? '✓' : index + 1}</span>
                    {LABEL[step]}
                  </li>
                );
              })}
            </ol>
          )}

          <div className="form-grid">
            <div>
              <span className="field-label">Deliver to</span>
              <div>{detail.location_name}</div>
            </div>
            <div>
              <span className="field-label">Expected delivery</span>
              <div>{day(detail.expected_date)}</div>
            </div>
            <div>
              <span className="field-label">Payment terms</span>
              <div>{detail.payment_terms || '—'}</div>
            </div>
            <div>
              <span className="field-label">Created by</span>
              <div>
                {detail.created_by || '—'} <span className="muted">· {day(detail.created_at)}</span>
              </div>
            </div>
            {detail.sent_at && (
              <div>
                <span className="field-label">Sent</span>
                <div>
                  {detail.sent_by || '—'} <span className="muted">· {day(detail.sent_at)}</span>
                </div>
              </div>
            )}
            {detail.received_at && (
              <div>
                <span className="field-label">Fully received</span>
                <div>{day(detail.received_at)}</div>
              </div>
            )}
          </div>

          {detail.notes && <p className="detail-note">{detail.notes}</p>}

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Product</th>
                  <th className="align-right">Ordered</th>
                  <th className="align-right">Received</th>
                  <th className="align-right">Remaining</th>
                  <th className="align-right">Unit price</th>
                  <th className="align-right">Total</th>
                </tr>
              </thead>
              <tbody>
                {detail.items.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <div className="cell-title">{item.product_name}</div>
                      <div className="cell-sub">{item.sku}</div>
                    </td>
                    <td className="align-right mono">
                      {item.quantity} {item.unit_symbol || ''}
                    </td>
                    <td className="align-right mono">{item.received_quantity}</td>
                    <td className="align-right mono">{item.remaining_quantity}</td>
                    <td className="align-right mono">{money(item.unit_price)}</td>
                    <td className="align-right mono">{money(item.line_total)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {detail.receipts.length > 0 && (
            <>
              <span className="field-label" style={{ display: 'block', marginTop: 16 }}>
                Deliveries received
              </span>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Receipt</th>
                      <th>Date</th>
                      <th>Delivery note</th>
                      <th>Items</th>
                      <th className="align-right">Units</th>
                      <th>Timing</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.receipts.map((receipt) => (
                      <tr key={receipt.id}>
                        <td className="mono">{receipt.receipt_number}</td>
                        <td>
                          {day(receipt.received_at)}
                          <div className="cell-sub">{receipt.received_by || ''}</div>
                        </td>
                        <td className="muted">{receipt.delivery_note || '—'}</td>
                        <td className="muted">
                          {receipt.items.map((line) => `${line.product_name} × ${line.quantity}`).join(', ')}
                        </td>
                        <td className="align-right mono">{receipt.total_quantity}</td>
                        <td>
                          <Badge tone={receipt.on_time ? 'ok' : 'warn'}>{receipt.on_time ? 'On time' : 'Late'}</Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}

          <div className="status-actions">
            <span className="field-label">Actions</span>
            <div className="row-actions">
              {detail.status === 'DRAFT' && (
                <>
                  <Button variant="secondary" onClick={() => openEdit(detail)}>
                    Edit
                  </Button>
                  <Button onClick={() => sendOrder(detail)}>Send to supplier</Button>
                </>
              )}
              {['SENT', 'PARTIALLY_RECEIVED'].includes(detail.status) && (
                <Button onClick={() => openReceive(detail)}>Receive goods</Button>
              )}
              {['DRAFT', 'SENT'].includes(detail.status) && (
                <Button variant="danger" onClick={() => cancelOrder(detail)}>
                  Cancel order
                </Button>
              )}
              {['DRAFT', 'CANCELLED'].includes(detail.status) && (
                <Button variant="danger" onClick={() => deleteOrder(detail)}>
                  Delete
                </Button>
              )}
              {detail.status === 'RECEIVED' && <span className="muted">This order is complete.</span>}
            </div>
          </div>
        </Modal>
      )}

      {/* ------------------------------------------------------- create / edit */}
      {form && (
        <Modal title={form.id ? 'Edit purchase order' : 'New purchase order'} onClose={() => setForm(null)}>
          <form onSubmit={submitForm} className="form-stack">
            <div className="form-grid">
              <Field label="Supplier">
                <Select required value={form.supplier_id} onChange={(event) => changeSupplier(event.target.value)}>
                  <option value="">Select supplier…</option>
                  {options.suppliers.map((supplier) => (
                    <option key={supplier.id} value={supplier.id}>
                      {supplier.name}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Deliver to warehouse">
                <Select value={form.location_id} onChange={(event) => setForm({ ...form, location_id: event.target.value })}>
                  <option value="">Main warehouse (default)</option>
                  {options.warehouses.map((warehouse) => (
                    <option key={warehouse.id} value={warehouse.id}>
                      {warehouse.name}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label="Expected delivery date">
                <Input
                  type="date"
                  value={form.expected_date}
                  onChange={(event) => setForm({ ...form, expected_date: event.target.value })}
                />
              </Field>
            </div>

            <Field label="Notes">
              <Textarea rows={2} value={form.notes} onChange={(event) => setForm({ ...form, notes: event.target.value })} />
            </Field>

            <div className="item-editor">
              <span className="field-label">Products</span>
              {form.items.map((line, index) => (
                <div className="inline-form" key={index}>
                  <Select
                    required
                    value={line.product_id}
                    onChange={(event) =>
                      setLine(index, {
                        product_id: event.target.value,
                        unit_price: priceFor(form.supplier_id, event.target.value),
                      })
                    }
                  >
                    <option value="">Select product…</option>
                    {supplierProducts.length > 0 && (
                      <optgroup label="Supplied by this supplier">
                        {options.products
                          .filter((product) => supplierProductIds.has(product.id))
                          .map((product) => (
                            <option key={product.id} value={product.id}>
                              {product.name} ({product.sku})
                            </option>
                          ))}
                      </optgroup>
                    )}
                    <optgroup label={supplierProducts.length > 0 ? 'Other products' : 'All products'}>
                      {options.products
                        .filter((product) => !supplierProductIds.has(product.id))
                        .map((product) => (
                          <option key={product.id} value={product.id}>
                            {product.name} ({product.sku})
                          </option>
                        ))}
                    </optgroup>
                  </Select>
                  <Input
                    required
                    type="number"
                    min="1"
                    step="1"
                    style={{ maxWidth: 90 }}
                    title="Quantity"
                    placeholder="Qty"
                    value={line.quantity}
                    onChange={(event) => setLine(index, { quantity: event.target.value })}
                  />
                  <Input
                    required
                    type="number"
                    min="0"
                    step="0.01"
                    style={{ maxWidth: 120 }}
                    title="Unit price"
                    placeholder="Unit price"
                    value={line.unit_price}
                    onChange={(event) => setLine(index, { unit_price: event.target.value })}
                  />
                  <span className="mono" style={{ minWidth: 90, textAlign: 'right' }}>
                    {money((Number(line.quantity) || 0) * (Number(line.unit_price) || 0))}
                  </span>
                  <Button
                    variant="ghost"
                    disabled={form.items.length === 1}
                    onClick={() => setForm({ ...form, items: form.items.filter((_, i) => i !== index) })}
                  >
                    ✕
                  </Button>
                </div>
              ))}
              <Button variant="secondary" onClick={() => setForm({ ...form, items: [...form.items, { ...blankLine }] })}>
                + Add product
              </Button>
            </div>

            <div className="detail-head">
              <span className="field-label">Order total</span>
              <strong className="mono">{money(formTotal)}</strong>
            </div>

            <div className="form-actions">
              <Button variant="ghost" onClick={() => setForm(null)}>
                Close
              </Button>
              <Button type="submit" disabled={saving}>
                {saving ? 'Saving…' : form.id ? 'Save changes' : 'Save as draft'}
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {/* ---------------------------------------------------- goods receiving */}
      {receiving && (
        <Modal
          title={`Receive goods · ${receiving.order.po_number}`}
          onClose={() => setReceiving(null)}
        >
          <form onSubmit={submitReceive} className="form-stack">
            <p className="muted">
              Enter the quantity that arrived in this delivery from {receiving.order.supplier_name}. It is added to
              stock at {receiving.order.location_name}.
            </p>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Product</th>
                    <th className="align-right">Ordered</th>
                    <th className="align-right">Already received</th>
                    <th className="align-right">Receiving now</th>
                  </tr>
                </thead>
                <tbody>
                  {receiving.order.items.map((item) => (
                    <tr key={item.id}>
                      <td>
                        <div className="cell-title">{item.product_name}</div>
                        <div className="cell-sub">{item.sku}</div>
                      </td>
                      <td className="align-right mono">{item.quantity}</td>
                      <td className="align-right mono">{item.received_quantity}</td>
                      <td className="align-right">
                        <Input
                          type="number"
                          min="0"
                          max={item.remaining_quantity}
                          step="1"
                          style={{ maxWidth: 100, marginLeft: 'auto' }}
                          disabled={item.remaining_quantity === 0}
                          value={receiving.quantities[item.id] ?? ''}
                          onChange={(event) =>
                            setReceiving({
                              ...receiving,
                              quantities: { ...receiving.quantities, [item.id]: event.target.value },
                            })
                          }
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="form-grid">
              <Field label="Supplier delivery note / challan no.">
                <Input
                  maxLength={120}
                  value={receiving.delivery_note}
                  onChange={(event) => setReceiving({ ...receiving, delivery_note: event.target.value })}
                />
              </Field>
              <Field label="Notes">
                <Input
                  maxLength={1000}
                  value={receiving.notes}
                  onChange={(event) => setReceiving({ ...receiving, notes: event.target.value })}
                />
              </Field>
            </div>
            <div className="form-actions">
              <Button variant="ghost" onClick={() => setReceiving(null)}>
                Close
              </Button>
              <Button type="submit" disabled={saving}>
                {saving ? 'Saving…' : 'Record delivery'}
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}