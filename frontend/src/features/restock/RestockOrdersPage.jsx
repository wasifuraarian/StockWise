import { useCallback, useEffect, useState } from 'react';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Field,
  Input,
  Modal,
  PageHeader,
  Select,
  Skeleton,
  Stat,
  Textarea,
  formatDate,
  Chips,
  SearchBox,
  Stepper,
  Th,
  useConfirm,
  useFeedback,
  useSort,
} from '../../shared/components/ui';
import { api } from '../../services/client';

const NEXT_STATUS = {
  PENDING: ['APPROVED', 'CANCELLED'],
  APPROVED: ['ORDERED', 'CANCELLED'],
  ORDERED: ['RECEIVED', 'CANCELLED'],
  RECEIVED: [],
  CANCELLED: [],
};

const EDITABLE = ['PENDING', 'APPROVED'];
const FLOW = ['PENDING', 'APPROVED', 'ORDERED', 'RECEIVED'];

const STATUS_TONE = {
  PENDING: 'warn',
  APPROVED: 'info',
  ORDERED: 'info',
  RECEIVED: 'ok',
  CANCELLED: 'neutral',
};

const blankOrder = { shop_name: '', requested_by: '', notes: '', items: [{ product_id: '', quantity: '1' }] };

export default function RestockOrdersPage({ params }) {
  const [orders, setOrders] = useState([]);
  const [products, setProducts] = useState([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const { setError, setNotice } = useFeedback();
  const confirm = useConfirm();
  const [creating, setCreating] = useState(params?.action === 'create');
  const [form, setForm] = useState(
    params?.productId
      ? { ...blankOrder, items: [{ product_id: String(params.productId), quantity: '1' }] }
      : blankOrder
  );
  const [query, setQuery] = useState('');
  const sorter = useSort({ key: 'created_at', dir: 'desc' });
  const [saving, setSaving] = useState(false);
  const [detail, setDetail] = useState(null);
  const [newItem, setNewItem] = useState({ product_id: '', quantity: '1' });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [orderList, productList] = await Promise.all([
        api.get('/restock-orders?limit=300'),
        api.get('/products'),
      ]);
      setOrders(orderList);
      setProducts(productList);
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

  useEffect(() => {
    if (params?.orderId) {
      api.get(`/restock-orders/${params.orderId}`).then(setDetail).catch((err) => setError(err.message));
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const openDetail = async (order) => {
    setDetail(order);
    setNewItem({ product_id: '', quantity: '1' });
    try {
      setDetail(await api.get(`/restock-orders/${order.id}`));
    } catch (err) {
      setError(err.message);
    }
  };

  const changeStatus = async (order, status) => {
    if (status === 'CANCELLED' && !(await confirm(`Cancel ${order.order_number}?`, 'Cancel order'))) return;
    if (status === 'RECEIVED' && !(await confirm('Receive this order and add its items to stock?', 'Receive'))) return;
    setError('');
    setNotice('');
    try {
      const updated = await api.patch(`/restock-orders/${order.id}/status`, { status });
      setDetail(updated);
      setOrders((current) => current.map((item) => (item.id === updated.id ? updated : item)));
      setNotice(
        status === 'RECEIVED'
          ? `${updated.order_number} received — item quantities were added to stock.`
          : `${updated.order_number} is now ${status.toLowerCase()}.`
      );
    } catch (err) {
      setError(err.message);
    }
  };

  const addItem = async (event) => {
    event.preventDefault();
    setError('');
    try {
      const updated = await api.post(`/restock-orders/${detail.id}/items`, {
        product_id: Number(newItem.product_id),
        quantity: Number(newItem.quantity),
      });
      setDetail(updated);
      setOrders((current) => current.map((item) => (item.id === updated.id ? updated : item)));
      setNewItem({ product_id: '', quantity: '1' });
      setNotice('Item added to the order.');
    } catch (err) {
      setError(err.message);
    }
  };

  const removeItem = async (item) => {
    setError('');
    try {
      const updated = await api.del(`/restock-orders/${detail.id}/items/${item.id}`);
      setDetail(updated);
      setOrders((current) => current.map((order) => (order.id === updated.id ? updated : order)));
      setNotice('Item removed.');
    } catch (err) {
      setError(err.message);
    }
  };

  const submitOrder = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError('');
    try {
      const items = form.items
        .filter((item) => item.product_id)
        .map((item) => ({ product_id: Number(item.product_id), quantity: Number(item.quantity) }));
      const order = await api.post('/restock-orders', {
        shop_name: form.shop_name.trim(),
        requested_by: form.requested_by.trim(),
        notes: form.notes.trim() || null,
        items,
      });
      setNotice(`${order.order_number} created for ${order.shop_name}.`);
      setCreating(false);
      setForm(blankOrder);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const deleteOrder = async (order) => {
    if (!(await confirm(`Delete ${order.order_number}?`))) return;
    setError('');
    try {
      await api.del(`/restock-orders/${order.id}`);
      if (detail?.id === order.id) setDetail(null);
      setNotice(`${order.order_number} deleted.`);
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const availableForOrder = (order) =>
    products.filter(
      (product) => !order.items.some((item) => item.product_id === product.id)
    );

  const needle = query.trim().toLowerCase();
  const filtered = orders.filter(
    (order) =>
      (!statusFilter || order.status === statusFilter) &&
      (!needle || `${order.order_number} ${order.shop_name} ${order.requested_by}`.toLowerCase().includes(needle))
  );

  return (
    <>
      <PageHeader
        title="Shop Restock Orders"
        actions={<Button onClick={() => setCreating(true)}>+ New restock order</Button>}
      />

      <div className="stat-grid">
        {FLOW.map((status) => (
          <Stat
            key={status}
            label={status.charAt(0) + status.slice(1).toLowerCase()}
            tone={STATUS_TONE[status] === 'ok' ? 'ok' : STATUS_TONE[status] === 'warn' ? 'warn' : ''}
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
              ...Object.keys(NEXT_STATUS).map((status) => ({
                value: status,
                label: status.charAt(0) + status.slice(1).toLowerCase(),
                count: orders.filter((order) => order.status === status).length,
              })),
            ]}
          />
          <SearchBox value={query} onChange={setQuery} />
        </div>

        {loading ? (
          <Skeleton rows={4} />
        ) : filtered.length === 0 ? (
          <EmptyState title="No restock orders" />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <Th sorter={sorter} k="order_number">Order</Th>
                  <Th sorter={sorter} k="shop_name">Shop</Th>
                  <Th sorter={sorter} k="requested_by">Requested by</Th>
                  <th className="align-right">Items</th>
                  <Th sorter={sorter} k="total_quantity" className="align-right">Qty</Th>
                  <Th sorter={sorter} k="status">Status</Th>
                  <Th sorter={sorter} k="created_at">Created</Th>
                  <th className="align-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {sorter.apply(filtered).map((order) => (
                  <tr key={order.id} className="is-clickable" onClick={() => openDetail(order)}>
                    <td className="mono">{order.order_number}</td>
                    <td>{order.shop_name}</td>
                    <td>{order.requested_by}</td>
                    <td className="align-right mono">{order.items.length}</td>
                    <td className="align-right mono">{order.total_quantity}</td>
                    <td>
                      <Badge tone={STATUS_TONE[order.status] || 'neutral'}>{order.status}</Badge>
                    </td>
                    <td className="muted">{formatDate(order.created_at)}</td>
                    <td className="align-right">
                      <div className="row-actions" onClick={(event) => event.stopPropagation()}>
                        <Button variant="ghost" onClick={() => openDetail(order)}>
                          Open
                        </Button>
                        {['PENDING', 'CANCELLED'].includes(order.status) && (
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

      {detail && (
        <Modal
          title={`${detail.order_number} · ${detail.shop_name}`}
          onClose={() => setDetail(null)}
        >
          <div className="detail-head">
            <Badge tone={STATUS_TONE[detail.status] || 'neutral'}>{detail.status}</Badge>
            <span className="muted mono">{detail.total_quantity} units</span>
          </div>

          {detail.status !== 'CANCELLED' && (
            <ol className="steps">
              {FLOW.map((step, index) => {
                const at = FLOW.indexOf(detail.status);
                return (
                  <li key={step} className={index < at ? 'is-done' : index === at ? 'is-current' : ''}>
                    <span>{index < at ? '✓' : index + 1}</span>
                    {step.charAt(0) + step.slice(1).toLowerCase()}
                  </li>
                );
              })}
            </ol>
          )}

          {detail.notes && <p className="detail-note">{detail.notes}</p>}

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Product</th>
                  <th className="align-right">Quantity</th>
                  <th>Note</th>
                  {EDITABLE.includes(detail.status) && <th className="align-right"> </th>}
                </tr>
              </thead>
              <tbody>
                {detail.items.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <div className="cell-title">{item.product_name}</div>
                      <div className="cell-sub">{item.sku}</div>
                    </td>
                    <td className="align-right mono">{item.quantity}</td>
                    <td className="muted">{item.note || '—'}</td>
                    {EDITABLE.includes(detail.status) && (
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

          {EDITABLE.includes(detail.status) && (
            <form onSubmit={addItem} className="inline-form">
              <Select
                required
                value={newItem.product_id}
                onChange={(event) => setNewItem({ ...newItem, product_id: event.target.value })}
              >
                <option value="">Add product…</option>
                {availableForOrder(detail).map((product) => (
                  <option key={product.id} value={product.id}>
                    {product.name} ({product.sku})
                  </option>
                ))}
              </Select>
              <Stepper min={1} value={newItem.quantity} onChange={(quantity) => setNewItem({ ...newItem, quantity })} />
              <Button type="submit">Add</Button>
            </form>
          )}

          <div className="status-actions">
            <span className="field-label">Move order to</span>
            <div className="row-actions">
              {NEXT_STATUS[detail.status]?.length ? (
                NEXT_STATUS[detail.status].map((status) => (
                  <Button
                    key={status}
                    variant={status === 'CANCELLED' ? 'danger' : 'secondary'}
                    onClick={() => changeStatus(detail, status)}
                  >
                    {status}
                  </Button>
                ))
              ) : (
                <span className="muted">This order is closed.</span>
              )}
            </div>
          </div>
        </Modal>
      )}

      {creating && (
        <Modal
          title="New restock order"
          onClose={() => setCreating(false)}
        >
          <form onSubmit={submitOrder} className="form-stack">
            <Field label="Shop / branch">
              <Input
                required
                value={form.shop_name}
                onChange={(event) => setForm({ ...form, shop_name: event.target.value })}
              />
            </Field>
            <Field label="Requested by">
              <Input
                required
                value={form.requested_by}
                onChange={(event) => setForm({ ...form, requested_by: event.target.value })}
              />
            </Field>
            <Field label="Notes">
              <Textarea
                rows={2}
                value={form.notes}
                onChange={(event) => setForm({ ...form, notes: event.target.value })}
              />
            </Field>

            <div className="item-editor">
              <span className="field-label">Items</span>
              {form.items.map((item, index) => (
                <div className="inline-form" key={index}>
                  <Select
                    required
                    value={item.product_id}
                    onChange={(event) => {
                      const items = [...form.items];
                      items[index] = { ...item, product_id: event.target.value };
                      setForm({ ...form, items });
                    }}
                  >
                    <option value="">Select product…</option>
                    {products.map((product) => (
                      <option key={product.id} value={product.id}>
                        {product.name} ({product.sku})
                      </option>
                    ))}
                  </Select>
                  <Stepper
                    min={1}
                    value={item.quantity}
                    onChange={(quantity) => {
                      const items = [...form.items];
                      items[index] = { ...item, quantity };
                      setForm({ ...form, items });
                    }}
                  />
                  {form.items.length > 1 && (
                    <Button
                      variant="ghost"
                      onClick={() =>
                        setForm({
                          ...form,
                          items: form.items.filter((_, position) => position !== index),
                        })
                      }
                    >
                      ✕
                    </Button>
                  )}
                </div>
              ))}
              <Button
                variant="secondary"
                onClick={() =>
                  setForm({ ...form, items: [...form.items, { product_id: '', quantity: '1' }] })
                }
              >
                + Add another item
              </Button>
            </div>

            <div className="form-actions">
              <Button type="submit" disabled={saving}>
                {saving ? 'Creating…' : 'Create order'}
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
