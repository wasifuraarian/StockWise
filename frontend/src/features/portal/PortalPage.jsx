import { Card, PageHeader } from '../../shared/components/ui';
import { ROLE_LABELS } from '../../shared/permissions';
import { useAuth } from '../auth/AuthProvider';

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

  return (
    <>
      <PageHeader title={`${ROLE_LABELS[role] || 'Partner'} portal`} />
      <Card>
        <div style={{ padding: 20 }}>
          <p style={{ marginTop: 0 }}>
            Welcome, <strong>{user?.full_name}</strong>.
          </p>
          {portal ? (
            <>
              <p>{portal.intro}</p>
              <p className="muted">Planned for this account:</p>
              <ul>
                {portal.items.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </>
          ) : (
            <p>This account has no portal yet.</p>
          )}
        </div>
      </Card>
    </>
  );
}
