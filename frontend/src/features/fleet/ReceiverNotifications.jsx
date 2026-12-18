// Notifications for the receiving warehouse or shop - Mehedi Hasan Somoy (MVC: View)
import { useState } from 'react';
import { Badge, Button, Card, EmptyState, Select, useFeedback } from '../../shared/components/ui';
import { api } from '../../services/client';

export default function ReceiverNotifications({ locations, notifications, onChanged }) {
  const [locationId, setLocationId] = useState('');
  const { setError } = useFeedback();

  const shown = notifications.filter((item) => !locationId || String(item.location_id) === locationId);
  const unread = shown.filter((item) => !item.is_read).length;

  const run = async (request) => {
    try {
      await request();
      await onChanged();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <Card
      title="Receiver notifications"
      actions={
        <Button
          variant="secondary"
          disabled={!unread}
          onClick={() => run(() => api.patch(`/fleet/shipments/notifications/read-all${locationId ? `?location_id=${locationId}` : ''}`))}
        >
          Mark all read
        </Button>
      }
    >
      <div className="toolbar">
        <Select value={locationId} onChange={(event) => setLocationId(event.target.value)} style={{ maxWidth: 280 }}>
          <option value="">All receiving locations</option>
          {locations.map((location) => (
            <option key={location.id} value={location.id}>{location.name}</option>
          ))}
        </Select>
      </div>

      {shown.length === 0 ? (
        <EmptyState title="No notifications" />
      ) : (
        <div className="alert-list">
          {shown.map((item) => (
            <article key={item.id} className={`alert-item ${item.is_read ? 'is-read' : 'is-unread'}`}>
              <div className="alert-item-main">
                <div className="alert-item-heading">
                  <strong style={{ fontWeight: item.is_read ? 500 : 700 }}>{item.message}</strong>
                  {!item.is_read && <Badge tone="info">New</Badge>}
                </div>
                <small>
                  To {item.location_name} · {new Date(item.created_at).toLocaleString()}
                </small>
              </div>
              <div className="alert-item-actions">
                {item.is_read ? (
                  <Badge tone="neutral">Read</Badge>
                ) : (
                  <Button variant="secondary" onClick={() => run(() => api.patch(`/fleet/shipments/notifications/${item.id}/read`))}>
                    Mark read
                  </Button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </Card>
  );
}
