import { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Chips, EmptyState, PageHeader, Select, Skeleton, Stat, Card, useFeedback } from '../../shared/components/ui';
import { api } from '../../services/client';
import { useAuth } from '../auth/AuthProvider';
import { canEditBatches, canEditThresholds, canViewAlertSetup } from '../../shared/permissions';
import BatchesPanel from './BatchesPanel';
import ThresholdsPanel from './ThresholdsPanel';
import './alerts.css';

const TYPE_LABELS = {
  LOW_STOCK: 'Low stock', OUT_OF_STOCK: 'Out of stock',
  EXPIRING: 'Expiring soon', EXPIRED: 'Expired',
};
const dateLabel = (value) => value ? new Date(`${value}T00:00:00`).toLocaleDateString() : '—';

export default function AlertsPage({ onNavigate }) {
  const { setError, setNotice } = useFeedback();
  const { user } = useAuth();
  const [tab, setTab] = useState('inbox');
  const [alerts, setAlerts] = useState([]);
  const [summary, setSummary] = useState(null);
  const [type, setType] = useState('');
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [includeResolved, setIncludeResolved] = useState(false);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async (showLoading = true) => {
    if (showLoading) setLoading(true);
    try {
      const query = new URLSearchParams();
      if (type) query.set('alert_type', type);
      if (unreadOnly) query.set('unread_only', 'true');
      if (includeResolved) query.set('include_resolved', 'true');
      const counts = await api.get('/alerts/summary');
      const items = await api.get(`/alerts${query.size ? `?${query.toString()}` : ''}`);
      setAlerts(items);
      setSummary(counts);
    } catch (error) {
      setError(error.message);
    } finally {
      setLoading(false);
    }
  }, [type, unreadOnly, includeResolved, setError]);

  useEffect(() => {
    load();
    const timer = window.setInterval(() => load(false), 60000);
    return () => window.clearInterval(timer);
  }, [load]);

  const markRead = async (id) => {
    try {
      await api.patch(`/alerts/${id}/read`, {});
      await load(false);
    } catch (error) { setError(error.message); }
  };

  const markAllRead = async () => {
    try {
      await api.patch('/alerts/read-all', {});
      await load(false);
      setNotice('All active alerts marked as read.');
    } catch (error) { setError(error.message); }
  };

  return (
    <>
      <PageHeader title="Low Stock & Expiry Alerts" actions={<Button variant="secondary" onClick={() => load()}>Refresh</Button>} />
      <div className="stat-grid">
        <Stat label="Active alerts" value={summary?.total ?? '—'} />
        <Stat label="Unread" tone={summary?.unread ? 'danger' : 'ok'} value={summary?.unread ?? '—'} />
        <Stat label="Low / out of stock" tone={(summary?.low_stock ?? 0) + (summary?.out_of_stock ?? 0) ? 'warn' : ''} value={(summary?.low_stock ?? 0) + (summary?.out_of_stock ?? 0)} />
        <Stat label="Expiry warnings" tone={(summary?.expiring ?? 0) + (summary?.expired ?? 0) ? 'warn' : ''} value={(summary?.expiring ?? 0) + (summary?.expired ?? 0)} />
      </div>
      {canViewAlertSetup(user) && (
        <div className="alert-tabs">
          <Chips
            value={tab}
            onChange={setTab}
            options={[
              { value: 'inbox', label: 'Alert inbox' },
              { value: 'thresholds', label: 'Minimum stock per location' },
              { value: 'batches', label: 'Batches & expiry' },
            ]}
          />
        </div>
      )}
      {tab === 'thresholds' && canViewAlertSetup(user) && (
        <ThresholdsPanel canEdit={canEditThresholds(user)} onChanged={() => load(false)} />
      )}
      {tab === 'batches' && canViewAlertSetup(user) && (
        <BatchesPanel canEdit={canEditBatches(user)} onChanged={() => load(false)} />
      )}
      {tab === 'inbox' && (
      <Card title="Alert inbox" actions={<Button variant="secondary" disabled={!summary?.unread} onClick={markAllRead}>Mark all read</Button>}>
        <div className="alert-filters">
          <Select value={type} onChange={(event) => setType(event.target.value)}>
            <option value="">All alert types</option>
            {Object.entries(TYPE_LABELS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </Select>
          <label className="alert-check"><input type="checkbox" checked={unreadOnly} onChange={(event) => setUnreadOnly(event.target.checked)} /> Unread only</label>
          <label className="alert-check"><input type="checkbox" checked={includeResolved} onChange={(event) => setIncludeResolved(event.target.checked)} /> Include resolved</label>
        </div>
        {loading ? <Skeleton rows={5} /> : alerts.length === 0 ? (
          <EmptyState title="No matching alerts" description="Stock quantities and tracked expiry dates are checked automatically." />
        ) : (
          <div className="alert-list">
            {alerts.map((alert) => (
              <article className={`alert-item ${alert.is_read ? 'is-read' : 'is-unread'} ${!alert.is_active ? 'is-resolved' : ''}`} key={alert.id}>
                <div className="alert-item-main">
                  <div className="alert-item-heading">
                    <strong>{alert.title}</strong>
                    <Badge tone={alert.severity === 'CRITICAL' ? 'danger' : 'warn'}>{TYPE_LABELS[alert.alert_type]}</Badge>
                    {!alert.is_active && <Badge tone="neutral">Resolved</Badge>}
                    {!alert.is_read && <Badge tone="info">New</Badge>}
                  </div>
                  <p>{alert.message}</p>
                  <small>{alert.product_sku} · {alert.location_name} · {alert.expiry_date ? `Expiry: ${dateLabel(alert.expiry_date)}` : `Stock: ${alert.current_quantity} / reorder at ${alert.threshold_quantity}`}</small>
                </div>
                <div className="alert-item-actions">
                  <Button variant="ghost" onClick={() => onNavigate('products', { search: alert.product_sku })}>View product</Button>
                  {alert.is_active && !alert.is_read && <Button variant="secondary" onClick={() => markRead(alert.id)}>Mark read</Button>}
                </div>
              </article>
            ))}
          </div>
        )}
      </Card>
      )}
    </>
  );
}
