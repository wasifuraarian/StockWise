import { useCallback, useEffect, useMemo, useState } from 'react';
import { api } from '../../services/client';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  SearchBox,
  Select,
  Skeleton,
  useFeedback,
} from '../../shared/components/ui';
import './alerts.css';

function ThresholdRow({ row, canEdit, busy, onSave, onClear }) {
  const [draft, setDraft] = useState(row.min_quantity ?? '');
  useEffect(() => setDraft(row.min_quantity ?? ''), [row.min_quantity]);

  const value = draft === '' ? null : Number(draft);
  const valid = value !== null && Number.isInteger(value) && value >= 0;
  const changed = valid && value !== row.min_quantity;

  return (
    <tr>
      <td>
        <div className="cell-title">{row.name}</div>
        <div className="cell-sub">{row.sku}</div>
      </td>
      <td className="align-right mono">
        {row.current_quantity} {row.unit_symbol || ''}
      </td>
      <td className="align-right mono">{row.default_threshold}</td>
      <td className="align-right">
        {canEdit ? (
          <span className="threshold-edit">
            <Input
              type="number"
              min="0"
              step="1"
              value={draft}
              placeholder={String(row.default_threshold)}
              aria-label={`Minimum for ${row.name}`}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => event.key === 'Enter' && changed && onSave(row, value)}
            />
          </span>
        ) : (
          <span className={row.is_custom ? 'threshold-custom mono' : 'mono'}>{row.effective_threshold}</span>
        )}
      </td>
      <td>
        {row.current_quantity <= 0 ? (
          <Badge tone="danger">Out of stock</Badge>
        ) : row.is_below ? (
          <Badge tone="warn">Below minimum</Badge>
        ) : (
          <Badge tone="ok">OK</Badge>
        )}
      </td>
      {canEdit && (
        <td className="align-right">
          <div className="row-actions">
            <Button variant="secondary" disabled={!changed || busy} onClick={() => onSave(row, value)}>
              Save
            </Button>
            {row.is_custom && (
              <Button variant="ghost" disabled={busy} onClick={() => onClear(row)}>
                Use default
              </Button>
            )}
          </div>
        </td>
      )}
    </tr>
  );
}

/** Minimum stock per product at each location. Without one, the product's reorder level applies. */
export default function ThresholdsPanel({ canEdit, onChanged }) {
  const { setError, setNotice } = useFeedback();
  const [locations, setLocations] = useState([]);
  const [locationId, setLocationId] = useState('');
  const [rows, setRows] = useState(null);
  const [search, setSearch] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api
      .get('/stock/locations')
      .then((list) => {
        setLocations(list);
        const first = list.find((location) => location.is_primary) || list[0];
        if (first) setLocationId(String(first.id));
      })
      .catch((error) => setError(error.message));
  }, [setError]);

  const load = useCallback(async () => {
    if (!locationId) return;
    try {
      setRows(await api.get(`/alerts/thresholds?location_id=${locationId}`));
    } catch (error) {
      setError(error.message);
      setRows([]);
    }
  }, [locationId, setError]);

  useEffect(() => {
    setRows(null);
    load();
  }, [load]);

  const replace = (updated) =>
    setRows((list) => list.map((row) => (row.product_id === updated.product_id ? updated : row)));

  const save = async (row, minimum) => {
    setBusy(true);
    try {
      replace(
        await api.post('/alerts/thresholds', {
          location_id: Number(locationId),
          product_id: row.product_id,
          min_quantity: minimum,
        })
      );
      setNotice(`Minimum for ${row.name} set to ${minimum}.`);
      onChanged?.();
    } catch (error) {
      setError(error.message);
    } finally {
      setBusy(false);
    }
  };

  const clear = async (row) => {
    setBusy(true);
    try {
      replace(await api.del(`/alerts/thresholds?location_id=${locationId}&product_id=${row.product_id}`));
      setNotice(`${row.name} now uses its reorder level here.`);
      onChanged?.();
    } catch (error) {
      setError(error.message);
    } finally {
      setBusy(false);
    }
  };

  const visible = useMemo(() => {
    const needle = search.trim().toLowerCase();
    return (rows || []).filter(
      (row) => !needle || `${row.name} ${row.sku}`.toLowerCase().includes(needle)
    );
  }, [rows, search]);

  return (
    <Card title="Minimum stock per location">
      <p className="alert-panel-intro">
        A low-stock alert is raised when a product at a location falls to its minimum or below. Where no minimum is set
        for a location, the product&apos;s reorder level is used.
      </p>
      <div className="alert-panel-bar">
        <Select value={locationId} onChange={(event) => setLocationId(event.target.value)} aria-label="Location">
          {locations.map((location) => (
            <option key={location.id} value={location.id}>
              {location.name}
            </option>
          ))}
        </Select>
        <SearchBox value={search} onChange={setSearch} />
      </div>
      {rows === null ? (
        <Skeleton rows={5} />
      ) : visible.length === 0 ? (
        <EmptyState title="No products to show" />
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Product</th>
                <th className="align-right">In stock here</th>
                <th className="align-right">Reorder level</th>
                <th className="align-right">Minimum here</th>
                <th>Status</th>
                {canEdit && <th className="align-right">Actions</th>}
              </tr>
            </thead>
            <tbody>
              {visible.map((row) => (
                <ThresholdRow
                  key={row.product_id}
                  row={row}
                  canEdit={canEdit}
                  busy={busy}
                  onSave={save}
                  onClear={clear}
                />
              ))}
            </tbody>
          </table>
        </div>
      )}
      {!canEdit && (
        <p className="alert-panel-note">Only an Owner or Warehouse Manager can change minimums.</p>
      )}
    </Card>
  );
}
