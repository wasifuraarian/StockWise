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
          variant="ghost"
          disabled={!unread}
          onClick={() => run(() => api.patch(`/fleet/shipments/notifications/read-all${locationId ? `?location_id=${locationId}` : ''}`))}
        >
          Mark all read
        </Button>
      }
    >
      <Select value={locationId} onChange={(event) => setLocationId(event.target.value)}>
        <option value="">All receiving locations</option>
        {locations.map((location) => (
          <option key={location.id} value={location.id}>{location.name}</option>
        ))}
      </Select>

      {shown.length === 0 ? (
        <EmptyState title="No notifications" />
      ) : (
        <div className="table-wrap">
          <table className="table">
            <tbody>
              {shown.map((item) => (
                <tr key={item.id} style={{ fontWeight: item.is_read ? 400 : 600 }}>
                  <td>
                    {item.message}
                    <div className="cell-sub">
                      To {item.location_name} · {new Date(item.created_at).toLocaleString()}
                    </div>
                  </td>
                  <td className="align-right">
                    {item.is_read ? (
                      <Badge tone="neutral">Read</Badge>
                    ) : (
                      <Button variant="ghost" onClick={() => run(() => api.patch(`/fleet/shipments/notifications/${item.id}/read`))}>
                        Mark read
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
