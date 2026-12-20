// Supply Chain Dashboard (MVC: View) - stock value by location, average delivery time,
// best-selling / slow-moving products and supplier on-time performance.
// Data comes from GET /api/dashboard/supply-chain; the period and the location are interactive.
import { useEffect, useState } from 'react';
import { Badge, Card, Chips, EmptyState, Select, Skeleton, money, useFeedback } from '../../shared/components/ui';
import { api } from '../../services/client';
import './supplychain.css';

const PERIODS = [
  { value: 30, label: '30 days' },
  { value: 90, label: '90 days' },
  { value: 180, label: '6 months' },
  { value: 365, label: '1 year' },
];

const whole = (value) => `৳${Math.round(Number(value) || 0).toLocaleString('en-BD')}`;

function duration(hours) {
  if (hours == null) return '—';
  if (hours < 1) return `${Math.max(1, Math.round(hours * 60))} min`;
  if (hours < 48) return `${hours.toFixed(1)} h`;
  return `${(hours / 24).toFixed(1)} days`;
}

const pctText = (value) => (value == null ? '—' : `${Number(value).toFixed(value % 1 ? 1 : 0)}%`);
const tone = (pct) => (pct == null ? 'neutral' : pct >= 90 ? 'ok' : pct >= 70 ? 'warn' : 'danger');
const barWidth = (value, max) => `${max > 0 ? Math.max(2, Math.min(100, (value / max) * 100)) : 0}%`;

function Tile({ label, value, sub, tint }) {
  return (
    <div className={`sc-tile ${tint ? `sc-tile-${tint}` : ''}`}>
      <span className="sc-tile-label">{label}</span>
      <strong>{value}</strong>
      <span className="sc-tile-sub">{sub}</span>
    </div>
  );
}

export default function SupplyChainDashboard() {
  const { setError } = useFeedback();
  const [days, setDays] = useState(90);
  const [locationId, setLocationId] = useState('');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    (async () => {
      try {
        const query = `days=${days}${locationId ? `&location_id=${locationId}` : ''}`;
        const result = await api.get(`/dashboard/supply-chain?${query}`);
        if (active) setData(result);
      } catch (err) {
        if (active) setError(err.message);
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [days, locationId, setError]);

  const toggleLocation = (id) => setLocationId((current) => (String(current) === String(id) ? '' : String(id)));

  if (!data) {
    return (
      <section className="sc-section" aria-label="Supply chain dashboard">
        <h2 className="sc-title">Supply chain</h2>
        <Skeleton rows={4} />
      </section>
    );
  }

  const { kpis, stock_by_location: stock, delivery_times: delivery, best_sellers: best, slow_movers: slow, suppliers } = data;
  const maxStock = Math.max(0, ...stock.map((row) => row.cost_value));
  const deliveryRows = [delivery.restock, delivery.purchase_orders, delivery.shipments];
  const maxHours = Math.max(0, ...deliveryRows.map((row) => row.avg_hours || 0));
  const maxBest = Math.max(0, ...best.map((row) => row.units_sold));
  const maxSlowValue = Math.max(0, ...slow.map((row) => row.stock_value));
  const scope = data.period.location_name || 'all locations';

  return (
    <section className={`sc-section ${loading ? 'is-refreshing' : ''}`} aria-label="Supply chain dashboard" aria-busy={loading}>
      <div className="sc-head">
        <div>
          <h2 className="sc-title">Supply chain</h2>
          <p className="sc-sub">
            Last {days} days · sales and delivery times for <strong>{scope}</strong> · suppliers across all locations
          </p>
        </div>
        <div className="sc-controls">
          <Chips value={days} onChange={setDays} options={PERIODS} />
          <Select value={locationId} onChange={(event) => setLocationId(event.target.value)} aria-label="Location">
            <option value="">All locations</option>
            {stock.map((row) => (
              <option key={row.location_id} value={row.location_id}>
                {row.name}
              </option>
            ))}
          </Select>
        </div>
      </div>

      <div className="sc-tiles">
        <Tile label="Stock value (cost)" value={whole(kpis.stock_value_cost)} sub={`${whole(kpis.stock_value_retail)} at retail · ${kpis.units_on_hand.toLocaleString()} units`} tint="pine" />
        <Tile label="Avg restock delivery" value={duration(kpis.avg_restock_hours)} sub={delivery.restock.count ? `${delivery.restock.count} received orders` : 'No received orders in period'} />
        <Tile label="Supplier on-time" value={pctText(kpis.supplier_on_time_pct)} sub={suppliers.length ? `${suppliers.reduce((sum, s) => sum + s.deliveries, 0)} deliveries in period` : 'No deliveries in period'} tint={tone(kpis.supplier_on_time_pct)} />
        <Tile label="Units sold" value={kpis.units_sold.toLocaleString()} sub={`${whole(kpis.revenue)} revenue`} />
      </div>

      <div className="split-even">
        <Card title="Stock value by location">
          {stock.length === 0 ? (
            <EmptyState title="No locations yet" />
          ) : (
            <ul className="sc-bars">
              {stock.map((row) => {
                const selected = String(locationId) === String(row.location_id);
                return (
                  <li key={row.location_id}>
                    <button
                      type="button"
                      className={`sc-bar-row ${selected ? 'is-selected' : ''}`}
                      onClick={() => toggleLocation(row.location_id)}
                      aria-pressed={selected}
                      title={`${row.name}: ${money(row.cost_value)} at cost, ${money(row.retail_value)} at retail. Click to focus the dashboard on this location.`}
                    >
                      <span className="sc-bar-top">
                        <span className="cell-title">
                          {row.name} <span className="sc-kind">{row.kind === 'WAREHOUSE' ? 'Warehouse' : 'Shop'}</span>
                        </span>
                        <strong>{whole(row.cost_value)}</strong>
                      </span>
                      <span className="sc-track" aria-hidden="true">
                        <i style={{ width: barWidth(row.cost_value, maxStock) }} />
                      </span>
                      <span className="cell-sub">
                        {row.units.toLocaleString()} units · {row.skus} products · {pctText(row.share_pct)} of total
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>

        <Card title="Average order delivery time">
          <ul className="sc-bars">
            {deliveryRows.map((row) => (
              <li key={row.label} className="sc-bar-row is-static">
                <span className="sc-bar-top">
                  <span className="cell-title">{row.label}</span>
                  <strong>{duration(row.avg_hours)}</strong>
                </span>
                <span className="sc-track" aria-hidden="true">
                  <i className="info" style={{ width: row.avg_hours ? barWidth(row.avg_hours, maxHours) : '0%' }} />
                </span>
                <span className="cell-sub">
                  {row.count ? `${row.detail} · ${row.count} ${row.count === 1 ? 'order' : 'orders'}` : `${row.detail} · no data in this period`}
                  {row.approval_hours != null && ` · approval ${duration(row.approval_hours)}, in transit ${duration(row.transit_hours)}`}
                </span>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <div className="split-even">
        <Card title="Best-selling products">
          {best.length === 0 ? (
            <EmptyState title="No sales in this period" description="Completed POS sales will rank here." />
          ) : (
            <ul className="sc-bars">
              {best.map((row, index) => (
                <li key={row.product_id} className="sc-bar-row is-static">
                  <span className="sc-bar-top">
                    <span className="cell-title">
                      <span className="sc-rank">{index + 1}</span>
                      {row.name}
                    </span>
                    <strong>
                      {row.units_sold.toLocaleString()} {row.unit_symbol || 'units'}
                    </strong>
                  </span>
                  <span className="sc-track" aria-hidden="true">
                    <i className="ok" style={{ width: barWidth(row.units_sold, maxBest) }} />
                  </span>
                  <span className="cell-sub">
                    {whole(row.revenue)} revenue · {row.on_hand.toLocaleString()} left in stock
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Slow-moving products">
          {slow.length === 0 ? (
            <EmptyState title="Nothing is sitting idle" description="Every product in stock is selling." />
          ) : (
            <ul className="sc-bars">
              {slow.map((row) => (
                <li key={row.product_id} className="sc-bar-row is-static">
                  <span className="sc-bar-top">
                    <span className="cell-title">{row.name}</span>
                    {row.units_sold === 0 ? <Badge tone="danger">No sales</Badge> : <Badge tone="warn">{row.units_sold} sold</Badge>}
                  </span>
                  <span className="sc-track" aria-hidden="true">
                    <i className="warn" style={{ width: barWidth(row.stock_value, maxSlowValue) }} />
                  </span>
                  <span className="cell-sub">
                    {row.on_hand.toLocaleString()} {row.unit_symbol || 'units'} on hand · {whole(row.stock_value)} tied up
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <Card title="Supplier on-time delivery">
        {suppliers.length === 0 ? (
          <EmptyState title="No supplier activity yet" description="Receive a purchase order to start tracking on-time delivery." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Supplier</th>
                  <th>On-time in period</th>
                  <th>Lifetime</th>
                  <th>Open orders</th>
                </tr>
              </thead>
              <tbody>
                {suppliers.map((row) => (
                  <tr key={row.supplier_id}>
                    <td>
                      <span className="cell-title">{row.name}</span>
                      <span className="cell-sub">Rating {Number(row.rating).toFixed(1)} / 5</span>
                    </td>
                    <td>
                      <span className="sc-pct">
                        <span className="sc-track sc-track-sm" aria-hidden="true">
                          <i className={tone(row.on_time_pct)} style={{ width: row.on_time_pct == null ? '0%' : `${row.on_time_pct}%` }} />
                        </span>
                        <strong>{pctText(row.on_time_pct)}</strong>
                      </span>
                      <span className="cell-sub">
                        {row.deliveries ? `${row.on_time} of ${row.deliveries} on time${row.late ? ` · ${row.late} late` : ''}` : 'No deliveries in period'}
                      </span>
                    </td>
                    <td>
                      <Badge tone={tone(row.lifetime_on_time_pct)}>{pctText(row.lifetime_on_time_pct)}</Badge>
                      <span className="cell-sub">{row.lifetime_deliveries} deliveries</span>
                    </td>
                    <td>
                      {row.open_orders ? <Badge tone={row.overdue_orders ? 'danger' : 'info'}>{row.open_orders} open</Badge> : <span className="cell-sub">None</span>}
                      {row.overdue_orders > 0 && <span className="cell-sub text-danger">{row.overdue_orders} overdue</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </section>
  );
}
