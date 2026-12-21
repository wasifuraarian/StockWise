// Send stock from one location to another (MVC: View). POST /api/transfers
import { useEffect, useMemo, useState } from 'react';
import { Button, EmptyState, Field, Input, Modal, SearchBox, Select, Textarea, useFeedback } from '../../shared/components/ui';
import { api } from '../../services/client';

export default function NewTransferModal({ locations, preset, onClose, onSent }) {
  const { setError, setNotice } = useFeedback();
  const defaultFrom = locations.find((l) => l.is_primary) || locations[0];
  const [from, setFrom] = useState(String(preset?.fromId || defaultFrom?.id || ''));
  const [to, setTo] = useState(String(preset?.toId || ''));
  const [levels, setLevels] = useState([]);
  const [loadingLevels, setLoadingLevels] = useState(false);
  const [quantities, setQuantities] = useState({});
  const [search, setSearch] = useState('');
  const [notes, setNotes] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!from) return undefined;
    let active = true;
    setLoadingLevels(true);
    setQuantities({});
    (async () => {
      try {
        const rows = await api.get(`/stock/levels?location_id=${from}`);
        if (!active) return;
        setLevels(rows.filter((row) => row.system_quantity > 0));
        if (preset?.productId && rows.some((r) => r.product_id === preset.productId && r.system_quantity > 0)) {
          setQuantities({ [preset.productId]: '1' });
        }
      } catch (err) {
        if (active) setError(err.message);
      } finally {
        if (active) setLoadingLevels(false);
      }
    })();
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [from]);

  const visible = useMemo(() => {
    const term = search.trim().toLowerCase();
    return levels.filter((row) => !term || row.name.toLowerCase().includes(term) || row.sku.toLowerCase().includes(term));
  }, [levels, search]);

  const chosen = levels
    .map((row) => ({ row, quantity: Number(quantities[row.product_id]) || 0 }))
    .filter((entry) => entry.quantity > 0);
  const overLimit = chosen.find((entry) => entry.quantity > entry.row.system_quantity);
  const problem = !from || !to
    ? 'Choose where the stock leaves from and where it is going.'
    : from === to
      ? 'The sending and receiving locations must be different.'
      : chosen.length === 0
        ? 'Enter a quantity for at least one product.'
        : overLimit
          ? `${overLimit.row.name}: only ${overLimit.row.system_quantity} available.`
          : '';

  const setQuantity = (productId, value) =>
    setQuantities((current) => ({ ...current, [productId]: value.replace(/[^0-9]/g, '') }));

  const submit = async () => {
    if (problem) return;
    setSaving(true);
    try {
      const transfer = await api.post('/transfers', {
        source_location_id: Number(from),
        destination_location_id: Number(to),
        notes: notes.trim() || undefined,
        items: chosen.map((entry) => ({ product_id: entry.row.product_id, quantity: entry.quantity })),
      });
      setNotice(`${transfer.transfer_number} sent: ${transfer.total_quantity} units now in transit.`);
      onSent(transfer);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const fromName = locations.find((l) => String(l.id) === from)?.name;

  return (
    <Modal
      title="New stock transfer"
      onClose={onClose}
      footer={
        <>
          <span className="inv-modal-hint">{problem || `${chosen.length} product${chosen.length === 1 ? '' : 's'}, ${chosen.reduce((n, e) => n + e.quantity, 0)} units`}</span>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button onClick={submit} disabled={saving || Boolean(problem)}>
            {saving ? 'Sending…' : 'Send transfer'}
          </Button>
        </>
      }
    >
      <div className="inv-form-grid">
        <Field label="From">
          <Select value={from} onChange={(event) => setFrom(event.target.value)}>
            {locations.map((location) => (
              <option key={location.id} value={location.id}>
                {location.name}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="To">
          <Select value={to} onChange={(event) => setTo(event.target.value)}>
            <option value="">Choose a location…</option>
            {locations
              .filter((location) => String(location.id) !== from)
              .map((location) => (
                <option key={location.id} value={location.id}>
                  {location.name}
                </option>
              ))}
          </Select>
        </Field>
      </div>

      <p className="inv-note">
        Units leave <strong>{fromName || 'the sending location'}</strong> as soon as you send, and stay <strong>in transit</strong> until the receiving
        location confirms delivery.
      </p>

      <SearchBox value={search} onChange={setSearch} />
      <div className="inv-picker">
        {loadingLevels ? (
          <EmptyState title="Loading stock…" />
        ) : visible.length === 0 ? (
          <EmptyState title="Nothing to send" description={levels.length ? 'No product matches your search.' : 'This location has no stock.'} />
        ) : (
          <ul className="list">
            {visible.map((row) => (
              <li key={row.product_id} className="inv-pick-row">
                <span>
                  <span className="cell-title">{row.name}</span>
                  <span className="cell-sub">
                    {row.sku} · {row.system_quantity} available{row.unit_symbol ? ` (${row.unit_symbol})` : ''}
                  </span>
                </span>
                <Input
                  className="inv-qty"
                  inputMode="numeric"
                  placeholder="0"
                  aria-label={`Quantity of ${row.name} to send`}
                  value={quantities[row.product_id] || ''}
                  onChange={(event) => setQuantity(row.product_id, event.target.value)}
                />
              </li>
            ))}
          </ul>
        )}
      </div>

      <Field label="Note (optional)">
        <Textarea rows={2} value={notes} onChange={(event) => setNotes(event.target.value)} maxLength={1000} />
      </Field>
    </Modal>
  );
}
