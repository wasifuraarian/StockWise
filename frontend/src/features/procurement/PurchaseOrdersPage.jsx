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
  Stepper,
  Textarea,
  Th,
  formatDate,
  money,
  useConfirm,
  useFeedback,
  useSort,
} from '../../shared/components/ui';
import { api } from '../../services/client';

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
  CANCELLED: 'neutral',
};

const blankLine = { product_id: '', quantity: '1', unit_price: '' };
const blankForm = { supplier_id: '', location_id: '', expected_date: '', notes: '', items: [blankLine] };

export default function PurchaseOrdersPage() {
  const [orders, setOrders] = useState([]);
  const [suppliers, setSuppliers] = useState([]);
  const [products, setProducts] = useState([]);
  const [locations, setLocations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('');
  const [query, setQuery] = useState('');
  const sorter = useSort({ key: 'created_at', dir: 'desc' });
  const { setError, setNotice } = useFeedback();
  const confirm = useConfirm();

  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState(blankForm);
  const [supplierProducts, setSupplierProducts] = useState([]);
  const [saving, setSaving] = useState(false);

  const [detail, setDetail] = useState(null);
  const [newItem, setNewItem] = useState({ product_id: '', quantity: '1' });
  const [receiving, setReceiving] = useState(null); // { order, qty: {itemId: '5'}, note }

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [orderList, supplierList, productList, locationList] = await Promise.all([
        api.get('/purchase-orders?limit=300'),
        api.get('/catalog/suppliers'),
        api.get('/products'),
        api.get('/stock/locations').catch(() => []),
      ]);
      setOrders(orderList);
      setSuppliers(supplierList.filter((supplier) => supplier.is_active));
      setProducts(productList);
      setLocations(locationList);
      setError('');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const replaceOrder = (updated) => {
    setDetail(updated);
    setOrders((current) =>
      current.some((order) => order.id === updated.id)
        ? current.map((order) => (order.id === updated.id ? updated : order))
        : [updated, ...current]
    );
  };

  /* ------------------------------------------------------------ create */
  const productOptions = useMemo(
    () =>
      supplierProducts.length
        ? supplierProducts.map((link) => ({
            id: link.product_id,
            name: link.product_name,
            sku: link.product_code,
            price: link.supplier_price,
          }))
        : products.map((product) => ({
            id: product.id,
            name: product.name,
            sku: product.sku,
            price: product.cost_price,
          })),
    [supplierProducts, products]
  );

  const chooseSupplier = async (supplierId) => {
    setForm((current) => ({ ...current, supplier_id: supplierId, items: [blankLine] }));
    setSupplierProducts([]);
    if (!supplierId) return;
    try {
      const supplier = await api.get(`/catalog/suppliers/${supplierId}`);
      setSupplierProducts(supplier.products || []);
    } catch (err) {
      setError(err.message);
    }
  };

  const setLine = (index, patch) =>
    setForm((current) => ({
      ...current,
      items: current.items.map((line, position) => (position === index ? { ...line, ...patch } : line)),
    }));

  const pickProduct = (index, productId) => {
    const option = productOptions.find((item) => String(item.id) === String(productId));
    setLine(index, {
      product_id: productId,
      unit_price: option && option.price != null ? String(option.price) : '',
    });
  };

  const estimate = form.items.reduce(
    (sum, line) => sum + (Number(line.quantity) || 0) * (Number(line.unit_price) || 0),
    0
  );

  const openCreate = () => {
    setForm(blankForm);
    setSupplierProducts([]);
    setCreating(true);
  };

  const submitOrder = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError('');
    try {
      const order = await api.post('/purchase-orders', {
        supplier_id: Number(form.supplier_id),
        location_id: form.location_id ? Number(form.location_id) : null,
        expected_date: form.expected_date || null,
        notes: form.notes.trim() || null,
        items: form.items
          .filter((line) => line.product_id)
          .map((line) => ({
            product_id: Number(line.product_id),
            quantity: Number(line.quantity),
            unit_price: line.unit_price === '' ? null : Number(line.unit_price),
          })),
      });
      setNotice(`${order.po_number} saved as a draft.`);
      setCreating(false);
      replaceOrder(order);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  /* ---------------------------------------------------------- workflow */
  const openDetail = async (order) => {
    setDetail(order);
    setNewItem({ product_id: '', quantity: '1' });
    try {
      setDetail(await api.get(`/purchase-orders/${order.id}`));
    } catch (err) {
      setError(err.message);
    }
  };

  const act = async (order, action, message, label, done) => {
    if (message && !(await confirm(message, label))) return;
    setError('');
    try {
      replaceOrder(await api.post(`/purchase-orders/${order.id}/${action}`, {}));
      setNotice(done);
    } catch (err) {
      setError(err.message);
    }
  };

  const deleteOrder = async (order) => {
    if (!(await confirm(`Delete ${order.po_number}?`))) return;
    setError('');
    try {
      await api.del(`/purchase-orders/${order.id}`);
      if (detail?.id === order.id) setDetail(null);
      setOrders((current) => current.filter((item) => item.id !== order.id));
      setNotice(`${order.po_number} deleted.`);
    } catch (err) {
      setError(err.message);
    }
  };

  const addItem = async (event) => {
    event.preventDefault();
    setError('');
    try {
      replaceOrder(
        await api.post(`/purchase-orders/${detail.id}/items`, {
          product_id: Number(newItem.product_id),
          quantity: Number(newItem.quantity),
        })
      );
      setNewItem({ product_id: '', quantity: '1' });
    } catch (err) {
      setError(err.message);
    }
  };

  const removeItem = async (item) => {
    setError('');
    try {
      replaceOrder(await api.del(`/purchase-orders/${detail.id}/items/${item.id}`));
    } catch (err) {
      setError(err.message);
    }
  };

  /* --------------------------------------------------------- receiving */
  const openReceive = (order) =>
    setReceiving({
      order,
      note: '',
      qty: Object.fromEntries(
        order.items.filter((item) => item.remaining_quantity > 0).map((item) => [item.id, String(item.remaining_quantity)])
      ),
    });

  const submitReceive = async (event) => {
    event.preventDefault();
    const lines = Object.entries(receiving.qty)
      .map(([itemId, quantity]) => ({ item_id: Number(itemId), quantity: Number(quantity) }))
      .filter((line) => line.quantity > 0);
    if (!lines.length) {
      setError('Enter the quantity received for at least one item.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      const updated = await api.post(`/purchase-orders/${receiving.order.id}/receive`, {
        lines,
        note: receiving.note.trim() || null,
      });
      replaceOrder(updated);
      setReceiving(null);
      setNotice(
        updated.status === 'RECEIVED'
          ? `${updated.po_number} fully received. Stock updated.`
          : `Delivery recorded for ${updated.po_number}. Stock updated.`
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  /* ------------------------------------------------------------- lists */
  const needle = query.trim().toLowerCase();
  const filtered = orders.filter(
    (order) =>
      (!statusFilter || order.status === statusFilter) &&
      (!needle || `${order.po_number} ${order.supplier_name}`.toLowerCase().includes(needle))
  );

  const statusBadge = (order) => (
    <>
      <Badge tone={TONE[order.status] || 'neutral'}>{LABEL[order.status] || order.status}</Badge>
      {order.is_overdue && (
        <>
          {' '}
          <Badge tone="warn">Overdue</Badge>
        </>
      )}
    </>
  );

  return (
    <>
      <PageHeader title="Purchase Orders" actions={<Button onClick={openCreate}>+ New purchase order</Button>} />

      <div className="stat-grid">
        {FLOW.map((status) => (
          <Stat
            key={status}
            label={LABEL[status]}
            tone={status === 'RECEIVED' ? 'ok' : status === 'PARTIALLY_RECEIVED' ? 'warn' : ''}
            value={orders.filter((order) => order.status === status).length}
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
                count: orders.filter((order) => order.status === status).length,
              })),
            ]}
          />
          <SearchBox value={query} onChange={setQuery} />
        </div>

        {loading ? (
          <Skeleton rows={4} />
        ) : filtered.length === 0 ? (
          <EmptyState title="No purchase orders" />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <Th sorter={sorter} k="po_number">PO</Th>
                  <Th sorter={sorter} k="supplier_name">Supplier</Th>
                  <th className="align-right">Items</th>
                  <Th sorter={sorter} k="total_amount" className="align-right">Total</Th>
                  <th className="align-right">Received</th>
                  <Th sorter={sorter} k="expected_date">Expected</Th>
                  <Th sorter={sorter} k="status">Status</Th>
                  <th className="align-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {sorter.apply(filtered).map((order) => (
                  <tr key={order.id} className="is-clickable" onClick={() => openDetail(order)}>
                    <td className="mono">{order.po_number}</td>
                    <td>{order.supplier_name}</td>
                    <td className="align-right mono">{order.items.length}</td>
                    <td className="align-right mono">{money(order.total_amount)}</td>
                    <td className="align-right mono">
                      {order.received_total}/{order.total_quantity}
                    </td>
                    <td className="muted">{formatDate(order.expected_date)}</td>
                    <td>{statusBadge(order)}</td>
                    <td className="align-right">
                      <div className="row-actions" onClick={(event) => event.stopPropagation()}>
                        <Button variant="ghost" onClick={() => openDetail(order)}>
                          Open
                        </Button>
                        {['DRAFT', 'CANCELLED'].includes(order.status) && (
                          <Button variant="danger" onClick={() => deleteOrder(order)}>
                            Delete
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

      {/* ------------------------------------------------------ detail */}
      {detail && (
        <Modal title={`${detail.po_number} · ${detail.supplier_name}`} onClose={() => setDetail(null)}>
          <div className="detail-head">
            {statusBadge(detail)}
            <span className="muted mono">
              {detail.received_total}/{detail.total_quantity} units received · {money(detail.total_amount)}
            </span>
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

          <p className="muted">
            Ordered {formatDate(detail.order_date)} · Expected {formatDate(detail.expected_date)} · Deliver to{' '}
            {detail.location_name || 'Main warehouse'} · Created by {detail.created_by}
          </p>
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
                  {detail.status === 'DRAFT' && <th className="align-right"> </th>}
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
                    {detail.status === 'DRAFT' && (
                      <td className="align-right">
                        <Button variant="danger" onClick={() => removeItem(item)}>
                          Remove
                        </Button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {detail.status === 'DRAFT' && (
            <form onSubmit={addItem} className="inline-form">
              <Select
                required
                value={newItem.product_id}
                onChange={(event) => setNewItem({ ...newItem, product_id: event.target.value })}
              >
                <option value="">Add product…</option>
                {products
                  .filter((product) => !detail.items.some((item) => item.product_id === product.id))
                  .map((product) => (
                    <option key={product.id} value={product.id}>
                      {product.name} ({product.sku})
                    </option>
                  ))}
              </Select>
              <Stepper min={1} value={newItem.quantity} onChange={(quantity) => setNewItem({ ...newItem, quantity })} />
              <Button type="submit">Add</Button>
            </form>
          )}

          {detail.receipts.length > 0 && (
            <>
              <h3>Deliveries received</h3>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Receipt</th>
                      <th>Date</th>
                      <th>Received by</th>
                      <th>Items</th>
                    </tr>
                  </thead>
                  <tbody>
                    {detail.receipts.map((receipt) => (
                      <tr key={receipt.id}>
                        <td className="mono">{receipt.receipt_number}</td>
                        <td className="muted">{formatDate(receipt.created_at)}</td>
                        <td>{receipt.received_by}</td>
                        <td>
                          {receipt.items.map((line) => `${line.product_name} × ${line.quantity}`).join(', ')}
                          {receipt.note && <div className="cell-sub">{receipt.note}</div>}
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
                <Button
                  onClick={() =>
                    act(detail, 'send', `Send ${detail.po_number} to ${detail.supplier_name}?`, 'Send', `${detail.po_number} sent.`)
                  }
                >
                  Send to supplier
                </Button>
              )}
              {['SENT', 'PARTIALLY_RECEIVED'].includes(detail.status) && (
                <Button onClick={() => openReceive(detail)}>Receive goods</Button>
              )}
              {['DRAFT', 'SENT'].includes(detail.status) && detail.received_total === 0 && (
                <Button
                  variant="danger"
                  onClick={() => act(detail, 'cancel', `Cancel ${detail.po_number}?`, 'Cancel order', `${detail.po_number} cancelled.`)}
                >
                  Cancel order
                </Button>
              )}
              {['RECEIVED', 'CANCELLED'].includes(detail.status) && <span className="muted">This order is closed.</span>}
            </div>
          </div>
        </Modal>
      )}

      {/* ------------------------------------------------------ receive */}
      {receiving && (
        <Modal title={`Receive goods · ${receiving.order.po_number}`} onClose={() => setReceiving(null)}>
          <form onSubmit={submitReceive} className="form-stack">
            <p className="muted">
              Enter the quantity that arrived in this delivery. It is added to stock at{' '}
              {receiving.order.location_name || 'the main warehouse'}.
            </p>
            {receiving.order.items
              .filter((item) => item.remaining_quantity > 0)
              .map((item) => (
                <Field key={item.id} label={`${item.product_name} (remaining ${item.remaining_quantity})`}>
                  <Input
                    type="number"
                    min={0}
                    max={item.remaining_quantity}
                    value={receiving.qty[item.id] ?? ''}
                    onChange={(event) =>
                      setReceiving({ ...receiving, qty: { ...receiving.qty, [item.id]: event.target.value } })
                    }
                  />
                </Field>
              ))}
            <Field label="Note">
              <Input
                value={receiving.note}
                placeholder="Optional, e.g. 2 cartons damaged"
                onChange={(event) => setReceiving({ ...receiving, note: event.target.value })}
              />
            </Field>
            <div className="form-actions">
              <Button type="submit" disabled={saving}>
                {saving ? 'Saving…' : 'Confirm delivery'}
              </Button>
              <Button variant="ghost" onClick={() => setReceiving(null)}>
                Cancel
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {/* ------------------------------------------------------ create */}
      {creating && (
        <Modal title="New purchase order" onClose={() => setCreating(false)}>
          <form onSubmit={submitOrder} className="form-stack">
            <Field label="Supplier">
              <Select required value={form.supplier_id} onChange={(event) => chooseSupplier(event.target.value)}>
                <option value="">Select supplier…</option>
                {suppliers.map((supplier) => (
                  <option key={supplier.id} value={supplier.id}>
                    {supplier.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Deliver to">
              <Select value={form.location_id} onChange={(event) => setForm({ ...form, location_id: event.target.value })}>
                <option value="">Main warehouse</option>
                {locations
                  .filter((location) => !location.is_primary)
                  .map((location) => (
                    <option key={location.id} value={location.id}>
                      {location.name}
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
            <Field label="Notes">
              <Textarea rows={2} value={form.notes} onChange={(event) => setForm({ ...form, notes: event.target.value })} />
            </Field>

            <div className="item-editor">
              <span className="field-label">
                Items {form.supplier_id && supplierProducts.length === 0 ? '(supplier has no linked products, showing all)' : ''}
              </span>
              {form.items.map((line, index) => (
                <div className="inline-form" key={index}>
                  <Select
                    required
                    disabled={!form.supplier_id}
                    value={line.product_id}
                    onChange={(event) => pickProduct(index, event.target.value)}
                  >
                    <option value="">{form.supplier_id ? 'Select product…' : 'Choose a supplier first'}</option>
                    {productOptions.map((option) => (
                      <option key={option.id} value={option.id}>
                        {option.name}
                        {option.sku ? ` (${option.sku})` : ''}
                      </option>
                    ))}
                  </Select>
                  <Stepper min={1} value={line.quantity} onChange={(quantity) => setLine(index, { quantity })} />
                  <Input
                    type="number"
                    min={0}
                    step="0.01"
                    placeholder="Unit price"
                    value={line.unit_price}
                    onChange={(event) => setLine(index, { unit_price: event.target.value })}
                  />
                  {form.items.length > 1 && (
                    <Button
                      variant="ghost"
                      onClick={() => setForm({ ...form, items: form.items.filter((_, position) => position !== index) })}
                    >
                      ✕
                    </Button>
                  )}
                </div>
              ))}
              <Button variant="secondary" onClick={() => setForm({ ...form, items: [...form.items, blankLine] })}>
                + Add another item
              </Button>
            </div>

            <p className="muted mono">Estimated total: {money(estimate)}</p>

            <div className="form-actions">
              <Button type="submit" disabled={saving}>
                {saving ? 'Saving…' : 'Save as draft'}
              </Button>
              <Button variant="ghost" onClick={() => setCreating(false)}>
                Cancel
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}