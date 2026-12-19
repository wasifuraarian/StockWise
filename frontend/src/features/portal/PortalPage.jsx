import { Badge, Card, PageHeader } from '../../shared/components/ui';
import { ROLE_LABELS } from '../../shared/permissions';
import { useAuth } from '../auth/AuthProvider';
import DriverPortal from '../fleet/DriverPortal';

// What each outside role will be able to do once its module is built
// (Supplier Portal with Chat, Shipment Tracking & Delivery Planning).
const PORTALS = {
  SUPPLIER: {
    intro: 'Your supplier portal. Quotation requests, purchase orders and invoices will appear here.',
    items: [
      'Reply to quotation requests with your price and delivery date',
      'View purchase orders and update delivery schedules',
      'Upload invoices',
      'Chat with the warehouse about a specific order',
    ],
  },
  DRIVER: {
    intro: 'Your delivery panel. Your daily schedule and shipments will appear here.',
    items: [
      'See today\'s deliveries and the vehicle assigned to you',
      'Update each shipment: Packed, Dispatched, In Transit, Delivered',
    ],
  },
};

export default function PortalPage() {
  const { user } = useAuth();
  const role = (user?.role || '').toUpperCase();
  const portal = PORTALS[role];
  const roleTitle = ROLE_LABELS[role] || 'Partner';

  return (
    <>
      <PageHeader title={`${roleTitle} portal`} />
      <div className="portal-grid">
        <div className="portal-badge-card">
          <div>
            <span className="pulse-eyebrow">Partner Pass</span>
            <h2 style={{ marginTop: 8, fontSize: 22, color: '#fcfbf8' }}>
              Welcome, {user?.full_name}
            </h2>
            <p style={{ marginTop: 8, color: '#b4b9b2', fontSize: 14, lineHeight: 1.55 }}>
              {portal ? portal.intro : 'This account has no portal yet.'}
            </p>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10 }}>
            <span className="mono" style={{ fontSize: 12, color: '#9ba09a' }}>{user?.email}</span>
            <Badge tone="info">{roleTitle}</Badge>
          </div>
        </div>

        <Card title="Planned for this account">
          {portal ? (
            <ul className="portal-list">
              {portal.items.map((item, index) => (
                <li key={item}>
                  <span className="portal-num">{String(index + 1).padStart(2, '0')}</span>
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">No partner capabilities configured for this role.</p>
          )}
        </Card>
      </div>
      {role === 'DRIVER' && <DriverPortal />}
    </>
  );
}
