// Returns to Supplier (Feature 20) - Mehedi Hasan Somoy (MVC: View)
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Badge, Button, Card, Chips, EmptyState, Select, Skeleton, Stat, formatDate, money, useFeedback } from '../../shared/components/ui';
import { api } from '../../services/client';
import NewReturnModal from './NewReturnModal';

export default function SupplierReturnsPanel() {
  const [returns, setReturns] = useState([]);
  const [loading, setLoading] = useState(true);
  const [reason, setReason] = useState('all');
  const [supplierId, setSupplierId] = useState('');
  const [creating, setCreating] = useState(false);
  const { setError } = useFeedback();

  const load = useCallback(async () => {
    try {
      setReturns(await api.get('/fleet/supplier-returns'));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [setError]);

  useEffect(() => {
    load();
  }, [load]);

  const suppliers = useMemo(() => {
    const seen = new Map();
    returns.forEach((r) => seen.set(r.supplier_id, r.supplier_name));
    return [...seen.entries()].sort((a, b) => a[1].localeCompare(b[1]));
  }, [returns]);

  const shown = returns.filter((r) => (reason === 'all' || r.reason === reason) && (!supplierId || String(r.supplier_id) === supplierId));
  const credit = shown.reduce((sum, r) => sum + Number(r.total_amount), 0);
  const units = shown.reduce((sum, r) => sum + r.total_quantity, 0);

  if (loading) return <Skeleton rows={4} />;

  return (
    <>
      <div className="stat-grid">
        <Stat label="Returns" value={shown.length} />
        <Stat label="Units sent back" value={units} />
        <Stat label="Credit from returns" tone="ok" value={money(credit)} />
      </div>

      <Card title="Returns to supplier" actions={<Button onClick={() => setCreating(true)}>+ New return</Button>}>
        <div className="toolbar">
          <Select value={supplierId} onChange={(event) => setSupplierId(event.target.value)}>
            <option value="">All suppliers</option>
            {suppliers.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
          </Select>
        </div>
        <Chips
          value={reason}
          onChange={setReason}
          options={[
            { value: 'all', label: 'All', count: returns.length },
            { value: 'DAMAGED', label: 'Damaged', count: returns.filter((r) => r.reason === 'DAMAGED').length },
            { value: 'EXPIRED', label: 'Expired', count: returns.filter((r) => r.reason === 'EXPIRED').length },
          ]}
        />
        {shown.length === 0 ? (
          <EmptyState title="No returns here" description="Send damaged or expired goods back to a supplier to deduct them from stock and reduce what you owe." />
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead><tr><th>Return</th><th>Supplier</th><th>Reason</th><th>Goods</th><th className="align-right">Credit</th></tr></thead>
              <tbody>
                {shown.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <strong className="mono">{r.return_number}</strong>
                      <div className="cell-sub">{formatDate(r.returned_at)} · from {r.location_name}</div>
                    </td>
                    <td>{r.supplier_name}<div className="cell-sub">by {r.created_by}</div></td>
                    <td><Badge tone={r.reason === 'EXPIRED' ? 'warn' : 'danger'}>{r.reason.toLowerCase()}</Badge></td>
                    <td>
                      {r.items.map((i) => (
                        <div key={i.id}>{i.product_name} × {i.quantity}{i.batch_number ? <span className="cell-sub"> · batch {i.batch_number}</span> : null}</div>
                      ))}
                      {r.notes && <div className="cell-sub">{r.notes}</div>}
                    </td>
                    <td className="align-right">{money(r.total_amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {creating && (
        <NewReturnModal
          onClose={() => setCreating(false)}
          onSaved={() => {
            setCreating(false);
            load();
          }}
        />
      )}
    </>
  );
}
