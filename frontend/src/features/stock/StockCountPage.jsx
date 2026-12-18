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
  formatDate,
  useConfirm,
  useFeedback,
  useSort,
} from '../../shared/components/ui';
import { api } from '../../services/client';
import { ROLE_LABELS, canApproveCount, canRecordCount } from '../../shared/permissions';
import { useAuth } from '../auth/AuthProvider';
import './stock.css';

const STATUS_TONE = { PENDING: 'warn', APPROVED: 'ok', REJECTED: 'danger', MATCHED: 'neutral' };
const STATUS_LABEL = {
  PENDING: 'Awaiting owner',
  APPROVED: 'Approved',
  REJECTED: 'Rejected',
  MATCHED: 'Matched',
};

export default function StockCountPage() {
  const { user } = useAuth();
  const canCount = canRecordCount(user);
  const canApprove = canApproveCount(user);
  const confirm = useConfirm();
  const { setError, setNotice } = useFeedback();

  const [locations, setLocations] = useState([]);
  const [locationId, setLocationId] = useState('');
  const [levels, setLevels] = useState([]);
  const [entries, setEntries] = useState({}); // product_id -> counted quantity (string)
  const [reason, setReason] = useState('');
  const [sheetQuery, setSheetQuery] = useState('');

  const [counts, setCounts] = useState([]);
  const [summary, setSummary] = useState(null);
  const [historyStatus, setHistoryStatus] = useState('');
  const [historyLocation, setHistoryLocation] = useState('');
  const [historyQuery, setHistoryQuery] = useState('');

  const [loadingSheet, setLoadingSheet] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [saving, setSaving] = useState(false);
  const [rejecting, setRejecting] = useState(null);
  const [rejectNote, setRejectNote] = useState('');
  const sorter = useSort({ key: 'created_at', dir: 'desc' });

  // -------------------------------------------------------------- loading
  const loadSummary = useCallback(async () => {
    try {
      setSummary(await api.get('/stock/summary'));
    } catch (err) {
      setError(err.message);
    }
  }, []);

  const loadHistory = useCallback(async () => {
    setLoadingHistory(true);
    try {
      const query = new URLSearchParams({ limit: '100' });
      if (historyStatus) query.set('status', historyStatus);
      if (historyLocation) query.set('location_id', historyLocation);
      setCounts(await api.get(`/stock/counts?${query}`));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingHistory(false);
    }
  }, [historyStatus, historyLocation]);

  const loadSheet = useCallback(async () => {
    if (!locationId) {
      setLevels([]);
      return;
    }
    setLoadingSheet(true);
    try {
      const query = new URLSearchParams({ location_id: locationId });
      if (sheetQuery.trim()) query.set('search', sheetQuery.trim());
      setLevels(await api.get(`/stock/levels?${query}`));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingSheet(false);
    }
  }, [locationId, sheetQuery]);

  useEffect(() => {
    api
      .get('/stock/locations')
      .then((list) => {
        setLocations(list);
        const primary = list.find((location) => location.is_primary) || list[0];
        if (primary) setLocationId(String(primary.id));
      })
      .catch((err) => setError(err.message));
    loadSummary();
  }, [loadSummary]);

  useEffect(() => {
    const timer = setTimeout(loadSheet, 250);
    return () => clearTimeout(timer);
  }, [loadSheet]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const refreshAll = async () => {
    await Promise.all([loadSummary(), loadHistory(), loadSheet()]);
  };

  // ---------------------------------------------------------- count sheet
  const changeLocation = (value) => {
    setLocationId(value);
    setEntries({});
  };

  const setEntry = (productId, value) => setEntries((current) => ({ ...current, [productId]: value }));

  const lines = useMemo(
    () =>
      Object.entries(entries)
        .filter(([, value]) => value !== '' && Number(value) >= 0)
        .map(([productId, value]) => ({ product_id: Number(productId), counted_quantity: Number(value) })),
    [entries]
  );

  const differences = useMemo(() => {
    const byProduct = Object.fromEntries(levels.map((level) => [level.product_id, level]));
    let changed = 0;
    let same = 0;
    lines.forEach((line) => {
      const level = byProduct[line.product_id];
      if (!level) return;
      if (line.counted_quantity === level.system_quantity) same += 1;
      else changed += 1;
    });
    return { changed, same };
  }, [lines, levels]);

  const submitSheet = async () => {
    if (!locationId || lines.length === 0) return;
    setSaving(true);
    try {
      const result = await api.post('/stock/counts/batch', {
        location_id: Number(locationId),
        reason: reason.trim() || null,
        lines,
      });
      setNotice(
        result.pending
          ? `${result.recorded.length} counted. ${result.pending} difference${result.pending === 1 ? '' : 's'} sent to the owner for approval.`
          : `${result.recorded.length} counted. Everything matches the system.`
      );
      setEntries({});
      setReason('');
      await refreshAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  // ------------------------------------------------------------- approval
  const approve = async (count) => {
    const sign = count.difference > 0 ? '+' : '';
    const ok = await confirm(
      `Approve ${count.count_number}? ${count.product_name} at ${count.location_name} will change by ${sign}${count.difference}.`,
      'Approve'
    );
    if (!ok) return;
    try {
      await api.post(`/stock/counts/${count.id}/approve`, {});
      setNotice(`${count.count_number} approved — stock adjusted by ${sign}${count.difference}.`);
      await refreshAll();
    } catch (err) {
      setError(err.message);
      await refreshAll();
    }
  };

  const openReject = (count) => {
    setRejecting(count);
    setRejectNote('');
  };

  const submitReject = async (event) => {
    event.preventDefault();
    try {
      await api.post(`/stock/counts/${rejecting.id}/reject`, { note: rejectNote.trim() });
      setNotice(`${rejecting.count_number} rejected. Stock was not changed.`);
      setRejecting(null);
      await refreshAll();
    } catch (err) {
      setError(err.message);
    }
  };

  // -------------------------------------------------------------- history
  const needle = historyQuery.trim().toLowerCase();
  const visible = counts.filter(
    (count) =>
      !needle ||
      `${count.count_number} ${count.product_name} ${count.sku} ${count.counted_by} ${count.location_name}`
        .toLowerCase()
        .includes(needle)
  );
  const pendingTotal = summary?.pending_approvals ?? 0;

  return (
    <>
      <PageHeader title="Stock Count & Adjustment" />

      <div className="stat-grid">
        <Stat label="Active products" value={summary?.total_products ?? '—'} />
        <Stat label="Low stock" tone="warn" value={summary?.low_stock ?? '—'} />
        <Stat label="Out of stock" tone="danger" value={summary?.out_of_stock ?? '—'} />
        <Stat label="Units on hand" value={summary?.total_units ?? '—'} />
        <Stat label="Counts recorded" value={summary?.counts_recorded ?? '—'} />
        <Stat
          label="Awaiting approval"
          tone={pendingTotal ? 'warn' : ''}
          value={summary ? pendingTotal : '—'}
          onClick={() => setHistoryStatus(historyStatus === 'PENDING' ? '' : 'PENDING')}
          active={historyStatus === 'PENDING'}
        />
      </div>

      <div className="stack-gap">
        <Card title="Count a location">
          {!canCount ? (
            <p className="role-note">
              Your role ({ROLE_LABELS[user?.role] || 'Cashier'}) can view counts but cannot enter them.
            </p>
          ) : (
            <p className="role-note">
              Enter what you physically counted. Leave a product blank to skip it. Differences do not change
              stock until the owner approves them.
            </p>
          )}

          <div className="sheet-toolbar">
            <Select value={locationId} onChange={(event) => changeLocation(event.target.value)}>
              {locations.map((location) => (
                <option key={location.id} value={location.id}>
                  {location.name}
                </option>
              ))}
            </Select>
            <SearchBox value={sheetQuery} onChange={setSheetQuery} />
          </div>

          {loadingSheet && levels.length === 0 ? (
            <Skeleton rows={4} />
          ) : levels.length === 0 ? (
            <EmptyState title="No products to count" />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Product</th>
                    <th className="align-right">System quantity</th>
                    <th className="align-right">Counted</th>
                    <th className="align-right">Difference</th>
                  </tr>
                </thead>
                <tbody>
                  {levels.map((level) => {
                    const value = entries[level.product_id] ?? '';
                    const diff = value === '' ? null : Number(value) - level.system_quantity;
                    const rowClass = diff === null ? '' : diff === 0 ? 'row-match' : 'row-delta';
                    return (
                      <tr key={level.product_id} className={rowClass}>
                        <td>
                          <div className="cell-title">{level.name}</div>
                          <div className="cell-sub">{level.sku}</div>
                        </td>
                        <td className="align-right mono">
                          {level.system_quantity} {level.unit_symbol || ''}
                        </td>
                        <td className="align-right">
                          {level.has_pending ? (
                            <Badge tone="warn">Awaiting owner</Badge>
                          ) : (
                            <Input
                              className="count-input"
                              type="number"
                              min="0"
                              disabled={!canCount}
                              value={value}
                              placeholder="—"
                              onChange={(event) => setEntry(level.product_id, event.target.value)}
                            />
                          )}
                        </td>
                        <td className="align-right">
                          {diff !== null && (
                            <span className={`diff diff-${diff === 0 ? 'none' : diff > 0 ? 'up' : 'down'}`}>
                              {diff > 0 ? '+' : ''}
                              {diff}
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

          {canCount && (
            <div className="sheet-foot">
              <Input
                placeholder="Reason / note for this count (optional)"
                maxLength={255}
                value={reason}
                onChange={(event) => setReason(event.target.value)}
              />
              <span className="sheet-summary">
                {lines.length === 0
                  ? 'Nothing entered yet'
                  : `${lines.length} counted · ${differences.changed} with a difference · ${differences.same} matching`}
              </span>
              <div className="form-actions">
                <Button variant="ghost" disabled={lines.length === 0} onClick={() => setEntries({})}>
                  Clear
                </Button>
                <Button disabled={saving || lines.length === 0} onClick={submitSheet}>
                  {saving ? 'Submitting…' : 'Submit count'}
                </Button>
              </div>
            </div>
          )}
        </Card>

        <Card
          title="Adjustments & count history"
          actions={<SearchBox value={historyQuery} onChange={setHistoryQuery} />}
        >
          <div className="sheet-toolbar">
            <Chips
              value={historyStatus}
              onChange={setHistoryStatus}
              options={[
                { value: '', label: 'All' },
                { value: 'PENDING', label: 'Awaiting owner', count: pendingTotal },
                { value: 'APPROVED', label: 'Approved' },
                { value: 'REJECTED', label: 'Rejected' },
                { value: 'MATCHED', label: 'Matched' },
              ]}
            />
            <Select value={historyLocation} onChange={(event) => setHistoryLocation(event.target.value)}>
              <option value="">All locations</option>
              {locations.map((location) => (
                <option key={location.id} value={location.id}>
                  {location.name}
                </option>
              ))}
            </Select>
          </div>
          {!canApprove && pendingTotal > 0 && (
            <p className="role-note">Only the owner can approve or reject stock adjustments.</p>
          )}

          {loadingHistory ? (
            <Skeleton rows={4} />
          ) : visible.length === 0 ? (
            <EmptyState title="No counts to show" />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <Th sorter={sorter} k="count_number">Count</Th>
                    <Th sorter={sorter} k="product_name">Product</Th>
                    <Th sorter={sorter} k="location_name">Location</Th>
                    <Th sorter={sorter} k="system_quantity" className="align-right">System</Th>
                    <Th sorter={sorter} k="counted_quantity" className="align-right">Counted</Th>
                    <Th sorter={sorter} k="difference" className="align-right">Diff</Th>
                    <Th sorter={sorter} k="status">Status</Th>
                    <Th sorter={sorter} k="counted_by">Counted by</Th>
                    <Th sorter={sorter} k="created_at">When</Th>
                    {canApprove && <th className="align-right">Decision</th>}
                  </tr>
                </thead>
                <tbody>
                  {sorter.apply(visible).map((count) => (
                    <tr key={count.id}>
                      <td className="mono">{count.count_number}</td>
                      <td>
                        <div className="cell-title">{count.product_name}</div>
                        <div className="cell-sub">{count.sku}</div>
                        {count.reason && <div className="review-note">{count.reason}</div>}
                      </td>
                      <td>{count.location_name}</td>
                      <td className="align-right mono">{count.system_quantity}</td>
                      <td className="align-right mono">{count.counted_quantity}</td>
                      <td className="align-right">
                        <Badge tone={count.difference === 0 ? 'neutral' : count.difference > 0 ? 'ok' : 'warn'}>
                          {count.difference > 0 ? '+' : ''}
                          {count.difference}
                        </Badge>
                      </td>
                      <td>
                        <Badge tone={STATUS_TONE[count.status] || 'neutral'}>
                          {STATUS_LABEL[count.status] || count.status}
                        </Badge>
                        {count.reviewed_by && (
                          <div className="review-note">
                            {count.reviewed_by}
                            {count.review_note ? ` — ${count.review_note}` : ''}
                          </div>
                        )}
                      </td>
                      <td>{count.counted_by}</td>
                      <td className="muted">{formatDate(count.created_at)}</td>
                      {canApprove && (
                        <td className="align-right">
                          {count.status === 'PENDING' && (
                            <div className="row-actions">
                              <Button onClick={() => approve(count)}>Approve</Button>
                              <Button variant="danger" onClick={() => openReject(count)}>
                                Reject
                              </Button>
                            </div>
                          )}
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>

      {rejecting && (
        <Modal title={`Reject ${rejecting.count_number}`} small onClose={() => setRejecting(null)}>
          <form onSubmit={submitReject} className="form-stack">
            <p className="role-note">
              {rejecting.product_name} at {rejecting.location_name} stays at {rejecting.system_quantity}.
            </p>
            <Field label="Reason for rejecting">
              <Textarea
                rows={3}
                required
                minLength={3}
                maxLength={255}
                value={rejectNote}
                onChange={(event) => setRejectNote(event.target.value)}
              />
            </Field>
            <div className="form-actions">
              <Button type="submit" variant="danger">
                Reject adjustment
              </Button>
              <Button variant="ghost" onClick={() => setRejecting(null)}>
                Cancel
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}
