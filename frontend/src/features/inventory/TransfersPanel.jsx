// Transfer list with filters (MVC: View). GET /api/transfers
import { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Chips, EmptyState, SearchBox, Skeleton, useFeedback } from '../../shared/components/ui';
import { api } from '../../services/client';
import { STATUS_LABEL, STATUS_TONE, when } from './TransferDetailModal';

const FILTERS = [
  { value: 'OPEN', label: 'Open' },
  { value: '', label: 'All' },
  { value: 'RECEIVED', label: 'Received' },
  { value: 'CANCELLED', label: 'Cancelled' },
];

export default function TransfersPanel({ canOperate, refreshKey, onOpen, onReceive }) {
  const { setError } = useFeedback();
  const [status, setStatus] = useState('OPEN');
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [rows, setRows] = useState(null);

  useEffect(() => {
    const timer = setTimeout(() => setQuery(search.trim()), 250);
    return () => clearTimeout(timer);
  }, [search]);

  const load = useCallback(async () => {
    try {
      const params = new URLSearchParams();
      if (status) params.set('status', status);
      if (query) params.set('search', query);
      setRows(await api.get(`/transfers?${params.toString()}`));
    } catch (err) {
      setError(err.message);
      setRows((current) => current || []);
    }
  }, [status, query, setError]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  useEffect(() => {
    const timer = setInterval(() => {
      if (document.visibilityState === 'visible') load();
    }, 30000);
    return () => clearInterval(timer);
  }, [load]);

  return (
    <>
      <div className="toolbar">
        <SearchBox value={search} onChange={setSearch} />
        <Chips value={status} onChange={setStatus} options={FILTERS} />
      </div>

      {rows === null ? (
        <Skeleton rows={4} />
      ) : rows.length === 0 ? (
        <EmptyState
          title={status === 'OPEN' ? 'No transfers on the road' : 'No transfers found'}
          description={canOperate ? 'Use "New transfer" to move stock between locations.' : undefined}
        />
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Transfer</th>
                <th>Route</th>
                <th className="num">Units</th>
                <th>Status</th>
                <th>Sent</th>
                <th aria-label="Actions" />
              </tr>
            </thead>
            <tbody>
              {rows.map((transfer) => (
                <tr key={transfer.id}>
                  <td>
                    <button type="button" className="link-button" onClick={() => onOpen(transfer)}>
                      {transfer.transfer_number}
                    </button>
                    <span className="cell-sub">
                      {transfer.items.length} product{transfer.items.length === 1 ? '' : 's'}
                    </span>
                  </td>
                  <td>
                    <span className="cell-title">{transfer.source_location_name}</span>
                    <span className="cell-sub">→ {transfer.destination_location_name}</span>
                  </td>
                  <td className="num">
                    <strong>{transfer.total_quantity}</strong>
                    {transfer.is_open && transfer.total_received > 0 && (
                      <span className="cell-sub">
                        {transfer.total_received} received
                      </span>
                    )}
                  </td>
                  <td>
                    <Badge tone={STATUS_TONE[transfer.status]}>{STATUS_LABEL[transfer.status]}</Badge>
                    {transfer.is_open && <span className="cell-sub">{transfer.total_outstanding} on the way</span>}
                  </td>
                  <td>
                    <span className="cell-title">{when(transfer.sent_at)}</span>
                    <span className="cell-sub">{transfer.sent_by}</span>
                  </td>
                  <td className="num">
                    {transfer.is_open && canOperate ? (
                      <Button onClick={() => onReceive(transfer)}>Receive</Button>
                    ) : (
                      <Button variant="ghost" onClick={() => onOpen(transfer)}>
                        View
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
