import { useEffect, useState } from 'react';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  PageHeader,
  Skeleton,
  Stat,
  formatDate,
  useFeedback,
} from '../../shared/components/ui';
import { api } from '../../services/client';
import { useAuth } from '../auth/AuthProvider';
import { canViewSupplyChain } from '../../shared/permissions';
import SupplyChainDashboard from './SupplyChainDashboard';

const STATUS_TONE = { PENDING: 'warn', APPROVED: 'info', ORDERED: 'info', RECEIVED: 'ok', CANCELLED: 'neutral' };
const FLOW = ['PENDING', 'APPROVED', 'ORDERED', 'RECEIVED'];

export default function OverviewPage({ onNavigate }) {
  const { setError } = useFeedback();
  const { user } = useAuth();
  const [summary, setSummary] = useState(null);
  const [orders, setOrders] = useState([]);
  const [low, setLow] = useState([]);
  const [alertSummary, setAlertSummary] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [stockSummary, orderList, lowList, alertCounts] = await Promise.all([
          api.get('/stock/summary'),
          api.get('/restock-orders?limit=100'),
          api.get('/products?low_stock=true'),
          api.get('/alerts/summary'),
        ]);
        if (!active) return;
        setSummary(stockSummary);
        setOrders(orderList);
        setLow(lowList);
        setAlertSummary(alertCounts);
      } catch (err) {
        if (active) setError(err.message);
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [setError]);

  const openOrders = orders.filter((order) => !['RECEIVED', 'CANCELLED'].includes(order.status));
  const totalProducts = summary?.total_products ?? 0;
  const outCount = summary?.out_of_stock ?? 0;
  const lowCount = Math.max(0, (summary?.low_stock ?? 0) - outCount);
  const healthyCount = Math.max(0, totalProducts - outCount - lowCount);
  const healthPct = totalProducts > 0 ? Math.round((healthyCount / totalProducts) * 100) : 100;
  const circumference = 2 * Math.PI * 30;
  const strokeOffset = circumference - (healthPct / 100) * circumference;

  const stageCounts = FLOW.map((stage) => ({
    stage,
    label: stage.charAt(0) + stage.slice(1).toLowerCase(),
    count: orders.filter((order) => order.status === stage).length,
  }));

  return (
    <>
      <PageHeader
        title="Dashboard"
        actions={
          <>
            <Button variant="secondary" onClick={() => onNavigate('products', { action: 'create' })}>
              + Product
            </Button>
            <Button variant="secondary" onClick={() => onNavigate('stock')}>
              Count stock
            </Button>
            <Button onClick={() => onNavigate('restock', { action: 'create' })}>+ Restock order</Button>
          </>
        }
      />

      {loading ? (
        <Skeleton rows={4} />
      ) : (
        <>
          <div className="overview-bento">
            <section className="pulse-card" aria-label="Inventory health">
              <div className="pulse-top">
                <div>
                  <div className="pulse-eyebrow">Inventory Pulse</div>
                  <h2 className="pulse-title">
                    {healthyCount} of {totalProducts} SKUs adequately stocked
                  </h2>
                </div>
                <div className="gauge-ring">
                  <svg viewBox="0 0 76 76" aria-hidden="true">
                    <circle cx="38" cy="38" r="30" fill="none" stroke="rgba(255,255,255,0.12)" strokeWidth="6" />
                    <circle
                      cx="38"
                      cy="38"
                      r="30"
                      fill="none"
                      stroke={healthPct >= 75 ? '#22c55e' : healthPct >= 45 ? '#f59e0b' : '#ef4444'}
                      strokeWidth="6"
                      strokeLinecap="round"
                      strokeDasharray={circumference}
                      strokeDashoffset={strokeOffset}
                    />
                  </svg>
                  <span className="gauge-ring-val">{healthPct}%</span>
                </div>
              </div>

              <div className="health-bar" role="presentation">
                <div
                  className="health-seg-ok"
                  style={{ width: `${totalProducts ? (healthyCount / totalProducts) * 100 : 100}%` }}
                />
                <div
                  className="health-seg-warn"
                  style={{ width: `${totalProducts ? (lowCount / totalProducts) * 100 : 0}%` }}
                />
                <div
                  className="health-seg-danger"
                  style={{ width: `${totalProducts ? (outCount / totalProducts) * 100 : 0}%` }}
                />
              </div>

              <div className="pulse-legend">
                <span>
                  <i className="dot-swatch" style={{ background: '#22c55e' }} /> Healthy {healthyCount}
                </span>
                <span>
                  <i className="dot-swatch" style={{ background: '#f59e0b' }} /> Low {lowCount}
                </span>
                <span>
                  <i className="dot-swatch" style={{ background: '#ef4444' }} /> Out {outCount}
                </span>
              </div>
            </section>

            <section className="pipeline-card" aria-label="Restock pipeline">
              <div className="card-head" style={{ marginBottom: 4, paddingBottom: 10 }}>
                <h2>Restock Pipeline</h2>
                <Button variant="ghost" onClick={() => onNavigate('restock')}>
                  Open queue →
                </Button>
              </div>
              <div className="pipeline-stages">
                {stageCounts.map((item) => (
                  <button
                    key={item.stage}
                    type="button"
                    className="pipeline-stage"
                    onClick={() => onNavigate('restock')}
                  >
                    <span>{item.label}</span>
                    <strong>{item.count}</strong>
                  </button>
                ))}
              </div>
              <div className="cell-sub">
                {openOrders.length} active replenishment {openOrders.length === 1 ? 'order' : 'orders'} in flight
              </div>
            </section>
          </div>

          <div className="stat-grid">
            <Stat label="Active products" value={summary?.total_products ?? 0} onClick={() => onNavigate('products')} />
            <Stat label="Low stock" tone="warn" value={summary?.low_stock ?? 0} onClick={() => onNavigate('products', { lowStock: true })} />
            <Stat label="Out of stock" tone="danger" value={summary?.out_of_stock ?? 0} onClick={() => onNavigate('products', { lowStock: true })} />
            <Stat label="Units on hand" value={summary?.total_units ?? 0} onClick={() => onNavigate('stock')} />
            <Stat label="Open orders" value={openOrders.length} onClick={() => onNavigate('restock')} />
            <Stat label="Active alerts" tone={alertSummary?.unread ? 'danger' : 'ok'} value={alertSummary?.total ?? 0} onClick={() => onNavigate('alerts')} />
          </div>
        </>
      )}

      <div className="split-even">
        <Card
          title="Needs restocking"
          actions={
            <Button variant="ghost" onClick={() => onNavigate('products', { lowStock: true })}>
              View all
            </Button>
          }
        >
          {loading ? (
            <Skeleton rows={4} />
          ) : low.length === 0 ? (
            <EmptyState title="Everything is stocked" />
          ) : (
            <ul className="list">
              {low.slice(0, 6).map((product) => (
                <li key={product.id}>
                  <button
                    type="button"
                    className="list-row"
                    onClick={() => onNavigate('restock', { action: 'create', productId: product.id })}
                  >
                    <span>
                      <span className="cell-title">{product.name}</span>
                      <span className="cell-sub">{product.sku}</span>
                    </span>
                    <span className="list-end">
                      <span className="meter" aria-hidden="true">
                        <i
                          className={product.is_out_of_stock ? 'danger' : 'warn'}
                          style={{
                            width: `${Math.min(100, (product.stock_quantity / Math.max(1, product.reorder_level || 10)) * 100)}%`,
                          }}
                        />
                      </span>
                      <Badge tone={product.is_out_of_stock ? 'danger' : 'warn'}>
                        {product.stock_quantity} left
                      </Badge>
                      <span className="list-go">Restock →</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card
          title="Recent orders"
          actions={
            <Button variant="ghost" onClick={() => onNavigate('restock')}>
              View all
            </Button>
          }
        >
          {loading ? (
            <Skeleton rows={4} />
          ) : orders.length === 0 ? (
            <EmptyState title="No orders yet" />
          ) : (
            <ul className="list">
              {orders.slice(0, 6).map((order) => {
                const flowIndex = FLOW.indexOf(order.status);
                return (
                  <li key={order.id}>
                    <button
                      type="button"
                      className="list-row"
                      onClick={() => onNavigate('restock', { orderId: order.id })}
                    >
                      <span>
                        <span className="cell-title">{order.order_number}</span>
                        <span className="cell-sub">
                          {order.shop_name} · {formatDate(order.created_at)}
                        </span>
                      </span>
                      <span className="list-end">
                        {order.status !== 'CANCELLED' && (
                          <span className="mini-flow" aria-hidden="true" title={order.status}>
                            {FLOW.map((step, idx) => (
                              <i
                                key={step}
                                className={idx < flowIndex ? 'is-done' : idx === flowIndex ? 'is-now' : ''}
                              />
                            ))}
                          </span>
                        )}
                        <Badge tone={STATUS_TONE[order.status] || 'neutral'}>{order.status}</Badge>
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>
      </div>

      {canViewSupplyChain(user) && <SupplyChainDashboard />}
    </>
  );
}
