// A driver's own profile, vehicle and upcoming delivery plan - Mehedi Hasan Somoy (MVC: View)
import { Badge, Card, EmptyState, Stat, formatDate } from '../../shared/components/ui';

const tone = { ACTIVE: 'ok', ON_LEAVE: 'warn', INACTIVE: 'neutral' };

const Fact = ({ label, children }) => (
  <div>
    <div className="muted" style={{ fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.04em' }}>{label}</div>
    <div style={{ marginTop: 2 }}>{children || '-'}</div>
  </div>
);

export default function DriverProfile({ profile }) {
  const expiring = profile.license_expiry && new Date(profile.license_expiry) < new Date(Date.now() + 30 * 864e5);
  const { vehicle } = profile;

  return (
    <>
      <Card title="My profile" actions={<Badge tone={tone[profile.status] || 'neutral'}>{profile.status.replace('_', ' ')}</Badge>}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))', gap: 18 }}>
          <Fact label="Name">{profile.full_name}</Fact>
          <Fact label="Phone">{profile.phone}</Fact>
          <Fact label="Email">{profile.email}</Fact>
          <Fact label="Licence">{profile.license_number}</Fact>
          <Fact label="Licence expires">
            {formatDate(profile.license_expiry)} {expiring && <Badge tone="warn">Renew soon</Badge>}
          </Fact>
          <Fact label="My vehicle">
            {vehicle ? `${vehicle.plate_number} · ${vehicle.model} · ${vehicle.capacity_kg} kg` : 'No vehicle assigned yet'}
          </Fact>
        </div>
      </Card>

      <div className="stat-grid">
        <Stat label="Today's deliveries" value={profile.today_total} />
        <Stat label="On the road" value={profile.today_on_road} />
        <Stat label="Delivered today" tone="ok" value={profile.today_delivered} />
        <Stat label="Planned in total" value={profile.upcoming.length} />
      </div>

      <Card title="My delivery plan">
        {profile.upcoming.length === 0 ? (
          <EmptyState title="Nothing planned for you yet" />
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr><th>Date</th><th>Shipment</th><th>Status</th></tr>
              </thead>
              <tbody>
                {profile.upcoming.map((shipment) => (
                  <tr key={shipment.id}>
                    <td>{formatDate(shipment.delivery_date)}</td>
                    <td>
                      <strong className="mono">{shipment.shipment_number}</strong>
                      <div className="cell-sub">{shipment.origin} → {shipment.destination} · {shipment.weight_kg} kg</div>
                    </td>
                    <td><Badge tone="info">{shipment.status.replace('_', ' ')}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}
