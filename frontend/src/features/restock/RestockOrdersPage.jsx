import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { fmtDate, fmtDateTime, swApi } from '../features/shared/swApi';
import { useCurrentUser } from '../features/shared/useCurrentUser';
import '../features/shared/swFeatures.css';

const STATUSES = [
  'ALL',
  'PENDING',
  'APPROVED',
  'ORDERED',
  'DISPATCHED',
  'PARTIALLY_RECEIVED',
  'RECEIVED',
  'CANCELLED',
];

const STATUS_BADGE = {
  PENDING: 'swf-badge-warn',
  APPROVED: 'swf-badge-info',
  ORDERED: 'swf-badge-info',
  DISPATCHED: 'swf-badge-info',
  PARTIALLY_RECEIVED: 'swf-badge-warn',
  RECEIVED: 'swf-badge-ok',
  CANCELLED: 'swf-badge-muted',
};

export default function RestockOrdersPage({ user: propUser, params }) {
  const { role } = useCurrentUser(propUser);
  const canApprove = ['OWNER', 'WAREHOUSE_MANAGER'].includes(role);
  const canDispatch = ['OWNER', 'WAREHOUSE_MANAGER'].includes(role);
  const canReceive = ['OWNER', 'WAREHOUSE_MANAGER', 'SHOP_MANAGER'].includes(role);
  const canRequest = ['OWNER', 'WAREHOUSE_MANAGER', 'SHOP_MANAGER'].includes(role);

  const [orders, setOrders] = useState([]);
  const [locations, setLocations] = useState([]);
  const [products, setProducts] = useState([]);
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [locationFilter, setLocationFilter] = useState('');
  const [search, setSearch] = useState('');
  const [feedback, setFeedback] = useState(null);
  const [busy, setBusy] = useState(false);

  // Create modal
  const [showCreate, setShowCreate] = useState(false);
  const [newDestId, setNewDestId] = useState('');
  const [newSourceId, setNewSourceId] = useState('');
  const [newExpectedDate, setNewExpectedDate] = useState('');
  const [newNotes, setNewNotes] = useState('');
  const [newItems, setNewItems] = useState([{ product_id: '', quantity: 10, note: '' }]);

  const prefillAppliedRef = useRef(null);

  // Action modals: { mode: 'approve' | 'dispatch' | 'receive', order, qtys: { [itemId]: n }, ... }
  const [actionModal, setActionModal] = useState(null);

  const warehouses = useMemo(
    () => locations.filter((l) => l.kind === 'WAREHOUSE'),
    [locations]
  );

  const loadMeta = useCallback(async () => {
    try {
      const [locs, prods] = await Promise.all([
        swApi.get('/restock-orders/locations'),
        swApi.get('/sales/products').catch(() => swApi.get('/products')),
      ]);
      setLocations(locs || []);
      setProducts(Array.isArray(prods) ? prods : prods?.items || []);
    } catch (err) {
      setFeedback({ kind: 'bad', text: err.message });
    }
  }, []);

  const loadOrders = useCallback(async () => {
    try {
      const list = await swApi.get('/restock-orders', {
        status: statusFilter !== 'ALL' ? statusFilter : undefined,
        location_id: locationFilter || undefined,
        search: search.trim() || undefined,
        limit: 150,
      });
      setOrders(list || []);
    } catch (err) {
      setFeedback({ kind: 'bad', text: err.message });
    }
  }, [statusFilter, locationFilter, search]);

  useEffect(() => {
    loadMeta();
  }, [loadMeta]);

  useEffect(() => {
    const t = setTimeout(loadOrders, 150);
    return () => clearTimeout(t);
  }, [loadOrders]);

  // Accept one-click prefill from DemandForecastPage via onNavigate('restock', { prefillItems, locationId })
  useEffect(() => {
    if (!params?.prefillItems || !params.prefillItems.length) return;
    if (!locations.length) return;
    const key = JSON.stringify(params.prefillItems) + ':' + (params.locationId ?? '');
    if (prefillAppliedRef.current === key) return;
    prefillAppliedRef.current = key;
    setNewItems(
      params.prefillItems.map((it) => ({
        product_id: String(it.product_id),
        quantity: Number(it.quantity) || 1,
        note: it.note || 'From demand forecast',
      }))
    );
    if (params.locationId) {
      setNewDestId(String(params.locationId));
    } else {
      const firstShop = locations.find((l) => l.kind === 'SHOP') || locations[0];
      if (firstShop) setNewDestId(String(firstShop.id));
    }
    const firstWh = locations.find((l) => l.kind === 'WAREHOUSE');
    if (firstWh) setNewSourceId(String(firstWh.id));
    setNewNotes(params.notes || 'Suggested from Demand Forecast reorder analysis.');
    setShowCreate(true);
  }, [params, locations]);

  const handleOpenCreate = () => {
    const shop = locations.find((l) => l.kind === 'SHOP') || locations[0];
    const wh = locations.find((l) => l.kind === 'WAREHOUSE');
    setNewDestId(shop ? String(shop.id) : '');
    setNewSourceId(wh ? String(wh.id) : '');
    setNewExpectedDate('');
    setNewNotes('');
    setNewItems([{ product_id: products[0] ? String(products[0].id) : '', quantity: 10, note: '' }]);
    setShowCreate(true);
  };

  const handleCreateSubmit = async (e) => {
    e.preventDefault();
    const cleaned = newItems
      .filter((i) => i.product_id && Number(i.quantity) > 0)
      .map((i) => ({
        product_id: Number(i.product_id),
        quantity: Math.floor(Number(i.quantity)),
        note: i.note?.trim() || null,
      }));
    if (!cleaned.length) {
      setFeedback({ kind: 'warn', text: 'Add at least one valid product line.' });
      return;
    }
    if (new Set(cleaned.map((i) => i.product_id)).size !== cleaned.length) {
      setFeedback({ kind: 'warn', text: 'The same product appears on more than one line. Merge the quantities.' });
      return;
    }
    setBusy(true);
    try {
      const created = await swApi.post('/restock-orders', {
        location_id: newDestId ? Number(newDestId) : null,
        source_location_id: newSourceId ? Number(newSourceId) : null,
        expected_date: newExpectedDate || null,
        notes: newNotes.trim() || null,
        items: cleaned,
      });
      setShowCreate(false);
      setFeedback({ kind: 'ok', text: `Restock order ${created.order_number} created.` });
      await loadOrders();
    } catch (err) {
      setFeedback({ kind: 'bad', text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const openApprove = (order) => {
    const qtys = {};
    order.items.forEach((it) => {
      qtys[it.id] = it.approved_quantity ?? it.quantity;
    });
    setActionModal({
      mode: 'approve',
      order,
      qtys,
      sourceLocationId: order.source_location_id ? String(order.source_location_id) : (warehouses[0] ? String(warehouses[0].id) : ''),
      notes: '',
    });
  };

  const openDispatch = (order) => {
    const qtys = {};
    order.items.forEach((it) => {
      qtys[it.id] = it.remaining_to_dispatch;
    });
    const destLoc = locations.find((l) => l.id === order.location_id);
    const defaultSource = order.source_location_id
      ? String(order.source_location_id)
      : (warehouses.find((w) => w.id !== order.location_id) ? String(warehouses.find((w) => w.id !== order.location_id).id) : '');
    setActionModal({
      mode: 'dispatch',
      order,
      qtys,
      sourceLocationId: defaultSource,
      createShipment: Boolean(defaultSource && destLoc?.kind === 'SHOP' && !order.shipment_number),
      shipmentWeightKg: '',
      notes: '',
    });
  };

  const openReceive = (order) => {
    const qtys = {};
    order.items.forEach((it) => {
      qtys[it.id] = it.remaining_to_receive;
    });
    setActionModal({
      mode: 'receive',
      order,
      qtys,
      closeShort: false,
      notes: '',
    });
  };

  const handleActionSubmit = async (e) => {
    e.preventDefault();
    if (!actionModal) return;
    const { mode, order, qtys } = actionModal;
    if (mode === 'dispatch' && !actionModal.sourceLocationId) {
      setFeedback({ kind: 'warn', text: 'Choose the source warehouse to dispatch from.' });
      return;
    }
    const items = Object.entries(qtys).map(([itemId, qty]) => {
      const line = order.items.find((it) => it.id === Number(itemId));
      const cap = !line
        ? Infinity
        : mode === 'approve'
        ? line.quantity
        : mode === 'dispatch'
        ? line.remaining_to_dispatch
        : line.remaining_to_receive;
      return {
        item_id: Number(itemId),
        quantity: Math.min(cap, Math.max(0, Math.floor(Number(qty) || 0))),
      };
    });

    setBusy(true);
    try {
      let updated;
      if (mode === 'approve') {
        updated = await swApi.post(`/restock-orders/${order.id}/approve`, {
          items,
          source_location_id: actionModal.sourceLocationId ? Number(actionModal.sourceLocationId) : null,
          notes: actionModal.notes?.trim() || null,
        });
      } else if (mode === 'dispatch') {
        updated = await swApi.post(`/restock-orders/${order.id}/dispatch`, {
          items,
          source_location_id: actionModal.sourceLocationId ? Number(actionModal.sourceLocationId) : null,
          create_shipment: Boolean(actionModal.createShipment),
          shipment_weight_kg: actionModal.shipmentWeightKg ? Number(actionModal.shipmentWeightKg) : null,
          notes: actionModal.notes?.trim() || null,
        });
      } else {
        updated = await swApi.post(`/restock-orders/${order.id}/receive`, {
          items,
          close_short: Boolean(actionModal.closeShort),
          notes: actionModal.notes?.trim() || null,
        });
      }
      setActionModal(null);
      const shpNote = updated.shipment_number ? ` · Shipment ${updated.shipment_number} created` : '';
      setFeedback({ kind: 'ok', text: `${updated.order_number} is now ${updated.status.replace('_', ' ')}${shpNote}.` });
      await loadOrders();
    } catch (err) {
      setFeedback({ kind: 'bad', text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const handleSimpleStatus = async (order, status) => {
    setBusy(true);
    try {
      await swApi.patch(`/restock-orders/${order.id}/status`, { status });
      setFeedback({ kind: 'ok', text: `${order.order_number} moved to ${status}.` });
      await loadOrders();
    } catch (err) {
      setFeedback({ kind: 'bad', text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async (order) => {
    if (!window.confirm(`Delete ${order.order_number}?`)) return;
    setBusy(true);
    try {
      await swApi.del(`/restock-orders/${order.id}`);
      setFeedback({ kind: 'ok', text: `Deleted ${order.order_number}.` });
      await loadOrders();
    } catch (err) {
      setFeedback({ kind: 'bad', text: err.message });
    } finally {
      setBusy(false);
    }
  };

  const kpis = useMemo(() => ({
    pending: orders.filter((o) => o.status === 'PENDING').length,
    inFlight: orders.filter((o) => ['APPROVED', 'ORDERED', 'DISPATCHED', 'PARTIALLY_RECEIVED'].includes(o.status)).length,
    received: orders.filter((o) => o.status === 'RECEIVED').length,
  }), [orders]);

  return (
    <div className="swf-page">
      <div className="swf-header">
        <div>
          <h1>Shop Restock Orders</h1>
          <p className="swf-subtitle">
            Location-linked replenishment with partial approval, warehouse dispatch, optional shipments & incremental receiving.
          </p>
        </div>
        <button type="button" className="swf-btn swf-btn-primary" onClick={handleOpenCreate}>
          + New Restock Order
        </button>
      </div>

      {feedback && (
        <div className={`swf-banner swf-banner-${feedback.kind}`}>
          <span>{feedback.text}</span>
          <button type="button" className="swf-btn swf-btn-sm" onClick={() => setFeedback(null)}>Dismiss</button>
        </div>
      )}

      <div className="swf-kpis">
        <div className="swf-kpi">
          <div className="swf-kpi-label">Pending Approval</div>
          <div className="swf-kpi-val">{kpis.pending}</div>
        </div>
        <div className="swf-kpi">
          <div className="swf-kpi-label">In Progress / Transit</div>
          <div className="swf-kpi-val">{kpis.inFlight}</div>
        </div>
        <div className="swf-kpi">
          <div className="swf-kpi-label">Completed</div>
          <div className="swf-kpi-val">{kpis.received}</div>
        </div>
      </div>

      <div className="swf-card">
        <div className="swf-toolbar" style={{ marginBottom: 10 }}>
          <input
            type="search"
            className="swf-input"
            style={{ flex: 1, minWidth: 180 }}
            placeholder="Search order # or branch..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <select
            className="swf-select"
            value={locationFilter}
            onChange={(e) => setLocationFilter(e.target.value)}
          >
            <option value="">All destinations</option>
            {locations.map((loc) => (
              <option key={loc.id} value={loc.id}>{loc.name}</option>
            ))}
          </select>
        </div>
        <div className="swf-chips" style={{ marginBottom: 12 }}>
          {STATUSES.map((st) => (
            <button
              key={st}
              type="button"
              className={`swf-chip ${statusFilter === st ? 'active' : ''}`}
              onClick={() => setStatusFilter(st)}
            >
              {st.replace('_', ' ')}
            </button>
          ))}
        </div>

        {orders.length === 0 ? (
          <div className="swf-empty">No restock orders match your filters.</div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {orders.map((order) => (
              <div
                key={order.id}
                style={{
                  border: '1px solid var(--swf-border)',
                  borderRadius: 10,
                  padding: 14,
                  background: 'var(--swf-surface)',
                }}
              >
                <div className="swf-row-between" style={{ flexWrap: 'wrap', gap: 8 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                    <strong style={{ fontSize: '1rem' }}>{order.order_number}</strong>
                    <span className={`swf-badge ${STATUS_BADGE[order.status] || 'swf-badge-muted'}`}>
                      {order.status.replace('_', ' ')}
                    </span>
                    <span className="swf-muted" style={{ fontSize: '0.84rem' }}>
                      {order.source_location_name ? `${order.source_location_name} → ` : ''}
                      <strong>{order.location_name || order.shop_name}</strong>
                    </span>
                    {order.shipment_number && (
                      <span className="swf-badge swf-badge-info">
                        {order.shipment_number} ({order.shipment_status})
                      </span>
                    )}
                  </div>
                  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    {order.status === 'PENDING' && canApprove && (
                      <button type="button" className="swf-btn swf-btn-sm swf-btn-primary" onClick={() => openApprove(order)}>
                        Approve
                      </button>
                    )}
                    {order.status === 'APPROVED' && canApprove && !order.source_location_id && (
                      <button type="button" className="swf-btn swf-btn-sm" onClick={() => handleSimpleStatus(order, 'ORDERED')}>
                        Mark Ordered
                      </button>
                    )}
                    {['APPROVED', 'ORDERED', 'DISPATCHED', 'PARTIALLY_RECEIVED'].includes(order.status) &&
                      canDispatch &&
                      (order.source_location_id || order.status === 'APPROVED') &&
                      order.items.some((it) => it.remaining_to_dispatch > 0) && (
                        <button type="button" className="swf-btn swf-btn-sm swf-btn-primary" onClick={() => openDispatch(order)}>
                          Dispatch
                        </button>
                      )}
                    {['APPROVED', 'ORDERED', 'DISPATCHED', 'PARTIALLY_RECEIVED'].includes(order.status) &&
                      canReceive &&
                      order.items.some((it) => it.remaining_to_receive > 0) && (
                        <button type="button" className="swf-btn swf-btn-sm" onClick={() => openReceive(order)}>
                          Receive
                        </button>
                      )}
                    {((order.status === 'PENDING' && canRequest) ||
                      (['APPROVED', 'ORDERED'].includes(order.status) && canApprove)) && (
                      <button type="button" className="swf-btn swf-btn-sm swf-btn-danger" onClick={() => handleSimpleStatus(order, 'CANCELLED')}>
                        Cancel
                      </button>
                    )}
                    {['PENDING', 'CANCELLED'].includes(order.status) && canApprove && (
                      <button type="button" className="swf-btn swf-btn-sm swf-btn-danger" onClick={() => handleDelete(order)}>
                        Delete
                      </button>
                    )}
                  </div>
                </div>

                <div className="swf-muted" style={{ fontSize: '0.79rem', marginTop: 4 }}>
                  Requested by {order.requested_by} · {fmtDateTime(order.created_at)}
                  {order.expected_date ? ` · Expected ${fmtDate(order.expected_date)}` : ''}
                  {order.approved_by ? ` · Approved by ${order.approved_by}` : ''}
                  {order.dispatched_by ? ` · Dispatched by ${order.dispatched_by}` : ''}
                  {order.received_by ? ` · Received by ${order.received_by}` : ''}
                </div>

                <div className="swf-table-wrap" style={{ marginTop: 10 }}>
                  <table className="swf-table">
                    <thead>
                      <tr>
                        <th>Product</th>
                        <th className="swf-num">Requested</th>
                        <th className="swf-num">Approved</th>
                        <th className="swf-num">Dispatched</th>
                        <th className="swf-num">Received</th>
                        <th>Note</th>
                      </tr>
                    </thead>
                    <tbody>
                      {order.items.map((it) => (
                        <tr key={it.id}>
                          <td>
                            <strong>{it.product_name}</strong>{' '}
                            <span className="swf-muted" style={{ fontSize: '0.76rem' }}>{it.sku}</span>
                          </td>
                          <td className="swf-num">{it.quantity}</td>
                          <td className="swf-num">{it.approved_quantity ?? '—'}</td>
                          <td className="swf-num">{it.dispatched_quantity}</td>
                          <td className="swf-num" style={{ fontWeight: 700 }}>{it.received_quantity}</td>
                          <td className="swf-muted">{it.note || '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {order.notes && (
                  <div className="swf-muted" style={{ fontSize: '0.8rem', marginTop: 8, whiteSpace: 'pre-line' }}>
                    {order.notes}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Create Restock Order Modal */}
      {showCreate && (
        <div className="swf-modal-backdrop" onClick={() => setShowCreate(false)}>
          <form className="swf-modal" onSubmit={handleCreateSubmit} onClick={(e) => e.stopPropagation()}>
            <h2 style={{ margin: '0 0 12px' }}>New Restock Order</h2>
            <div className="swf-grid-2">
              <label className="swf-field">
                Destination Branch
                <select className="swf-select" required value={newDestId} onChange={(e) => setNewDestId(e.target.value)}>
                  <option value="">Select location...</option>
                  {locations.map((loc) => (
                    <option key={loc.id} value={loc.id}>{loc.name} ({loc.kind})</option>
                  ))}
                </select>
              </label>
              <label className="swf-field">
                Source Warehouse (optional)
                <select className="swf-select" value={newSourceId} onChange={(e) => setNewSourceId(e.target.value)}>
                  <option value="">External supplier (no dispatch step; shop confirms what arrives)</option>
                  {warehouses.map((w) => (
                    <option key={w.id} value={w.id}>{w.name}</option>
                  ))}
                </select>
              </label>
            </div>
            <label className="swf-field" style={{ marginTop: 10 }}>
              Expected Date (optional)
              <input type="date" className="swf-input" value={newExpectedDate} onChange={(e) => setNewExpectedDate(e.target.value)} />
            </label>

            <div style={{ marginTop: 12 }}>
              <div className="swf-row-between" style={{ marginBottom: 6 }}>
                <span style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--swf-muted)' }}>Order Items</span>
                <button
                  type="button"
                  className="swf-btn swf-btn-sm"
                  onClick={() => setNewItems((prev) => [...prev, { product_id: '', quantity: 10, note: '' }])}
                >
                  + Add Item
                </button>
              </div>
              {newItems.map((line, idx) => (
                <div key={idx} style={{ display: 'flex', gap: 6, marginBottom: 6, flexWrap: 'wrap' }}>
                  <select
                    className="swf-select"
                    style={{ flex: 2, minWidth: 180 }}
                    required
                    value={line.product_id}
                    onChange={(e) =>
                      setNewItems((prev) => prev.map((it, i) => (i === idx ? { ...it, product_id: e.target.value } : it)))
                    }
                  >
                    <option value="">Select product...</option>
                    {products.map((p) => (
                      <option key={p.id} value={p.id}>{p.name} ({p.sku})</option>
                    ))}
                  </select>
                  <input
                    type="number"
                    min="1"
                    className="swf-input"
                    style={{ width: 85 }}
                    required
                    value={line.quantity}
                    onChange={(e) =>
                      setNewItems((prev) => prev.map((it, i) => (i === idx ? { ...it, quantity: e.target.value } : it)))
                    }
                  />
                  <input
                    type="text"
                    className="swf-input"
                    style={{ flex: 1, minWidth: 110 }}
                    placeholder="Note"
                    value={line.note}
                    onChange={(e) =>
                      setNewItems((prev) => prev.map((it, i) => (i === idx ? { ...it, note: e.target.value } : it)))
                    }
                  />
                  {newItems.length > 1 && (
                    <button
                      type="button"
                      className="swf-btn swf-btn-sm swf-btn-danger"
                      onClick={() => setNewItems((prev) => prev.filter((_, i) => i !== idx))}
                    >
                      ×
                    </button>
                  )}
                </div>
              ))}
            </div>

            <label className="swf-field" style={{ marginTop: 10 }}>
              Notes
              <textarea className="swf-textarea" rows={2} value={newNotes} onChange={(e) => setNewNotes(e.target.value)} />
            </label>
            <div className="swf-toolbar" style={{ marginTop: 14, justifyContent: 'flex-end' }}>
              <button type="button" className="swf-btn" onClick={() => setShowCreate(false)}>Cancel</button>
              <button type="submit" className="swf-btn swf-btn-primary" disabled={busy}>
                {busy ? 'Creating…' : 'Create Order'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Partial Approve / Dispatch / Receive Modal */}
      {actionModal && (
        <div className="swf-modal-backdrop" onClick={() => setActionModal(null)}>
          <form className="swf-modal" onSubmit={handleActionSubmit} onClick={(e) => e.stopPropagation()}>
            <h2 style={{ margin: '0 0 6px', textTransform: 'capitalize' }}>
              {actionModal.mode} {actionModal.order.order_number}
            </h2>
            <p className="swf-muted" style={{ margin: '0 0 12px', fontSize: '0.86rem' }}>
              {actionModal.mode === 'approve' && 'Adjust approved quantities per line (enter 0 to skip a line).'}
              {actionModal.mode === 'dispatch' && 'Enter quantities leaving the warehouse now. Stock is deducted from the source warehouse on dispatch.'}
              {actionModal.mode === 'receive' && 'Enter only the units that actually arrived. Stock at the shop increases by exactly this amount.'}
            </p>

            {(actionModal.mode === 'approve' || actionModal.mode === 'dispatch') && (
              <div className="swf-grid-2" style={{ marginBottom: 12 }}>
                <label className="swf-field">
                  Source Warehouse
                  <select
                    className="swf-select"
                    required={actionModal.mode === 'dispatch'}
                    value={actionModal.sourceLocationId}
                    onChange={(e) => setActionModal((prev) => ({ ...prev, sourceLocationId: e.target.value }))}
                  >
                    <option value="">{actionModal.mode === 'dispatch' ? 'Select warehouse...' : 'None (external supplier)'}</option>
                    {warehouses.map((w) => (
                      <option key={w.id} value={w.id}>{w.name}</option>
                    ))}
                  </select>
                </label>
                {actionModal.mode === 'dispatch' && (
                  <label className="swf-field">
                    Shipment Weight (kg, optional)
                    <input
                      type="number"
                      min="1"
                      className="swf-input"
                      placeholder="Auto from unit count"
                      value={actionModal.shipmentWeightKg}
                      onChange={(e) => setActionModal((prev) => ({ ...prev, shipmentWeightKg: e.target.value }))}
                    />
                  </label>
                )}
              </div>
            )}

            {actionModal.mode === 'dispatch' && (
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 10, fontSize: '0.85rem' }}>
                <input
                  type="checkbox"
                  disabled={Boolean(actionModal.order.shipment_number)}
                  checked={Boolean(actionModal.createShipment)}
                  onChange={(e) => setActionModal((prev) => ({ ...prev, createShipment: e.target.checked }))}
                />
                {actionModal.order.shipment_number
                  ? `Shipment ${actionModal.order.shipment_number} already exists for this order`
                  : 'Automatically create a PACKED Shipment in Fleet & Shipments'}
              </label>
            )}

            <div className="swf-table-wrap">
              <table className="swf-table">
                <thead>
                  <tr>
                    <th>Product</th>
                    <th className="swf-num">
                      {actionModal.mode === 'approve'
                        ? 'Requested'
                        : actionModal.mode === 'dispatch'
                        ? 'Remaining'
                        : 'Expected Rem.'}
                    </th>
                    <th className="swf-num">Qty Now</th>
                  </tr>
                </thead>
                <tbody>
                  {actionModal.order.items.map((it) => {
                    const maxQty =
                      actionModal.mode === 'approve'
                        ? it.quantity
                        : actionModal.mode === 'dispatch'
                        ? it.remaining_to_dispatch
                        : it.remaining_to_receive;
                    return (
                      <tr key={it.id}>
                        <td><strong>{it.product_name}</strong> <span className="swf-muted">{it.sku}</span></td>
                        <td className="swf-num">{maxQty}</td>
                        <td className="swf-num">
                          <input
                            type="number"
                            min="0"
                            max={maxQty}
                            className="swf-input"
                            style={{ width: 90, textAlign: 'right' }}
                            value={actionModal.qtys[it.id] ?? 0}
                            onChange={(e) =>
                              setActionModal((prev) => ({
                                ...prev,
                                qtys: { ...prev.qtys, [it.id]: e.target.value },
                              }))
                            }
                          />
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {actionModal.mode === 'receive' && (
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 10, fontSize: '0.85rem' }}>
                <input
                  type="checkbox"
                  checked={Boolean(actionModal.closeShort)}
                  onChange={(e) => setActionModal((prev) => ({ ...prev, closeShort: e.target.checked }))}
                />
                Mark order fully RECEIVED if all dispatched units have arrived (short-close remaining)
              </label>
            )}

            <label className="swf-field" style={{ marginTop: 10 }}>
              Note (optional)
              <input
                className="swf-input"
                value={actionModal.notes}
                onChange={(e) => setActionModal((prev) => ({ ...prev, notes: e.target.value }))}
              />
            </label>

            <div className="swf-toolbar" style={{ marginTop: 14, justifyContent: 'flex-end' }}>
              <button type="button" className="swf-btn" onClick={() => setActionModal(null)}>Cancel</button>
              <button type="submit" className="swf-btn swf-btn-primary" disabled={busy}>
                {busy ? 'Saving…' : `Confirm ${actionModal.mode}`}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
