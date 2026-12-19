import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { fmtDate, money, swApi } from '../features/shared/swApi';
import { useCurrentUser } from '../features/shared/useCurrentUser';
import '../features/shared/swFeatures.css';

const URGENCY_FILTERS = ['ALL', 'CRITICAL', 'HIGH', 'MEDIUM', 'OK', 'NO_DATA'];
const URGENCY_BADGE = {
  CRITICAL: 'swf-badge-bad',
  HIGH: 'swf-badge-warn',
  MEDIUM: 'swf-badge-info',
  OK: 'swf-badge-ok',
  NO_DATA: 'swf-badge-muted',
};

function VelocitySvgChart({ series }) {
  if (!series || series.length === 0) return null;
  const w = 580;
  const h = 150;
  const pad = { top: 14, right: 12, bottom: 24, left: 32 };
  const plotW = w - pad.left - pad.right;
  const plotH = h - pad.top - pad.bottom;
  const maxVal = Math.max(1, ...series.map((d) => Math.max(d.sold || 0, d.ma7 || 0)));
  const barW = Math.max(2, plotW / series.length - 2);

  const linePoints = series
    .map((d, idx) => {
      const x = pad.left + (idx + 0.5) * (plotW / series.length);
      const y = pad.top + plotH - ((d.ma7 || 0) / maxVal) * plotH;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');

  return (
    <svg viewBox={`0 0 ${w} ${h}`} style={{ width: '100%', height: 'auto', display: 'block' }} role="img" aria-label="Daily sales and 7-day moving average">
      <line x1={pad.left} y1={pad.top + plotH} x2={w - pad.right} y2={pad.top + plotH} stroke="#cbd5e1" strokeWidth="1" />
      <text x={pad.left - 6} y={pad.top + 8} textAnchor="end" fontSize="10" fill="#64748b">{Math.ceil(maxVal)}</text>
      <text x={pad.left - 6} y={pad.top + plotH} textAnchor="end" fontSize="10" fill="#64748b">0</text>
      {series.map((d, idx) => {
        const x = pad.left + idx * (plotW / series.length) + 1;
        const barH = ((d.sold || 0) / maxVal) * plotH;
        const y = pad.top + plotH - barH;
        return (
          <rect
            key={d.date}
            x={x}
            y={y}
            width={barW}
            height={Math.max(0, barH)}
            rx="1.5"
            fill="#93c5fd"
          >
            <title>{`${d.date}: ${d.sold} sold (7d MA: ${d.ma7})`}</title>
          </rect>
        );
      })}
      <polyline fill="none" stroke="#1d4ed8" strokeWidth="2" points={linePoints} />
      <text x={pad.left} y={h - 6} fontSize="10" fill="#64748b">{series[0].date}</text>
      <text x={w - pad.right} y={h - 6} textAnchor="end" fontSize="10" fill="#64748b">{series[series.length - 1].date}</text>
    </svg>
  );
}

function TopVelocityBars({ items }) {
  const top = [...items]
    .filter((i) => i.daily_velocity > 0)
    .sort((a, b) => b.daily_velocity - a.daily_velocity)
    .slice(0, 6);
  if (!top.length) return <div className="swf-empty">No sales velocity recorded yet in this window.</div>;
  const maxV = Math.max(...top.map((i) => i.daily_velocity), 0.1);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {top.map((item) => {
        const pct = Math.max(4, Math.round((item.daily_velocity / maxV) * 100));
        return (
          <div key={item.product_id}>
            <div className="swf-row-between" style={{ fontSize: '0.82rem', marginBottom: 3 }}>
              <span style={{ fontWeight: 600 }}>{item.name}</span>
              <span className="swf-muted">{item.daily_velocity.toFixed(2)} / day</span>
            </div>
            <div style={{ height: 9, background: '#e2e8f0', borderRadius: 999, overflow: 'hidden' }}>
              <div style={{ height: '100%', width: `${pct}%`, background: '#1d4ed8', borderRadius: 999 }} />
            </div>
          </div>
        );
      })}
    </div>
  );
}

export default function DemandForecastPage({ onNavigate, user: propUser }) {
  const { role } = useCurrentUser(propUser);
  const canCreateOrder = ['OWNER', 'WAREHOUSE_MANAGER', 'SHOP_MANAGER'].includes(role);

  const [locations, setLocations] = useState([]);
  const [locationId, setLocationId] = useState('');
  const [lookbackDays, setLookbackDays] = useState(30);
  const [leadTimeDays, setLeadTimeDays] = useState(7);
  const [safetyDays, setSafetyDays] = useState(3);
  const [urgency, setUrgency] = useState('ALL');
  const [search, setSearch] = useState('');
  const [onlyReorder, setOnlyReorder] = useState(false);

  const [data, setData] = useState(null);
  const [selectedIds, setSelectedIds] = useState(new Set());
  const [activeProduct, setActiveProduct] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [creating, setCreating] = useState(false);
  const [notice, setNotice] = useState(null);

  useEffect(() => {
    swApi
      .get('/restock-orders/locations')
      .then((locs) => setLocations(locs || []))
      .catch(() => {});
  }, []);

  const loadForecast = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await swApi.get('/forecast', {
        location_id: locationId || undefined,
        lookback_days: lookbackDays,
        lead_time_days: leadTimeDays,
        safety_stock_days: safetyDays,
        urgency: urgency !== 'ALL' ? urgency : undefined,
        search: search.trim() || undefined,
        only_reorder: onlyReorder || undefined,
      });
      setData(res);
      setActiveProduct((prev) => {
        if (prev && res.items?.some((i) => i.product_id === prev.product_id)) {
          return res.items.find((i) => i.product_id === prev.product_id);
        }
        return res.items?.[0] || null;
      });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [locationId, lookbackDays, leadTimeDays, safetyDays, urgency, search, onlyReorder]);

  useEffect(() => {
    const t = setTimeout(loadForecast, 180);
    return () => clearTimeout(t);
  }, [loadForecast]);

  const toggleSelect = (productId) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(productId)) next.delete(productId);
      else next.add(productId);
      return next;
    });
  };

  const items = data?.items || [];
  const summary = data?.summary;

  const selectedReorderItems = useMemo(
    () => items.filter((it) => selectedIds.has(it.product_id) && it.suggested_reorder_qty > 0),
    [items, selectedIds]
  );

  // One click: the server recomputes each suggested quantity and creates the restock order.
  const handleCreateRestock = async (rows) => {
    const picked = rows.filter((r) => r.suggested_reorder_qty > 0);
    if (!picked.length) return;
    if (!locationId) {
      setNotice({ kind: 'warn', text: 'Choose a branch in "Branch Scope" first, so the order knows where the goods are going.' });
      return;
    }
    const warehouse = locations.find((l) => l.kind === 'WAREHOUSE' && String(l.id) !== String(locationId));
    setCreating(true);
    setNotice(null);
    try {
      const res = await swApi.post('/forecast/restock-order', {
        location_id: Number(locationId),
        source_location_id: warehouse ? warehouse.id : null,
        product_ids: picked.map((r) => r.product_id),
        lookback_days: lookbackDays,
        lead_time_days: leadTimeDays,
        safety_stock_days: safetyDays,
      });
      const skipped = res.skipped_products?.length
        ? ` (${res.skipped_products.length} item(s) no longer needed were left out)`
        : '';
      setNotice({
        kind: 'ok',
        text: `Restock order ${res.order.order_number} created with ${res.order.items.length} item(s)${skipped}.`,
        showOrders: true,
      });
      setSelectedIds(new Set());
      await loadForecast();
    } catch (err) {
      setNotice({ kind: 'bad', text: err.message });
    } finally {
      setCreating(false);
    }
  };

  const selectAllSuggested = () => {
    setSelectedIds(new Set(items.filter((i) => i.suggested_reorder_qty > 0).map((i) => i.product_id)));
  };

  return (
    <div className="swf-page">
      <div className="swf-header">
        <div>
          <h1>Demand Forecast & Reorder Suggestions</h1>
          <p className="swf-subtitle">
            Weighted moving-average velocity from completed POS sales, with next-30-day demand and reorder quantities net of incoming restock orders.
          </p>
        </div>
        <button
          type="button"
          className="swf-btn swf-btn-primary"
          disabled={selectedReorderItems.length === 0 || creating || !canCreateOrder}
          title={canCreateOrder ? undefined : 'Your role cannot create restock orders'}
          onClick={() => handleCreateRestock(selectedReorderItems)}
        >
          {creating ? 'Creating…' : `Create Restock Order (${selectedReorderItems.length})`}
        </button>
      </div>

      {error && <div className="swf-banner swf-banner-bad">{error}</div>}
      {notice && (
        <div className={`swf-banner swf-banner-${notice.kind}`}>
          <span>{notice.text}</span>
          <span style={{ display: 'flex', gap: 6 }}>
            {notice.showOrders && typeof onNavigate === 'function' && (
              <button type="button" className="swf-btn swf-btn-sm" onClick={() => onNavigate('restock')}>
                View orders
              </button>
            )}
            <button type="button" className="swf-btn swf-btn-sm" onClick={() => setNotice(null)}>
              Dismiss
            </button>
          </span>
        </div>
      )}
      {summary && !summary.has_sales_data && (
        <div className="swf-banner swf-banner-info">
          No completed POS sales found in this {lookbackDays}-day window yet — suggestions currently fall back to each product's manual reorder level. Complete POS sales or run <code>python -m app.database.seed_sales_demo</code> in <code>backend/</code>.
        </div>
      )}

      {summary && (
        <div className="swf-kpis">
          <div className="swf-kpi">
            <div className="swf-kpi-label">Critical Stockouts</div>
            <div className="swf-kpi-val" style={{ color: summary.critical_count > 0 ? 'var(--swf-bad)' : 'inherit' }}>
              {summary.critical_count}
            </div>
            <div className="swf-kpi-sub">{summary.high_count} high · {summary.medium_count} medium</div>
          </div>
          <div className="swf-kpi">
            <div className="swf-kpi-label">Items to Reorder</div>
            <div className="swf-kpi-val">{summary.reorder_items_count}</div>
            <div className="swf-kpi-sub">{summary.total_suggested_units} suggested units</div>
          </div>
          <div className="swf-kpi">
            <div className="swf-kpi-label">Est. Reorder Cost</div>
            <div className="swf-kpi-val">{money(summary.total_estimated_cost)}</div>
            <div className="swf-kpi-sub">At current unit cost price</div>
          </div>
          <div className="swf-kpi">
            <div className="swf-kpi-label">Avg Stock Cover</div>
            <div className="swf-kpi-val">{summary.avg_days_of_cover != null ? `${summary.avg_days_of_cover}d` : '—'}</div>
            <div className="swf-kpi-sub">{summary.total_units_sold_window} sold in {lookbackDays}d</div>
          </div>
        </div>
      )}

      {/* Controls */}
      <div className="swf-card">
        <div className="swf-toolbar">
          <label className="swf-field">
            Branch Scope
            <select className="swf-select" value={locationId} onChange={(e) => setLocationId(e.target.value)}>
              <option value="">All Locations (Company Total)</option>
              {locations.map((loc) => (
                <option key={loc.id} value={loc.id}>{loc.name}</option>
              ))}
            </select>
          </label>
          <label className="swf-field">
            Lookback
            <select className="swf-select" value={lookbackDays} onChange={(e) => setLookbackDays(Number(e.target.value))}>
              {[7, 14, 30, 60, 90].map((d) => (
                <option key={d} value={d}>{d} days</option>
              ))}
            </select>
          </label>
          <label className="swf-field">
            Lead Time (days)
            <input
              type="number"
              min="1"
              max="90"
              className="swf-input"
              style={{ width: 90 }}
              value={leadTimeDays}
              onChange={(e) => setLeadTimeDays(Math.max(1, Math.min(90, Number(e.target.value) || 1)))}
            />
          </label>
          <label className="swf-field">
            Safety Stock (days)
            <input
              type="number"
              min="0"
              max="60"
              className="swf-input"
              style={{ width: 90 }}
              value={safetyDays}
              onChange={(e) => setSafetyDays(Math.max(0, Math.min(60, Number(e.target.value) || 0)))}
            />
          </label>
          <label className="swf-field" style={{ flex: 1, minWidth: 160 }}>
            Search
            <input
              type="search"
              className="swf-input"
              placeholder="Name or SKU..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </label>
        </div>

        <div className="swf-row-between" style={{ marginTop: 12, flexWrap: 'wrap', gap: 8 }}>
          <div className="swf-chips">
            {URGENCY_FILTERS.map((u) => (
              <button
                key={u}
                type="button"
                className={`swf-chip ${urgency === u ? 'active' : ''}`}
                onClick={() => setUrgency(u)}
              >
                {u.replace('_', ' ')}
              </button>
            ))}
          </div>
          <div style={{ display: 'flex', gap: 10, alignItems: 'center', fontSize: '0.84rem' }}>
            <label style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <input type="checkbox" checked={onlyReorder} onChange={(e) => setOnlyReorder(e.target.checked)} />
              Only items needing reorder
            </label>
            <button type="button" className="swf-btn swf-btn-sm" onClick={selectAllSuggested}>
              Select all suggested
            </button>
          </div>
        </div>
      </div>

      {/* Inline SVG Visuals */}
      <div className="swf-grid-2">
        <div className="swf-card">
          <h2 style={{ margin: '0 0 8px', fontSize: '1rem' }}>
            {activeProduct ? `Demand Trend: ${activeProduct.name}` : 'Demand Trend'}
          </h2>
          {activeProduct ? (
            <>
              <div className="swf-muted" style={{ fontSize: '0.8rem', marginBottom: 8 }}>
                Bars = daily sold · Line = 7-day moving average · Velocity: <strong>{activeProduct.daily_velocity}/day</strong>
                {' '}· Trend vs prior 7d: <strong>{activeProduct.trend_pct >= 0 ? '+' : ''}{activeProduct.trend_pct}%</strong>
              </div>
              <div className="swf-chart-box">
                <VelocitySvgChart series={activeProduct.series} />
              </div>
            </>
          ) : (
            <div className="swf-empty">Select a product row to inspect its daily sales trend.</div>
          )}
        </div>

        <div className="swf-card">
          <h2 style={{ margin: '0 0 8px', fontSize: '1rem' }}>Top Velocity SKUs ({lookbackDays}d)</h2>
          <TopVelocityBars items={items} />
        </div>
      </div>

      {/* Reorder Table */}
      <div className="swf-card">
        {loading && !data ? (
          <div className="swf-empty">Calculating forecast…</div>
        ) : items.length === 0 ? (
          <div className="swf-empty">No products match the current filters.</div>
        ) : (
          <div className="swf-table-wrap">
            <table className="swf-table">
              <thead>
                <tr>
                  <th />
                  <th>Product</th>
                  <th>Urgency</th>
                  <th className="swf-num">Stock</th>
                  <th className="swf-num">Incoming</th>
                  <th className="swf-num">Velocity/d</th>
                  <th className="swf-num">Next 30d demand</th>
                  <th className="swf-num">Cover</th>
                  <th>Est. Stockout</th>
                  <th className="swf-num">Suggest Qty</th>
                  <th className="swf-num">Est. Cost</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {items.map((r) => {
                  const selected = selectedIds.has(r.product_id);
                  const isActive = activeProduct?.product_id === r.product_id;
                  return (
                    <tr
                      key={r.product_id}
                      onClick={() => setActiveProduct(r)}
                      style={{
                        cursor: 'pointer',
                        background: isActive ? 'var(--swf-accent-soft)' : undefined,
                      }}
                    >
                      <td onClick={(e) => e.stopPropagation()}>
                        <input
                          type="checkbox"
                          disabled={r.suggested_reorder_qty <= 0}
                          checked={selected}
                          onChange={() => toggleSelect(r.product_id)}
                        />
                      </td>
                      <td>
                        <strong>{r.name}</strong>
                        <div className="swf-muted" style={{ fontSize: '0.75rem' }}>
                          {r.sku}{r.category_name ? ` · ${r.category_name}` : ''}
                        </div>
                      </td>
                      <td>
                        <span className={`swf-badge ${URGENCY_BADGE[r.urgency] || 'swf-badge-muted'}`}>
                          {r.urgency.replace('_', ' ')}
                        </span>
                      </td>
                      <td className="swf-num">{r.current_stock}</td>
                      <td className="swf-num">
                        {r.incoming_committed}
                        {r.pending_requested > 0 && (
                          <div className="swf-muted" style={{ fontSize: '0.72rem' }}>+{r.pending_requested} pend.</div>
                        )}
                      </td>
                      <td className="swf-num">{r.daily_velocity.toFixed(2)}</td>
                      <td className="swf-num" style={{ fontWeight: 600 }}>{r.forecast_next_30d}</td>
                      <td className="swf-num">{r.days_of_cover != null ? `${r.days_of_cover}d` : '—'}</td>
                      <td>{r.projected_stockout_date ? fmtDate(r.projected_stockout_date) : '—'}</td>
                      <td className="swf-num" style={{ fontWeight: 700 }}>{r.suggested_reorder_qty}</td>
                      <td className="swf-num">{money(r.estimated_reorder_cost)}</td>
                      <td onClick={(e) => e.stopPropagation()}>
                        {r.suggested_reorder_qty > 0 && canCreateOrder && (
                          <button
                            type="button"
                            className="swf-btn swf-btn-sm"
                            disabled={creating}
                            onClick={() => handleCreateRestock([r])}
                          >
                            Restock
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
