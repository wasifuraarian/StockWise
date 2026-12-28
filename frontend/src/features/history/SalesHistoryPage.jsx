import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Badge,
  Button,
  Card,
  Chips,
  EmptyState,
  Field,
  Input,
  Modal,
  PageHeader,
  SearchBox,
  Select,
  Skeleton,
  Stat,
  Textarea,
  Th,
  money,
  useFeedback,
  useSort,
} from '../../shared/components/ui';
import { api } from '../../services/client';
import { canProcessReturn } from '../../shared/permissions';
import { useAuth } from '../auth/AuthProvider';
import { fmtDateTime, openPrintableHtml, swApi } from '../shared/swApi';
import './history.css';

// Feature 4 - Sales History & Customer Returns.
// Search old sales by date, cashier, customer or invoice, reprint receipts and process returns.

const REFUND_METHODS = ['CASH', 'CARD', 'MOBILE'];
const RETURN_TONE = { NONE: 'neutral', PARTIAL: 'warn', FULL: 'danger' };
const RETURN_LABEL = { NONE: 'No returns', PARTIAL: 'Part returned', FULL: 'Fully returned' };

const isoDay = (date) => {
  const pad = (n) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
};
const daysAgo = (n) => {
  const d = new Date();
  d.setDate(d.getDate() - n);
  return isoDay(d);
};

const PRESETS = [
  { value: 'today', label: 'Today' },
  { value: '7', label: 'Last 7 days' },
  { value: '30', label: 'Last 30 days' },
  { value: 'all', label: 'All time' },
  { value: 'custom', label: 'Custom' },
];

const query = (params) => {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== '' && value !== null && value !== undefined) qs.set(key, String(value));
  });
  const text = qs.toString();
  return text ? `?${text}` : '';
};

async function printHtml(path) {
  const html = await swApi.getText(path);
  openPrintableHtml(html);
}

/* ------------------------------------------------------------------ */
/* Return dialog                                                       */
/* ------------------------------------------------------------------ */
function ReturnDialog({ sale, onClose, onDone }) {
  const { setError, setNotice } = useFeedback();
  const [lines, setLines] = useState(null);
  const [qty, setQty] = useState({});
  const [method, setMethod] = useState('CASH');
  const [reason, setReason] = useState('');
  const [notes, setNotes] = useState('');
  const [saving, setSaving] = useState(false);
  const [created, setCreated] = useState(null);

  useEffect(() => {
    let active = true;
    api
      .get(`/returns/sale/${sale.id}`)
      .then((data) => active && setLines(data.lines))
      .catch((err) => {
        setError(err.message);
        onClose();
      });
    return () => {
      active = false;
    };
  }, [sale.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const chosen = useMemo(
    () =>
      (lines || [])
        .map((line) => ({ line, quantity: Math.min(line.returnable, Math.floor(Number(qty[line.sale_item_id]) || 0)) }))
        .filter((entry) => entry.quantity > 0),
    [lines, qty]
  );
  const preview = chosen.reduce((sum, entry) => sum + entry.quantity * entry.line.unit_refund, 0);

  const setLineQty = (line, value) => {
    const n = Math.max(0, Math.min(line.returnable, Math.floor(Number(value) || 0)));
    setQty((current) => ({ ...current, [line.sale_item_id]: value === '' ? '' : String(n) }));
  };

  const submit = async (event) => {
    event.preventDefault();
    if (chosen.length === 0) {
      setError('Enter how many units are coming back for at least one item.');
      return;
    }
    setSaving(true);
    try {
      const result = await api.post('/returns', {
        sale_id: sale.id,
        items: chosen.map((entry) => ({ sale_item_id: entry.line.sale_item_id, quantity: entry.quantity })),
        refund_method: method,
        reason: reason.trim(),
        notes: notes.trim() || null,
      });
      setCreated(result);
      setNotice(`${result.return_number} saved. Stock updated.`);
      onDone();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  if (created) {
    return (
      <Modal title={`Return ${created.return_number}`} small onClose={onClose}>
        <div className="return-done">
          <span className="tick" aria-hidden="true">✓</span>
          <strong>
            Refund {money(created.refund_amount)} by {created.refund_method.toLowerCase()}
          </strong>
          <span className="muted">
            {created.total_units} unit(s) went back into stock at {created.location_name}.
          </span>
          <div className="form-actions">
            <Button onClick={() => printHtml(`/returns/${created.id}/receipt`).catch((e) => setError(e.message))}>
              Print return slip
            </Button>
            <Button variant="ghost" onClick={onClose}>
              Done
            </Button>
          </div>
        </div>
      </Modal>
    );
  }

  return (
    <Modal title={`Return items · ${sale.invoice_number}`} onClose={onClose}>
      {lines === null ? (
        <Skeleton rows={3} />
      ) : (
        <form onSubmit={submit} className="form-stack">
          <p className="muted">
            Sold at {sale.location_name} to {sale.customer_name || 'a walk-in customer'}. Returned units are added
            back to this branch&apos;s stock automatically.
          </p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Product</th>
                  <th className="align-right">Sold</th>
                  <th className="align-right">Returned</th>
                  <th className="align-right">Return now</th>
                </tr>
              </thead>
              <tbody>
                {lines.map((line) => (
                  <tr key={line.sale_item_id}>
                    <td>
                      <div className="cell-title">{line.product_name}</div>
                      <div className="cell-sub">{line.sku}</div>
                    </td>
                    <td className="align-right mono">{line.sold}</td>
                    <td className="align-right mono">{line.returned}</td>
                    <td className="align-right">
                      <Input
                        className="return-qty"
                        type="number"
                        min="0"
                        max={line.returnable}
                        step="1"
                        disabled={line.returnable === 0}
                        placeholder={line.returnable === 0 ? '—' : '0'}
                        value={qty[line.sale_item_id] ?? ''}
                        onChange={(event) => setLineQty(line, event.target.value)}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="form-grid">
            <Field label="Refund method">
              <Select value={method} onChange={(event) => setMethod(event.target.value)}>
                {REFUND_METHODS.map((m) => (
                  <option key={m} value={m}>
                    {m.charAt(0) + m.slice(1).toLowerCase()}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Reason for the return">
              <Input
                required
                minLength={3}
                maxLength={255}
                placeholder="e.g. Damaged, wrong item"
                value={reason}
                onChange={(event) => setReason(event.target.value)}
              />
            </Field>
          </div>
          <Field label="Notes (optional)">
            <Textarea rows={2} maxLength={1000} value={notes} onChange={(event) => setNotes(event.target.value)} />
          </Field>

          <div className="refund-box">
            <span>
              <span className="field-label">Estimated refund</span>
              <div className="muted">Includes the customer&apos;s share of the bill discount and VAT.</div>
            </span>
            <strong>{money(preview)}</strong>
          </div>

          <div className="form-actions">
            <Button type="submit" disabled={saving || chosen.length === 0}>
              {saving ? 'Saving…' : 'Confirm return & refund'}
            </Button>
            <Button variant="ghost" onClick={onClose}>
              Cancel
            </Button>
          </div>
        </form>
      )}
    </Modal>
  );
}

/* ------------------------------------------------------------------ */
/* Sale detail dialog                                                  */
/* ------------------------------------------------------------------ */
function SaleDetail({ sale, canReturn, onClose, onReturn }) {
  const { setError } = useFeedback();
  const [lines, setLines] = useState([]);
  const [returns, setReturns] = useState([]);

  useEffect(() => {
    let active = true;
    Promise.all([api.get(`/returns/sale/${sale.id}`), api.get(`/returns?sale_id=${sale.id}&limit=100`)])
      .then(([data, list]) => {
        if (!active) return;
        setLines(data.lines);
        setReturns(list);
      })
      .catch((err) => setError(err.message));
    return () => {
      active = false;
    };
  }, [sale.id, sale.returned_units]); // eslint-disable-line react-hooks/exhaustive-deps

  const returnedBy = Object.fromEntries(lines.map((l) => [l.sale_item_id, l.returned]));
  const canStart = canReturn && sale.status === 'COMPLETED' && sale.return_status !== 'FULL';

  return (
    <Modal title={`${sale.invoice_number} · ${sale.location_name}`} onClose={onClose}>
      <div className="detail-head">
        <Badge tone={sale.status === 'VOIDED' ? 'danger' : 'ok'}>{sale.status}</Badge>
        {sale.return_status !== 'NONE' && (
          <Badge tone={RETURN_TONE[sale.return_status]}>{RETURN_LABEL[sale.return_status]}</Badge>
        )}
        <span className="mono">{money(sale.total_amount)}</span>
      </div>

      <div className="detail-grid">
        <div>
          <span className="field-label">Date</span>
          <span className="value">{fmtDateTime(sale.created_at)}</span>
        </div>
        <div>
          <span className="field-label">Cashier</span>
          <span className="value">{sale.cashier_name}</span>
        </div>
        <div>
          <span className="field-label">Customer</span>
          <span className="value">{sale.customer_name || 'Walk-in'}</span>
        </div>
        <div>
          <span className="field-label">Payment</span>
          <span className="value">{sale.payment_summary}</span>
        </div>
      </div>
      {sale.status === 'VOIDED' && (
        <p className="detail-note">
          Voided by {sale.voided_by}: {sale.void_reason}
        </p>
      )}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Product</th>
              <th className="align-right">Qty</th>
              <th className="align-right">Returned</th>
              <th className="align-right">Unit price</th>
              <th className="align-right">Total</th>
            </tr>
          </thead>
          <tbody>
            {sale.items.map((item) => (
              <tr key={item.id}>
                <td>
                  <div className="cell-title">{item.product_name}</div>
                  <div className="cell-sub">{item.sku}</div>
                </td>
                <td className="align-right mono">{item.quantity}</td>
                <td className="align-right mono">{returnedBy[item.id] || 0}</td>
                <td className="align-right mono">{money(item.unit_price)}</td>
                <td className="align-right mono">{money(item.line_total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="detail-grid" style={{ marginTop: 12 }}>
        <div>
          <span className="field-label">Subtotal</span>
          <span className="value mono">{money(sale.subtotal)}</span>
        </div>
        <div>
          <span className="field-label">Discount</span>
          <span className="value mono">{money(sale.discount_amount)}</span>
        </div>
        <div>
          <span className="field-label">VAT ({sale.vat_rate}%)</span>
          <span className="value mono">{money(sale.vat_amount)}</span>
        </div>
        <div>
          <span className="field-label">Refunded so far</span>
          <span className="value mono">{money(sale.returned_amount)}</span>
        </div>
      </div>

      {returns.length > 0 && (
        <>
          <span className="field-label section-label">Returns on this sale</span>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Return</th>
                  <th>Date</th>
                  <th>Items</th>
                  <th className="align-right">Refund</th>
                  <th className="align-right">Slip</th>
                </tr>
              </thead>
              <tbody>
                {returns.map((r) => (
                  <tr key={r.id}>
                    <td className="mono">{r.return_number}</td>
                    <td>
                      {fmtDateTime(r.created_at)}
                      <div className="cell-sub">{r.processed_by_name}</div>
                    </td>
                    <td className="muted">{r.items.map((i) => `${i.product_name} × ${i.quantity}`).join(', ')}</td>
                    <td className="align-right mono">
                      {money(r.refund_amount)}
                      <div className="cell-sub">{r.refund_method}</div>
                    </td>
                    <td className="align-right">
                      <Button variant="ghost" onClick={() => printHtml(`/returns/${r.id}/receipt`).catch((e) => setError(e.message))}>
                        Reprint
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      <div className="status-actions">
        <span className="field-label">Actions</span>
        <div className="row-actions">
          <Button
            variant="secondary"
            onClick={() => printHtml(`/sales/${sale.id}/receipt?format=html`).catch((e) => setError(e.message))}
          >
            Reprint receipt
          </Button>
          {canStart && <Button onClick={onReturn}>Process return</Button>}
        </div>
      </div>
    </Modal>
  );
}

/* ------------------------------------------------------------------ */
/* Page                                                                */
/* ------------------------------------------------------------------ */
export default function SalesHistoryPage() {
  const { user } = useAuth();
  const canReturn = canProcessReturn(user);
  const { setError } = useFeedback();
  const sorter = useSort({ key: 'created_at', dir: 'desc' });
  const returnSorter = useSort({ key: 'created_at', dir: 'desc' });

  const [tab, setTab] = useState('sales');
  const [preset, setPreset] = useState('30');
  const [from, setFrom] = useState(daysAgo(30));
  const [to, setTo] = useState(isoDay(new Date()));
  const [search, setSearch] = useState('');
  const [cashier, setCashier] = useState('');
  const [locationId, setLocationId] = useState('');
  const [status, setStatus] = useState('');
  const [method, setMethod] = useState('');

  const [sales, setSales] = useState([]);
  const [returns, setReturns] = useState([]);
  const [cashiers, setCashiers] = useState([]);
  const [locations, setLocations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [detail, setDetail] = useState(null);
  const [returnFor, setReturnFor] = useState(null);

  const choosePreset = (value) => {
    setPreset(value);
    if (value === 'today') {
      setFrom(isoDay(new Date()));
      setTo(isoDay(new Date()));
    } else if (value === '7' || value === '30') {
      setFrom(daysAgo(Number(value)));
      setTo(isoDay(new Date()));
    } else if (value === 'all') {
      setFrom('');
      setTo('');
    }
  };

  useEffect(() => {
    Promise.all([api.get('/sales/cashiers'), api.get('/sales/config')])
      .then(([people, config]) => {
        setCashiers(people);
        setLocations(config.locations || []);
      })
      .catch((err) => setError(err.message));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const common = { date_from: from, date_to: to, location_id: locationId, search: search.trim() };
      const [saleRows, returnRows] = await Promise.all([
        api.get(
          `/sales${query({ ...common, cashier_user_id: cashier, status, payment_method: method, limit: 500 })}`
        ),
        api.get(`/returns${query({ ...common, limit: 500 })}`),
      ]);
      setSales(saleRows);
      setReturns(returnRows);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [from, to, locationId, search, cashier, status, method]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const timer = setTimeout(load, 250);
    return () => clearTimeout(timer);
  }, [load]);

  const totals = useMemo(() => {
    const completed = sales.filter((s) => s.status === 'COMPLETED');
    const revenue = completed.reduce((sum, s) => sum + s.total_amount, 0);
    const refunded = completed.reduce((sum, s) => sum + (s.returned_amount || 0), 0);
    return {
      count: completed.length,
      voided: sales.length - completed.length,
      revenue,
      refunded,
      returnedSales: completed.filter((s) => s.return_status !== 'NONE').length,
    };
  }, [sales]);

  const openSale = async (sale) => {
    setDetail(sale);
    try {
      setDetail(await api.get(`/sales/${sale.id}`));
    } catch (err) {
      setError(err.message);
    }
  };

  const afterReturn = async () => {
    await load();
    if (detail) {
      try {
        setDetail(await api.get(`/sales/${detail.id}`));
      } catch {
        /* the list reload above already shows the new state */
      }
    }
  };

  const openReturnedSale = async (row) => {
    try {
      openSale(await api.get(`/sales/${row.sale_id}`));
    } catch (err) {
      setError(err.message);
    }
  };

  const hasFilters = Boolean(search || cashier || locationId || status || method || preset !== '30');
  const clearFilters = () => {
    setSearch('');
    setCashier('');
    setLocationId('');
    setStatus('');
    setMethod('');
    choosePreset('30');
  };

  return (
    <>
      <PageHeader title="Sales History & Returns" />

      <div className="stat-grid">
        <Stat label="Completed sales" value={totals.count} />
        <Stat label="Sales value" value={money(totals.revenue)} />
        <Stat label="Refunded" tone={totals.refunded ? 'warn' : ''} value={money(totals.refunded)} />
        <Stat label="Sales with returns" tone={totals.returnedSales ? 'warn' : ''} value={totals.returnedSales} />
        <Stat label="Voided" tone={totals.voided ? 'danger' : ''} value={totals.voided} />
      </div>

      <Card>
        <div className="history-tabs-row toolbar">
          <Chips
            value={tab}
            onChange={setTab}
            options={[
              { value: 'sales', label: 'Sales', count: sales.length },
              { value: 'returns', label: 'Returns', count: returns.length },
            ]}
          />
          <Chips value={preset} onChange={choosePreset} options={PRESETS} />
        </div>

        <div className="history-filters">
          <div className="field-wide">
            <span className="field-label">Search</span>
            <SearchBox value={search} onChange={setSearch} />
          </div>
          {preset === 'custom' && (
            <>
              <Field label="From">
                <Input type="date" value={from} max={to || undefined} onChange={(e) => setFrom(e.target.value)} />
              </Field>
              <Field label="To">
                <Input type="date" value={to} min={from || undefined} onChange={(e) => setTo(e.target.value)} />
              </Field>
            </>
          )}
          {tab === 'sales' && (
            <Field label="Cashier">
              <Select value={cashier} onChange={(e) => setCashier(e.target.value)}>
                <option value="">All cashiers</option>
                {cashiers.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </Select>
            </Field>
          )}
          <Field label="Branch">
            <Select value={locationId} onChange={(e) => setLocationId(e.target.value)}>
              <option value="">All branches</option>
              {locations.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name}
                </option>
              ))}
            </Select>
          </Field>
          {tab === 'sales' && (
            <>
              <Field label="Payment">
                <Select value={method} onChange={(e) => setMethod(e.target.value)}>
                  <option value="">Any payment</option>
                  <option value="CASH">Cash</option>
                  <option value="CARD">Card</option>
                  <option value="MOBILE">Mobile</option>
                </Select>
              </Field>
              <Field label="Status">
                <Select value={status} onChange={(e) => setStatus(e.target.value)}>
                  <option value="">Any status</option>
                  <option value="COMPLETED">Completed</option>
                  <option value="VOIDED">Voided</option>
                </Select>
              </Field>
            </>
          )}
          {hasFilters && (
            <Button variant="ghost" onClick={clearFilters}>
              Reset
            </Button>
          )}
        </div>

        {loading ? (
          <Skeleton rows={5} />
        ) : tab === 'sales' ? (
          sales.length === 0 ? (
            <EmptyState title="No sales match" description="Try a wider date range or clear the filters." />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <Th sorter={sorter} k="invoice_number">Invoice</Th>
                    <Th sorter={sorter} k="created_at">Date</Th>
                    <Th sorter={sorter} k="location_name">Branch</Th>
                    <Th sorter={sorter} k="cashier_name">Cashier</Th>
                    <Th sorter={sorter} k="customer_name">Customer</Th>
                    <th className="align-right">Items</th>
                    <Th sorter={sorter} k="total_amount" className="align-right">Total</Th>
                    <Th sorter={sorter} k="status">Status</Th>
                    <th className="align-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {sorter.apply(sales).map((sale) => (
                    <tr
                      key={sale.id}
                      className={`is-clickable ${sale.status === 'VOIDED' ? 'row-voided' : ''}`}
                      onClick={() => openSale(sale)}
                    >
                      <td className="mono">{sale.invoice_number}</td>
                      <td>{fmtDateTime(sale.created_at)}</td>
                      <td className="muted">{sale.location_name}</td>
                      <td>{sale.cashier_name}</td>
                      <td>{sale.customer_name || <span className="muted">Walk-in</span>}</td>
                      <td className="align-right mono">{sale.total_items}</td>
                      <td className="align-right mono">
                        {money(sale.total_amount)}
                        {sale.returned_amount > 0 && (
                          <span className="returned-note">− {money(sale.returned_amount)} refunded</span>
                        )}
                      </td>
                      <td>
                        <Badge tone={sale.status === 'VOIDED' ? 'danger' : 'ok'}>{sale.status}</Badge>
                        {sale.return_status !== 'NONE' && (
                          <div style={{ marginTop: 4 }}>
                            <Badge tone={RETURN_TONE[sale.return_status]}>{RETURN_LABEL[sale.return_status]}</Badge>
                          </div>
                        )}
                      </td>
                      <td className="align-right">
                        <div className="row-actions" onClick={(e) => e.stopPropagation()}>
                          <Button
                            variant="ghost"
                            onClick={() =>
                              printHtml(`/sales/${sale.id}/receipt?format=html`).catch((err) => setError(err.message))
                            }
                          >
                            Receipt
                          </Button>
                          {canReturn && sale.status === 'COMPLETED' && sale.return_status !== 'FULL' && (
                            <Button variant="secondary" onClick={() => setReturnFor(sale)}>
                              Return
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : returns.length === 0 ? (
          <EmptyState title="No returns match" description="Returns you process will be listed here." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <Th sorter={returnSorter} k="return_number">Return</Th>
                  <Th sorter={returnSorter} k="created_at">Date</Th>
                  <Th sorter={returnSorter} k="invoice_number">Invoice</Th>
                  <Th sorter={returnSorter} k="location_name">Branch</Th>
                  <th>Items</th>
                  <Th sorter={returnSorter} k="refund_amount" className="align-right">Refund</Th>
                  <Th sorter={returnSorter} k="processed_by_name">Processed by</Th>
                  <th className="align-right">Slip</th>
                </tr>
              </thead>
              <tbody>
                {returnSorter.apply(returns).map((r) => (
                  <tr key={r.id} className="is-clickable" onClick={() => openReturnedSale(r)}>
                    <td className="mono">{r.return_number}</td>
                    <td>{fmtDateTime(r.created_at)}</td>
                    <td className="mono">{r.invoice_number}</td>
                    <td className="muted">{r.location_name}</td>
                    <td className="muted">
                      {r.items.map((i) => `${i.product_name} × ${i.quantity}`).join(', ')}
                      <div className="cell-sub">{r.reason}</div>
                    </td>
                    <td className="align-right mono">
                      {money(r.refund_amount)}
                      <div className="cell-sub">{r.refund_method}</div>
                    </td>
                    <td>{r.processed_by_name}</td>
                    <td className="align-right">
                      <div className="row-actions" onClick={(e) => e.stopPropagation()}>
                        <Button
                          variant="ghost"
                          onClick={() => printHtml(`/returns/${r.id}/receipt`).catch((err) => setError(err.message))}
                        >
                          Print
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {detail && !returnFor && (
        <SaleDetail
          sale={detail}
          canReturn={canReturn}
          onClose={() => setDetail(null)}
          onReturn={() => setReturnFor(detail)}
        />
      )}
      {returnFor && (
        <ReturnDialog
          sale={returnFor}
          onClose={() => setReturnFor(null)}
          onDone={afterReturn}
        />
      )}
    </>
  );
}
