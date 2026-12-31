// Supplier Invoices & Payments (Feature 18) - Mehedi Hasan Somoy (MVC: View)
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Button, Card, Chips, EmptyState, SearchBox, Skeleton, Stat, formatDate, money, useFeedback } from '../../shared/components/ui';
import { api } from '../../services/client';
import { useCurrentUser } from '../shared/useCurrentUser';
import InvoiceDetailModal from './InvoiceDetailModal';
import InvoiceStatus from './InvoiceStatus';
import RecordInvoiceModal from './RecordInvoiceModal';
import SupplierStatementModal from './SupplierStatementModal';

const FILTERS = {
  all: () => true,
  flagged: (i) => i.status === 'FLAGGED',
  unpaid: (i) => i.status === 'APPROVED' && Number(i.balance) > 0,
  paid: (i) => i.status === 'APPROVED' && Number(i.balance) <= 0,
  rejected: (i) => i.status === 'REJECTED',
};

export default function InvoicesPanel() {
  const { role } = useCurrentUser();
  const [invoices, setInvoices] = useState([]);
  const [balances, setBalances] = useState([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState('all');
  const [search, setSearch] = useState('');
  const [recording, setRecording] = useState(false);
  const [openId, setOpenId] = useState(null);
  const [statementFor, setStatementFor] = useState(null);
  const { setError } = useFeedback();

  const load = useCallback(async () => {
    try {
      const [invoiceList, balanceList] = await Promise.all([
        api.get('/fleet/invoices'),
        api.get('/fleet/supplier-balances'),
      ]);
      setInvoices(invoiceList);
      setBalances(balanceList);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [setError]);

  useEffect(() => {
    load();
  }, [load]);

  const owed = balances.reduce((sum, b) => sum + Math.max(Number(b.outstanding), 0), 0);
  const overdue = balances.reduce((sum, b) => sum + Number(b.overdue), 0);
  const credit = balances.reduce((sum, b) => sum + Number(b.unapplied_credit), 0);
  const flaggedCount = invoices.filter(FILTERS.flagged).length;

  const shown = useMemo(() => {
    const term = search.trim().toLowerCase();
    return invoices.filter(
      (i) =>
        FILTERS[filter](i) &&
        (!term ||
          [i.invoice_number, i.supplier_invoice_number, i.po_number, i.supplier_name]
            .some((text) => text.toLowerCase().includes(term)))
    );
  }, [invoices, filter, search]);

  const count = (name) => invoices.filter(FILTERS[name]).length;

  if (loading) return <Skeleton rows={5} />;

  return (
    <>
      <div className="stat-grid">
        <Stat label="Owed to suppliers" value={money(owed)} />
        <Stat label="Overdue" tone={overdue > 0 ? 'danger' : undefined} value={money(overdue)} />
        <Stat label="Waiting for review" tone={flaggedCount ? 'warn' : undefined} value={flaggedCount} onClick={() => setFilter('flagged')} active={filter === 'flagged'} />
        <Stat label="Credit with suppliers" tone={credit > 0 ? 'ok' : undefined} value={money(credit)} />
      </div>

      <Card title="Supplier invoices" actions={<Button onClick={() => setRecording(true)}>+ Record invoice</Button>}>
        <div className="toolbar">
          <SearchBox value={search} onChange={setSearch} />
        </div>
        <Chips
          value={filter}
          onChange={setFilter}
          options={[
            { value: 'all', label: 'All', count: invoices.length },
            { value: 'flagged', label: 'Needs review', count: count('flagged') },
            { value: 'unpaid', label: 'To pay', count: count('unpaid') },
            { value: 'paid', label: 'Paid', count: count('paid') },
            { value: 'rejected', label: 'Rejected', count: count('rejected') },
          ]}
        />
        {shown.length === 0 ? (
          <EmptyState
            title="No invoices here"
            description={invoices.length ? 'Try another filter.' : 'Record a supplier invoice to have it checked against its purchase order.'}
          />
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr><th>Invoice</th><th>Supplier</th><th>Dates</th><th className="align-right">Amount</th><th className="align-right">Balance</th><th>Status</th><th /></tr>
              </thead>
              <tbody>
                {shown.map((invoice) => (
                  <tr key={invoice.id}>
                    <td>
                      <strong className="mono">{invoice.invoice_number}</strong>
                      <div className="cell-sub">Supplier no. {invoice.supplier_invoice_number} · {invoice.po_number}</div>
                    </td>
                    <td>{invoice.supplier_name}</td>
                    <td>
                      {formatDate(invoice.invoice_date)}
                      <div className="cell-sub">Due {formatDate(invoice.due_date)}</div>
                    </td>
                    <td className="align-right">{money(invoice.total_amount)}</td>
                    <td className="align-right">{invoice.status === 'APPROVED' ? money(invoice.balance) : '—'}</td>
                    <td><InvoiceStatus invoice={invoice} /></td>
                    <td className="align-right">
                      <Button variant="ghost" onClick={() => setOpenId(invoice.id)}>
                        {invoice.status === 'FLAGGED' && role === 'OWNER' ? 'Review' : 'Open'}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card title="What we owe each supplier">
        {balances.length === 0 ? (
          <EmptyState title="No supplier activity yet" description="Balances appear after an invoice is approved or goods are returned." />
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Supplier</th><th className="align-right">Invoiced</th><th className="align-right">Paid</th>
                  <th className="align-right">Returned</th><th className="align-right">Outstanding</th><th className="align-right">Overdue</th><th />
                </tr>
              </thead>
              <tbody>
                {balances.map((b) => (
                  <tr key={b.supplier_id}>
                    <td>
                      <strong>{b.supplier_name}</strong>
                      <div className="cell-sub">{b.payment_terms}{b.pending_review > 0 ? ` · ${money(b.pending_review)} awaiting review` : ''}</div>
                    </td>
                    <td className="align-right">{money(b.invoiced)}</td>
                    <td className="align-right">{money(b.paid)}</td>
                    <td className="align-right">{money(b.credits)}</td>
                    <td className="align-right">
                      <strong className={Number(b.outstanding) < 0 ? 'text-ok' : ''}>
                        {Number(b.outstanding) < 0 ? `${money(-b.outstanding)} credit` : money(b.outstanding)}
                      </strong>
                    </td>
                    <td className={`align-right ${Number(b.overdue) > 0 ? 'text-danger' : ''}`}>{money(b.overdue)}</td>
                    <td className="align-right">
                      <Button variant="ghost" onClick={() => setStatementFor(b.supplier_id)}>Statement</Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {recording && (
        <RecordInvoiceModal
          onClose={() => setRecording(false)}
          onSaved={(invoice) => {
            setRecording(false);
            load();
            setOpenId(invoice.id);
          }}
        />
      )}
      {openId && <InvoiceDetailModal invoiceId={openId} isOwner={role === 'OWNER'} onClose={() => setOpenId(null)} onChanged={load} />}
      {statementFor && <SupplierStatementModal supplierId={statementFor} onClose={() => setStatementFor(null)} onOpenInvoice={(id) => { setStatementFor(null); setOpenId(id); }} />}
    </>
  );
}
