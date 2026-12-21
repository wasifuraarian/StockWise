// Central, near-real-time view of stock in every warehouse and shop (MVC: View).
// Data: GET /api/inventory/overview. Refreshes itself every 30 seconds while the tab is visible.
import { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Chips, EmptyState, SearchBox, Skeleton, Th, useFeedback, useSort } from '../../shared/components/ui';
import { api } from '../../services/client';

const REFRESH_MS = 30000;
const STATUS_TONE = { OK: 'ok', LOW: 'warn', OUT: 'danger' };
const STATUS_LABEL = { OK: 'In stock', LOW: 'Low', OUT: 'Out' };
const FILTERS = [
  { value: '', label: 'All products' },
  { value: 'low', label: 'Low or out' },
  { value: 'out', label: 'Out of stock' },
  { value: 'in_transit', label: 'In transit' },
];

const clock = (iso) => (iso ? new Date(iso).toLocaleTimeString('en-GB') : '');

export default function StockByLocation({ canTransfer, onTransfer, refreshKey, onSummary }) {
  const { setError } = useFeedback();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [search, setSearch] = useState('');
  const [query, setQuery] = useState('');
  const [only, setOnly] = useState('');
  const sorter = useSort({ key: 'name', dir: 'asc' });

  useEffect(() => {
    const timer = setTimeout(() => setQuery(search.trim()), 250);
    return () => clearTimeout(timer);
  }, [search]);

  const load = useCallback(
    async (quiet = false) => {
      if (quiet) setRefreshing(true);
      try {
        const params = new URLSearchParams();
        if (query) params.set('search', query);
        if (only) params.set('only', only);
        const result = await api.get(`/inventory/overview?${params.toString()}`);
        setData(result);
        onSummary?.(result.summary);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [query, only, setError, onSummary]
  );

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  useEffect(() => {
    const timer = setInterval(() => {
      if (document.visibilityState === 'visible') load(true);
    }, REFRESH_MS);
    return () => clearInterval(timer);
  }, [load]);

  if (loading && !data) return <Skeleton rows={6} />;
  if (!data) return <EmptyState title="Inventory is unavailable" description="Check that the server and database are running." />;

  const { summary, locations } = data;
  const rows = sorter.apply(data.products);

  return (
    <>
      <div className="inv-locations">
        {locations.map((location) => (
          <div key={location.id} className="inv-location">
            <span className="inv-location-kind">{location.kind === 'WAREHOUSE' ? 'Warehouse' : 'Shop'}</span>
            <strong>{location.name}</strong>
            <span className="inv-location-units">{location.units.toLocaleString()} units</span>
            <span className="cell-sub">
              {location.skus} products
              {location.incoming > 0 && <> · <span className="inv-incoming-text">{location.incoming.toLocaleString()} on the way</span></>}
            </span>
          </div>
        ))}
        <div className="inv-location inv-location-total">
          <span className="inv-location-kind">Company total</span>
          <strong>{summary.units_on_hand.toLocaleString()} units</strong>
          <span className="inv-location-units">{summary.units_in_transit.toLocaleString()} in transit</span>
          <span className="cell-sub">
            {summary.open_transfers} open {summary.open_transfers === 1 ? 'transfer' : 'transfers'} · {summary.restock_deliveries} restock{' '}
            {summary.restock_deliveries === 1 ? 'delivery' : 'deliveries'} on the road
          </span>
        </div>
      </div>

      <div className="toolbar">
        <SearchBox value={search} onChange={setSearch} />
        <Chips value={only} onChange={setOnly} options={FILTERS} />
        <span className="inv-updated" aria-live="polite">
          {refreshing ? 'Updating…' : `Updated ${clock(data.generated_at)}`}
          <Button variant="ghost" onClick={() => load(true)} aria-label="Refresh inventory">
            ↻ Refresh
          </Button>
        </span>
      </div>

      {rows.length === 0 ? (
        <EmptyState
          title="No products match"
          description={only || query ? 'Try a different search or filter.' : 'Add products in the Products page first.'}
        />
      ) : (
        <div className="table-wrap">
          <table className="inv-table">
            <thead>
              <tr>
                <Th sorter={sorter} k="name">
                  Product
                </Th>
                {locations.map((location) => (
                  <th key={location.id} className="inv-col-location" title={location.name}>
                    {location.name.replace(/^StockWise\s+/i, '')}
                  </th>
                ))}
                <Th sorter={sorter} k="on_hand" className="num">
                  On hand
                </Th>
                <Th sorter={sorter} k="in_transit" className="num">
                  In transit
                </Th>
                <Th sorter={sorter} k="total" className="num">
                  Total
                </Th>
                <Th sorter={sorter} k="status">
                  Status
                </Th>
                {canTransfer && <th aria-label="Actions" />}
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.product_id}>
                  <td>
                    <span className="cell-title">{row.name}</span>
                    <span className="cell-sub">{row.sku}</span>
                  </td>
                  {row.cells.map((cell) => (
                    <td
                      key={cell.location_id}
                      className={`inv-cell ${cell.quantity <= 0 ? 'is-zero' : ''} ${cell.below_minimum ? 'is-below' : ''}`}
                      title={cell.below_minimum ? `Below this location's minimum of ${cell.minimum}` : undefined}
                    >
                      <strong>{cell.quantity.toLocaleString()}</strong>
                      {cell.incoming > 0 && <span className="inv-incoming">+{cell.incoming.toLocaleString()} on the way</span>}
                      {cell.below_minimum && <span className="inv-min">min {cell.minimum}</span>}
                    </td>
                  ))}
                  <td className="num">
                    <strong>{row.on_hand.toLocaleString()}</strong>
                  </td>
                  <td className="num">{row.in_transit > 0 ? <Badge tone="info">{row.in_transit.toLocaleString()}</Badge> : <span className="cell-sub">—</span>}</td>
                  <td className="num">{row.total.toLocaleString()}</td>
                  <td>
                    <Badge tone={STATUS_TONE[row.status]}>{STATUS_LABEL[row.status]}</Badge>
                  </td>
                  {canTransfer && (
                    <td className="num">
                      <Button variant="ghost" onClick={() => onTransfer({ productId: row.product_id })} disabled={row.on_hand <= 0}>
                        Transfer
                      </Button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
