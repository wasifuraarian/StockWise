// Pay an approved invoice by bank transfer or bKash (sandbox) - Mehedi Hasan Somoy (MVC: View)
import { useState } from 'react';
import { Button, Chips, Field, Input, Modal, money, useFeedback } from '../../shared/components/ui';
import { api } from '../../services/client';
import { toCents } from './InvoiceStatus';

const WALLET = /^01[3-9]\d{8}$/;

export default function PayInvoiceModal({ invoice, onClose, onPaid }) {
  const balance = Number(invoice.balance);
  const [method, setMethod] = useState('BANK_TRANSFER');
  const [amount, setAmount] = useState(balance.toFixed(2));
  const [bank, setBank] = useState('');
  const [reference, setReference] = useState('');
  const [wallet, setWallet] = useState(WALLET.test(invoice.supplier_phone || '') ? invoice.supplier_phone : '');
  const [pin, setPin] = useState('');
  const [bkash, setBkash] = useState(null); // the pending bKash payment once started
  const [busy, setBusy] = useState(false);
  const { setError, setNotice } = useFeedback();

  const amountError = () => {
    if (toCents(amount) <= 0) return 'Enter an amount greater than zero.';
    if (toCents(amount) > toCents(balance)) return `The amount is more than the ${money(balance)} still owed.`;
    return '';
  };

  const run = async (action) => {
    setBusy(true);
    try {
      await action();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const payByBank = () => {
    const problem = amountError() || (bank.trim().length < 2 && 'Enter the bank name.') || (reference.trim().length < 4 && 'Enter the bank reference number (at least 4 characters).');
    if (problem) return setError(problem);
    run(async () => {
      await api.post(`/fleet/invoices/${invoice.id}/payments/bank`, { amount: Number(amount).toFixed(2), bank_name: bank.trim(), reference: reference.trim() });
      setNotice('Bank transfer recorded.');
      await onPaid();
    });
  };

  const startBkash = () => {
    const problem = amountError() || (!WALLET.test(wallet.trim()) && 'Enter a valid bKash number: 11 digits starting with 01.');
    if (problem) return setError(problem);
    run(async () => {
      setBkash(await api.post(`/fleet/invoices/${invoice.id}/payments/bkash`, { amount: Number(amount).toFixed(2), wallet_number: wallet.trim() }));
      setPin('');
    });
  };

  const confirmBkash = () =>
    run(async () => {
      const payment = await api.post(`/fleet/invoices/payments/${bkash.payment.id}/bkash/execute`, { pin: bkash.mode === 'simulated' ? pin : null });
      if (payment.status === 'COMPLETED') {
        setNotice(`bKash payment completed (${payment.reference}).`);
        await onPaid();
      } else {
        setError(payment.failure_reason || 'bKash did not complete the payment.');
        setBkash(null);
      }
    });

  const cancelBkash = async () => {
    if (bkash) {
      try {
        await api.post(`/fleet/invoices/payments/${bkash.payment.id}/cancel`);
      } catch {
        /* already finished or replaced: nothing to cancel */
      }
    }
    setBkash(null);
  };

  const close = async () => {
    await cancelBkash();
    onClose();
  };

  return (
    <Modal
      small
      title={`Pay ${invoice.invoice_number}`}
      onClose={close}
      footer={
        bkash ? (
          <>
            <Button variant="ghost" disabled={busy} onClick={cancelBkash}>Cancel payment</Button>
            <Button disabled={busy || (bkash.mode === 'simulated' && !pin)} onClick={confirmBkash}>
              {bkash.mode === 'simulated' ? 'Confirm on bKash' : 'I have paid on bKash'}
            </Button>
          </>
        ) : (
          <>
            <Button variant="ghost" onClick={close}>Cancel</Button>
            <Button disabled={busy} onClick={method === 'BANK_TRANSFER' ? payByBank : startBkash}>
              {method === 'BANK_TRANSFER' ? 'Record bank transfer' : 'Pay with bKash'}
            </Button>
          </>
        )
      }
    >
      <p className="muted" style={{ marginTop: 0 }}>
        {invoice.supplier_name} · still owed <strong>{money(balance)}</strong>
      </p>

      {!bkash ? (
        <div className="form-stack">
          <Chips value={method} onChange={setMethod} options={[{ value: 'BANK_TRANSFER', label: 'Bank transfer' }, { value: 'BKASH', label: 'bKash' }]} />
          <Field label="Amount to pay (৳)">
            <Input type="number" min="0.01" max={balance} step="0.01" value={amount} onChange={(event) => setAmount(event.target.value)} />
          </Field>
          {method === 'BANK_TRANSFER' ? (
            <>
              <Field label="Bank"><Input maxLength={80} value={bank} onChange={(event) => setBank(event.target.value)} placeholder="e.g. BRAC Bank" /></Field>
              <Field label="Transfer reference number"><Input maxLength={80} value={reference} onChange={(event) => setReference(event.target.value)} /></Field>
              <p className="muted" style={{ margin: 0 }}>Make the transfer in your bank first, then record it here with the bank's reference.</p>
            </>
          ) : (
            <Field label="Supplier's bKash number">
              <Input inputMode="numeric" maxLength={11} value={wallet} onChange={(event) => setWallet(event.target.value.replace(/\D/g, ''))} placeholder="01XXXXXXXXX" />
            </Field>
          )}
        </div>
      ) : (
        <div className="form-stack">
          <div className="detail-note">
            <strong>bKash {bkash.mode === 'simulated' ? 'sandbox (simulated)' : 'sandbox'}</strong>
            <br />
            Paying {money(bkash.payment.amount)} to {bkash.payment.wallet_number}.
          </div>
          {bkash.mode === 'simulated' ? (
            <Field label="bKash PIN">
              <Input type="password" inputMode="numeric" autoComplete="off" maxLength={5} value={pin} onChange={(event) => setPin(event.target.value)} />
              <span className="muted">Sandbox test PIN: 12121</span>
            </Field>
          ) : (
            <>
              <Button variant="secondary" onClick={() => window.open(bkash.checkout_url, '_blank', 'noopener')}>Open bKash checkout</Button>
              <p className="muted" style={{ margin: 0 }}>Finish the payment on the bKash page, then come back and press “I have paid on bKash”.</p>
            </>
          )}
        </div>
      )}
    </Modal>
  );
}
