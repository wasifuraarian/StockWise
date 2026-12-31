// One invoice: the automatic check, the owner's review and the payments - Mehedi Hasan Somoy (MVC: View)
import { useCallback, useEffect, useRef, useState } from 'react';
import { Badge, Button, Field, Modal, Skeleton, Textarea, formatDate, money, useConfirm, useFeedback } from '../../shared/components/ui';
import { api } from '../../services/client';
import InvoiceStatus from './InvoiceStatus';
import PayInvoiceModal from './PayInvoiceModal';

const METHOD = { BANK_TRANSFER: 'Bank transfer', BKASH: 'bKash' };
const PAYMENT_TONE = { COMPLETED: 'ok', PENDING: 'warn', FAILED: 'danger' };

export default function InvoiceDetailModal({ invoiceId, isOwner, onClose, onChanged }) {
  const [invoice, setInvoice] = useState(null);
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [paying, setPaying] = useState(false);
  const { setError, setNotice } = useFeedback();
  const confirm = useConfirm();
  const closeRef = useRef(onClose);
  closeRef.current = onClose;

  const load = useCallback(async () => {
    try {
      setInvoice(await api.get(`/fleet/invoices/${invoiceId}`));
    } catch (err) {
      setError(err.message);
      closeRef.current();
    }
  }, [invoiceId, setError]);

  useEffect(() => {
    load();
  }, [load]);

  const review = async (decision) => {
    if (note.trim().length < 3) return setError('Write a short reason first (at least 3 characters).');
    setBusy(true);
    try {
      await api.patch(`/fleet/invoices/${invoiceId}/review`, { decision, note: note.trim() });
      setNotice(decision === 'APPROVE' ? 'Invoice approved.' : 'Invoice rejected.');
      setNote('');
      await load();
      onChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    if (!(await confirm(`Delete rejected invoice ${invoice.invoice_number}?`))) return;
    try {
      await api.del(`/fleet/invoices/${invoiceId}`);
      setNotice('Invoice deleted. You can record a corrected one.');
      onChanged();
      onClose();
    } catch (err) {
      setError(err.message);
    }
  };

  if (!invoice) {
    return (
      <Modal title="Invoice" onClose={onClose}>
        <Skeleton rows={4} />
      </Modal>
    );
  }

  const approved = invoice.status === 'APPROVED';
  const canPay = isOwner && approved && Number(invoice.balance) > 0;

  return (
    <>
      <Modal
        title={`${invoice.invoice_number} · ${invoice.supplier_name}`}
        onClose={onClose}
        footer={
          <>
            {invoice.status === 'REJECTED' && <Button variant="danger" onClick={remove}>Delete</Button>}
            <Button variant="ghost" onClick={onClose}>Close</Button>
            {canPay && <Button onClick={() => setPaying(true)}>Pay this invoice</Button>}
          </>
        }
      >
        <div className="detail-head">
          <InvoiceStatus invoice={invoice} />
          <span className="muted">
            Supplier invoice {invoice.supplier_invoice_number} · {invoice.po_number} · dated {formatDate(invoice.invoice_date)} · due {formatDate(invoice.due_date)}
          </span>
        </div>

        <div className="stat-grid">
          <div className="stat"><span className="stat-label">Invoice total</span><strong>{money(invoice.total_amount)}</strong></div>
          {approved && <div className="stat"><span className="stat-label">Paid</span><strong>{money(invoice.paid_amount)}</strong></div>}
          {approved && Number(invoice.credit_applied) > 0 && <div className="stat"><span className="stat-label">Credit from returns</span><strong className="text-ok">{money(invoice.credit_applied)}</strong></div>}
          {approved && <div className="stat"><span className="stat-label">Still to pay</span><strong>{money(invoice.balance)}</strong></div>}
        </div>

        {invoice.status === 'FLAGGED' && (
          <div className="alert alert-error">
            <strong>The automatic check found {invoice.flagged_lines} line(s) that do not match.</strong>
            <ul style={{ margin: '6px 0 0 18px', padding: 0 }}>
              {(invoice.discrepancy_summary || '').split('\n').map((text) => <li key={text}>{text}</li>)}
            </ul>
          </div>
        )}
        {invoice.reviewed_by && (
          <p className="detail-note">
            {invoice.status === 'REJECTED' ? 'Rejected' : 'Approved'} by {invoice.reviewed_by}
            {invoice.reviewed_at ? ` on ${formatDate(invoice.reviewed_at)}` : ''}: {invoice.review_note}
          </p>
        )}
        {invoice.notes && <p className="muted">Note: {invoice.notes}</p>}

        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr><th>Product</th><th className="align-right">On invoice</th><th className="align-right">Ordered</th><th className="align-right">Received</th><th className="align-right">Order price</th><th>Check</th></tr>
            </thead>
            <tbody>
              {invoice.items.map((item) => (
                <tr key={item.id}>
                  <td>{item.product_name}<div className="cell-sub">{item.sku}</div></td>
                  <td className="align-right">{item.quantity} × {money(item.unit_price)}<div className="cell-sub">{money(item.line_total)}</div></td>
                  <td className="align-right">{item.po_quantity}</td>
                  <td className="align-right">{item.received_quantity}</td>
                  <td className="align-right">{item.po_unit_price == null ? '—' : money(item.po_unit_price)}</td>
                  <td>{item.issue ? <span className="text-danger">{item.issue}</span> : <Badge tone="ok">Matches</Badge>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {invoice.status === 'FLAGGED' &&
          (isOwner ? (
            <div style={{ marginTop: 16 }}>
              <Field label="Your decision (reason is required)">
                <Textarea rows={2} maxLength={255} value={note} onChange={(event) => setNote(event.target.value)} placeholder="e.g. Price rise agreed with the supplier by phone" />
              </Field>
              <div className="form-actions">
                <Button variant="danger" disabled={busy} onClick={() => review('REJECT')}>Reject invoice</Button>
                <Button disabled={busy} onClick={() => review('APPROVE')}>Approve anyway</Button>
              </div>
            </div>
          ) : (
            <p className="detail-note">Only the owner can approve or reject a flagged invoice.</p>
          ))}

        {invoice.payments.length > 0 && (
          <>
            <h3 style={{ margin: '18px 0 8px' }}>Payments</h3>
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr><th>Payment</th><th>Method</th><th>Reference</th><th className="align-right">Amount</th><th>Status</th></tr>
                </thead>
                <tbody>
                  {invoice.payments.map((payment) => (
                    <tr key={payment.id}>
                      <td><span className="mono">{payment.payment_number}</span><div className="cell-sub">{payment.paid_at ? formatDate(payment.paid_at) : formatDate(payment.created_at)} · {payment.paid_by}</div></td>
                      <td>{METHOD[payment.method]}{payment.bank_name ? ` · ${payment.bank_name}` : ''}{payment.wallet_number ? ` · ${payment.wallet_number}` : ''}</td>
                      <td className="mono">{payment.reference || '—'}</td>
                      <td className="align-right">{money(payment.amount)}</td>
                      <td>
                        <Badge tone={PAYMENT_TONE[payment.status]}>{payment.status.toLowerCase()}</Badge>
                        {payment.failure_reason && <div className="cell-sub">{payment.failure_reason}</div>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </Modal>

      {paying && (
        <PayInvoiceModal
          invoice={invoice}
          onClose={() => setPaying(false)}
          onPaid={async () => {
            setPaying(false);
            await load();
            onChanged();
          }}
        />
      )}
    </>
  );
}
