// One supplier's account: invoices, credit from returns and what is still owed - Mehedi Hasan Somoy (MVC: View)
import { useEffect, useRef, useState } from 'react';
import { Badge, Button, Modal, Skeleton, formatDate, money, useFeedback } from '../../shared/components/ui';
import { api } from '../../services/client';
import InvoiceStatus from './InvoiceStatus';

export default function SupplierStatementModal({ supplierId, onClose, onOpenInvoice }) {
  const [data, setData] = useState(null);
  const { setError } = useFeedback();
  const closeRef = useRef(onClose);
  closeRef.current = onClose;

  useEffect(() => {
    api.get(`/fleet/supplier-balances/${supplierId}`).then(setData).catch((err) => { setError(err.message); closeRef.current(); });
  }, [supplierId, setError]);

  if (!data) return <Modal title="Supplier statement" onClose={onClose}><Skeleton rows={4} /></Modal>;
  const { balance, invoices, returns } = data;
  const outstanding = Number(balance.outstanding);

  return (
    <Modal title={`${balance.supplier_name} · statement`} onClose={onClose} footer={<Button variant="ghost" onClick={onClose}>Close</Button>}>
      <div className="stat-grid">
        <div className="stat"><span className="stat-label">Invoiced</span><strong>{money(balance.invoiced)}</strong></div>
        <div className="stat"><span className="stat-label">Paid</span><strong>{money(balance.paid)}</strong></div>
        <div className="stat"><span className="stat-label">Returned goods</span><strong>{money(balance.credits)}</strong></div>
        <div className="stat"><span className="stat-label">{outstanding < 0 ? 'Credit with supplier' : 'Outstanding'}</span><strong className={outstanding < 0 ? 'text-ok' : ''}>{money(Math.abs(outstanding))}</strong></div>
      </div>
      <p className="muted">Payment terms: {balance.payment_terms}. Returned goods reduce the oldest unpaid invoices first.</p>

      <h3 style={{ margin: '14px 0 8px' }}>Invoices</h3>
      {invoices.length === 0 ? <p className="muted">No invoices yet.</p> : (
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>Invoice</th><th>Due</th><th className="align-right">Total</th><th className="align-right">Paid</th><th className="align-right">Credit</th><th className="align-right">Balance</th><th>Status</th></tr></thead>
            <tbody>
              {invoices.map((i) => (
                <tr key={i.id}>
                  <td><button type="button" className="btn btn-ghost" onClick={() => onOpenInvoice(i.id)}>{i.invoice_number}</button></td>
                  <td>{formatDate(i.due_date)}</td>
                  <td className="align-right">{money(i.total_amount)}</td>
                  <td className="align-right">{i.status === 'APPROVED' ? money(i.paid_amount) : '—'}</td>
                  <td className="align-right">{i.status === 'APPROVED' ? money(i.credit_applied) : '—'}</td>
                  <td className="align-right">{i.status === 'APPROVED' ? money(i.balance) : '—'}</td>
                  <td><InvoiceStatus invoice={i} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <h3 style={{ margin: '18px 0 8px' }}>Returned goods (credit)</h3>
      {returns.length === 0 ? <p className="muted">Nothing returned.</p> : (
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>Return</th><th>Reason</th><th>Items</th><th className="align-right">Credit</th></tr></thead>
            <tbody>
              {returns.map((r) => (
                <tr key={r.id}>
                  <td><span className="mono">{r.return_number}</span><div className="cell-sub">{formatDate(r.returned_at)} · {r.location_name}</div></td>
                  <td><Badge tone={r.reason === 'EXPIRED' ? 'warn' : 'danger'}>{r.reason.toLowerCase()}</Badge></td>
                  <td>{r.items.map((i) => `${i.product_name} ×${i.quantity}`).join(', ')}</td>
                  <td className="align-right">{money(r.total_amount)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Modal>
  );
}
