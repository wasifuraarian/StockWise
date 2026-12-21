// One transfer: what was sent, what arrived, and the actions that fit its status (MVC: View).
import { useState } from 'react';
import { Badge, Button, Modal, useConfirm, useFeedback } from '../../shared/components/ui';
import { api } from '../../services/client';

export const STATUS_TONE = { IN_TRANSIT: 'info', PARTIALLY_RECEIVED: 'warn', RECEIVED: 'ok', CANCELLED: 'neutral' };
export const STATUS_LABEL = { IN_TRANSIT: 'In transit', PARTIALLY_RECEIVED: 'Partly received', RECEIVED: 'Received', CANCELLED: 'Cancelled' };

export const when = (iso) =>
  iso ? new Date(iso).toLocaleString('en-GB', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—';

export default function TransferDetailModal({ transfer, canOperate, onClose, onChanged }) {
  const { setError, setNotice } = useFeedback();
  const confirm = useConfirm();
  const [receive, setReceive] = useState(() =>
    Object.fromEntries(transfer.items.map((item) => [item.id, String(item.outstanding_quantity)]))
  );
  const [closeShort, setCloseShort] = useState(false);
  const [busy, setBusy] = useState(false);

  const setQty = (item, value) => {
    const digits = value.replace(/[^0-9]/g, '');
    setReceive((current) => ({ ...current, [item.id]: digits === '' ? '' : String(Math.min(Number(digits), item.outstanding_quantity)) }));
  };

  const receivingNow = transfer.items.reduce((sum, item) => sum + (Number(receive[item.id]) || 0), 0);
  const canConfirm = receivingNow > 0 || (closeShort && transfer.total_received > 0);

  const run = async (action, success) => {
    setBusy(true);
    try {
      const result = await action();
      setNotice(success(result));
      onChanged(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const confirmDelivery = () =>
    run(
      () =>
        api.post(`/transfers/${transfer.id}/receive`, {
          items: transfer.items.map((item) => ({ item_id: item.id, quantity: Number(receive[item.id]) || 0 })),
          close_short: closeShort,
        }),
      (result) => `${result.transfer_number}: ${receivingNow} unit${receivingNow === 1 ? '' : 's'} received${result.status === 'RECEIVED' ? ', transfer complete.' : '.'}`
    );

  const cancel = async () => {
    const ok = await confirm(`Cancel ${transfer.transfer_number} and return all units to ${transfer.source_location_name}?`, 'Cancel transfer');
    if (!ok) return;
    run(() => api.post(`/transfers/${transfer.id}/cancel`), (result) => `${result.transfer_number} cancelled. Units are back at ${result.source_location_name}.`);
  };

  return (
    <Modal
      title={transfer.transfer_number}
      onClose={onClose}
      footer={
        transfer.is_open && canOperate ? (
          <>
            {transfer.status === 'IN_TRANSIT' && (
              <Button variant="ghost" onClick={cancel} disabled={busy}>
                Cancel transfer
              </Button>
            )}
            <Button onClick={confirmDelivery} disabled={busy || !canConfirm}>
              {busy ? 'Saving…' : 'Confirm delivery'}
            </Button>
          </>
        ) : (
          <Button variant="ghost" onClick={onClose}>
            Close
          </Button>
        )
      }
    >
      <div className="inv-route">
        <div>
          <span className="cell-sub">From</span>
          <strong>{transfer.source_location_name}</strong>
        </div>
        <span className="inv-arrow" aria-hidden="true">
          →
        </span>
        <div>
          <span className="cell-sub">To</span>
          <strong>{transfer.destination_location_name}</strong>
        </div>
        <Badge tone={STATUS_TONE[transfer.status]}>{STATUS_LABEL[transfer.status]}</Badge>
      </div>
      <p className="cell-sub inv-meta">
        Sent by {transfer.sent_by || 'staff'} · {when(transfer.sent_at)}
        {transfer.received_at && ` · last received ${when(transfer.received_at)} by ${transfer.received_by}`}
        {transfer.cancelled_at && ` · cancelled ${when(transfer.cancelled_at)} by ${transfer.cancelled_by}`}
      </p>
      {transfer.notes && <p className="inv-notes">{transfer.notes}</p>}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Product</th>
              <th className="num">Sent</th>
              <th className="num">Received</th>
              <th className="num">Returned</th>
              <th className="num">On the way</th>
              {transfer.is_open && canOperate && <th className="num">Receive now</th>}
            </tr>
          </thead>
          <tbody>
            {transfer.items.map((item) => (
              <tr key={item.id}>
                <td>
                  <span className="cell-title">{item.product_name}</span>
                  <span className="cell-sub">{item.sku}</span>
                </td>
                <td className="num">{item.quantity}</td>
                <td className="num">{item.received_quantity}</td>
                <td className="num">{item.returned_quantity || '—'}</td>
                <td className="num">{item.outstanding_quantity ? <Badge tone="info">{item.outstanding_quantity}</Badge> : '—'}</td>
                {transfer.is_open && canOperate && (
                  <td className="num">
                    <input
                      className="input inv-qty"
                      inputMode="numeric"
                      aria-label={`Receive ${item.product_name}`}
                      value={receive[item.id] ?? ''}
                      disabled={item.outstanding_quantity === 0}
                      onChange={(event) => setQty(item, event.target.value)}
                    />
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {transfer.is_open && canOperate && (
        <label className="inv-check">
          <input type="checkbox" checked={closeShort} onChange={(event) => setCloseShort(event.target.checked)} />
          <span>
            Close short: whatever does not arrive goes back to <strong>{transfer.source_location_name}</strong>
            {transfer.total_received === 0 && receivingNow === 0 ? ' (receive at least one unit first, or cancel the transfer)' : ''}
          </span>
        </label>
      )}
      {transfer.is_open && !canOperate && <p className="cell-sub">Your role can view this transfer but not confirm delivery.</p>}
    </Modal>
  );
}
