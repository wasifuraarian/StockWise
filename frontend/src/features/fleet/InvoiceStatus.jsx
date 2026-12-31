// Shared look for an invoice's state - Mehedi Hasan Somoy (MVC: View)
import { Badge } from '../../shared/components/ui';

export const toCents = (value) => Math.round(Number(value || 0) * 100);
export const todayISO = () => new Date().toLocaleDateString('en-CA'); // local YYYY-MM-DD

export default function InvoiceStatus({ invoice }) {
  if (invoice.status === 'FLAGGED') return <Badge tone="warn">Needs review</Badge>;
  if (invoice.status === 'REJECTED') return <Badge tone="danger">Rejected</Badge>;
  const paid = { PAID: ['ok', 'Paid'], PARTIALLY_PAID: ['info', 'Partly paid'], UNPAID: ['neutral', 'Unpaid'] }[invoice.payment_status];
  return (
    <>
      <Badge tone={paid?.[0] || 'neutral'}>{paid?.[1] || 'Approved'}</Badge>
      {invoice.is_overdue && <Badge tone="danger">Overdue</Badge>}
    </>
  );
}
