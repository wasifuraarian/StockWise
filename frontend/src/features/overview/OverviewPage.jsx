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

const STATUS_TONE = { PENDING: 'warn', APPROVED: 'info', ORDERED: 'info', RECEIVED: 'ok', CANCELLED: 'neutral' };

export default function OverviewPage({ onNavigate }) {
  const { setError } = useFeedback();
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
        <Skeleton rows={3} />
      ) : (
        <div className="stat-grid">
          <Stat label="Active products" value={summary?.total_products ?? 0} onClick={() => onNavigate('products')} />
          <Stat label="Low stock" tone="warn" value={summary?.low_stock ?? 0} onClick={() => onNavigate('products', { lowStock: true })} />
          <Stat label="Out of stock" tone="danger" value={summary?.out_of_stock ?? 0} onClick={() => onNavigate('products', { lowStock: true })} />
          <Stat label="Units on hand" value={summary?.total_units ?? 0} onClick={() => onNavigate('stock')} />
          <Stat label="Open orders" value={openOrders.length} onClick={() => onNavigate('restock')} />
          <Stat label="Active alerts" tone={alertSummary?.unread ? 'danger' : 'ok'} value={alertSummary?.total ?? 0} onClick={() => onNavigate('alerts')} />
        </div>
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
              {orders.slice(0, 6).map((order) => (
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
                      <Badge tone={STATUS_TONE[order.status] || 'neutral'}>{order.status}</Badge>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}
