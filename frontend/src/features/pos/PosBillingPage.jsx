import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  fmtDateTime,
  money,
  openPrintableHtml,
  swApi,
} from '../shared/swApi';
import { useCurrentUser } from '../shared/useCurrentUser';
import '../shared/swFeatures.css';

const PAYMENT_OPTIONS = ['CASH', 'CARD', 'MOBILE'];
const BILLS_KEY = 'stockwise.pos.bills.v1';

// ---------------------------------------------------------------------------
// Open bills (several at once). They are kept per branch and saved in the browser,
// so a refresh or a closed tab does not lose a half-built bill.
// ---------------------------------------------------------------------------
function makeBill(number) {
  return {
    id: `b${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`,
    label: `Bill ${number}`,
    cart: [],
    discountType: 'NONE',
    discountValue: '0',
    payments: [{ method: 'CASH', amount: '', reference: '' }],
    customerName: '',
    customerPhone: '',
    customerEmail: '',
    sendEmail: false,
    notes: '',
  };
}

function loadBillStore() {
  try {
    const raw = localStorage.getItem(BILLS_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === 'object') return parsed;
    }
  } catch {
    // ignore corrupt or unavailable storage
  }
  return {};
}

function saveBillStore(store) {
  try {
    localStorage.setItem(BILLS_KEY, JSON.stringify(store));
  } catch {
    // storage full or blocked: the bills simply stay in memory
  }
}

const round2 = (n) => Math.round((Number(n) || 0) * 100) / 100;

export default function PosBillingPage({ user: propUser }) {
  const { user: me, role, ready } = useCurrentUser(propUser);
  const canSell = ['OWNER', 'SHOP_MANAGER', 'CASHIER'].includes(role);
  const canVoid = ['OWNER', 'SHOP_MANAGER'].includes(role);

  const [tab, setTab] = useState('history');
  const [config, setConfig] = useState(null);
  const [locationId, setLocationId] = useState('');
  const [products, setProducts] = useState([]);
  const [search, setSearch] = useState('');
  const [searchFocused, setSearchFocused] = useState(false);
  const [categoryFilter, setCategoryFilter] = useState('ALL');
  const [billStore, setBillStore] = useState(loadBillStore);

  // History & summary state
  const [sales, setSales] = useState([]);
  const [summary, setSummary] = useState(null);
  const [historySearch, setHistorySearch] = useState('');
  const [historyMethod, setHistoryMethod] = useState('');
  const [historyStatus, setHistoryStatus] = useState('');

  // Feedback & modals
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState(null);
  const [receiptData, setReceiptData] = useState(null);
  const [voidTarget, setVoidTarget] = useState(null);
  const [voidReason, setVoidReason] = useState('');
  const [emailModalSale, setEmailModalSale] = useState(null);
  const [emailInput, setEmailInput] = useState('');

  const showBanner = useCallback((kind, text) => {
    setFeedback({ kind, text });
  }, []);

  // Open on the checkout screen once we know the signed-in role allows selling.
  useEffect(() => {
    if (ready && canSell) setTab('terminal');
  }, [ready, canSell]);

  // ------------------------------------------------------------------ config
  useEffect(() => {
    let active = true;
    swApi
      .get('/sales/config')
      .then((cfg) => {
        if (!active) return;
        setConfig(cfg);
        const preferred =
          (cfg.locations || []).find((l) => l.kind === 'SHOP') || (cfg.locations || [])[0];
        if (preferred) setLocationId(String(preferred.id));
      })
      .catch((err) => active && showBanner('bad', err.message));
    return () => {
      active = false;
    };
  }, [showBanner]);

  // Staff who are assigned to a shop (Shop & Staff Management) open on that shop.
  const homeAppliedRef = useRef(false);
  useEffect(() => {
    if (homeAppliedRef.current || !config || !me?.location_id) return;
    const home = (config.locations || []).find((l) => l.id === me.location_id);
    if (home) {
      homeAppliedRef.current = true;
      setLocationId(String(home.id));
    }
  }, [config, me?.location_id]);

  // VAT comes from the server and cannot be edited at the till.
  const vatRate = Math.max(0, Math.min(100, Number(config?.vat_default_percent) || 0));
  const maxCashierDiscount = Number(config?.cashier_max_discount_percent) || 0;

  // ------------------------------------------------------------- open bills
  useEffect(() => {
    saveBillStore(billStore);
  }, [billStore]);

  // Make sure the selected branch always has at least one open bill.
  useEffect(() => {
    if (!locationId) return;
    setBillStore((prev) => {
      const slot = prev[locationId];
      if (slot && slot.bills && slot.bills.length) return prev;
      const first = makeBill(1);
      return { ...prev, [locationId]: { bills: [first], activeId: first.id, counter: 1 } };
    });
  }, [locationId]);

  const slot = billStore[locationId];
  const bills = slot?.bills || [];
  const activeBill = bills.find((b) => b.id === slot?.activeId) || bills[0] || null;
  const cart = activeBill?.cart || [];

  const patchBill = useCallback(
    (billId, patch) => {
      setBillStore((prev) => {
        const current = prev[locationId];
        if (!current) return prev;
        return {
          ...prev,
          [locationId]: {
            ...current,
            bills: current.bills.map((b) =>
              b.id === billId ? { ...b, ...(typeof patch === 'function' ? patch(b) : patch) } : b
            ),
          },
        };
      });
    },
    [locationId]
  );

  const patchActive = (patch) => {
    if (activeBill) patchBill(activeBill.id, patch);
  };

  const addBill = () => {
    setBillStore((prev) => {
      const current = prev[locationId] || { bills: [], counter: 0 };
      const counter = (current.counter || current.bills.length) + 1;
      const bill = makeBill(counter);
      return {
        ...prev,
        [locationId]: { bills: [...current.bills, bill], activeId: bill.id, counter },
      };
    });
  };

  const switchBill = (billId) => {
    setBillStore((prev) => ({
      ...prev,
      [locationId]: { ...prev[locationId], activeId: billId },
    }));
  };

  const closeBill = (billId, { force = false } = {}) => {
    const target = bills.find((b) => b.id === billId);
    if (
      !force &&
      target &&
      target.cart.length > 0 &&
      !window.confirm(`Discard ${target.label} and its ${target.cart.length} item line(s)?`)
    ) {
      return;
    }
    setBillStore((prev) => {
      const current = prev[locationId];
      if (!current) return prev;
      let remaining = current.bills.filter((b) => b.id !== billId);
      let counter = current.counter || current.bills.length;
      if (remaining.length === 0) {
        counter += 1;
        remaining = [makeBill(counter)];
      }
      const stillActive = remaining.some((b) => b.id === current.activeId);
      return {
        ...prev,
        [locationId]: {
          bills: remaining,
          counter,
          activeId: stillActive ? current.activeId : remaining[remaining.length - 1].id,
        },
      };
    });
  };

  // ---------------------------------------------------------------- products
  const loadProducts = useCallback(async () => {
    if (!locationId) return;
    try {
      const list = await swApi.get('/sales/products', {
        location_id: locationId,
        search: search.trim() || undefined,
      });
      setProducts(list || []);
    } catch (err) {
      showBanner('bad', err.message);
    }
  }, [locationId, search, showBanner]);

  const loadHistory = useCallback(async () => {
    try {
      const [list, sum] = await Promise.all([
        swApi.get('/sales', {
          location_id: locationId || undefined,
          search: historySearch.trim() || undefined,
          payment_method: historyMethod || undefined,
          status: historyStatus || undefined,
          limit: 100,
        }),
        swApi.get('/sales/summary', {
          location_id: locationId || undefined,
        }),
      ]);
      setSales(list || []);
      setSummary(sum || null);
    } catch (err) {
      showBanner('bad', err.message);
    }
  }, [locationId, historySearch, historyMethod, historyStatus, showBanner]);

  useEffect(() => {
    const timer = setTimeout(loadProducts, 150);
    return () => clearTimeout(timer);
  }, [loadProducts]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  // Keep the stock and price shown in every open bill current when products reload.
  useEffect(() => {
    if (!products.length || !locationId) return;
    const latest = new Map(products.map((p) => [p.id, p]));
    setBillStore((prev) => {
      const current = prev[locationId];
      if (!current) return prev;
      let changed = false;
      const nextBills = current.bills.map((bill) => ({
        ...bill,
        cart: bill.cart.map((line) => {
          const fresh = latest.get(line.product.id);
          if (
            fresh &&
            (fresh.location_stock !== line.product.location_stock ||
              fresh.selling_price !== line.product.selling_price)
          ) {
            changed = true;
            return {
              ...line,
              product: fresh,
              quantity: Math.min(line.quantity, Math.max(1, fresh.location_stock)),
            };
          }
          return line;
        }),
      }));
      return changed ? { ...prev, [locationId]: { ...current, bills: nextBills } } : prev;
    });
  }, [products, locationId]);

  const categories = useMemo(() => {
    const names = new Set();
    products.forEach((p) => p.category_name && names.add(p.category_name));
    return ['ALL', ...Array.from(names).sort()];
  }, [products]);

  const visibleProducts = useMemo(() => {
    if (categoryFilter === 'ALL') return products;
    return products.filter((p) => p.category_name === categoryFilter);
  }, [products, categoryFilter]);

  const suggestions = useMemo(
    () => (search.trim() ? products.slice(0, 6) : []),
    [products, search]
  );

  // -------------------------------------------------------------------- cart
  const addToCart = (product) => {
    if (!canSell || !activeBill) return;
    const existing = cart.find((line) => line.product.id === product.id);
    if (existing) {
      if (existing.quantity >= product.location_stock) {
        showBanner('warn', `Only ${product.location_stock} unit(s) of ${product.name} in stock at this branch.`);
        return;
      }
      patchActive((b) => ({
        cart: b.cart.map((line) =>
          line.product.id === product.id ? { ...line, quantity: line.quantity + 1 } : line
        ),
      }));
      return;
    }
    if (product.location_stock <= 0) {
      showBanner('warn', `${product.name} is out of stock at this branch.`);
      return;
    }
    patchActive((b) => ({ cart: [...b.cart, { product, quantity: 1, line_discount: '0' }] }));
  };

  const updateCartQty = (productId, rawVal) => {
    const qty = Math.max(0, Math.floor(Number(rawVal) || 0));
    patchActive((b) => {
      if (qty === 0) return { cart: b.cart.filter((line) => line.product.id !== productId) };
      return {
        cart: b.cart.map((line) => {
          if (line.product.id !== productId) return line;
          const capped = Math.min(qty, Math.max(1, line.product.location_stock));
          return { ...line, quantity: capped };
        }),
      };
    });
  };

  const updateLineDiscount = (productId, val) => {
    patchActive((b) => ({
      cart: b.cart.map((line) =>
        line.product.id === productId ? { ...line, line_discount: val } : line
      ),
    }));
  };

  // Enter on a scanned/typed SKU or barcode adds that product straight to the bill.
  const handleSearchKeyDown = async (e) => {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    const term = search.trim();
    if (!term || !canSell) return;
    try {
      const list = await swApi.get('/sales/products', { location_id: locationId, search: term });
      const lower = term.toLowerCase();
      const exact = (list || []).filter((p) =>
        [p.sku, p.barcode].some((code) => code && String(code).toLowerCase() === lower)
      );
      const pick = exact.length === 1 ? exact[0] : (list || []).length === 1 ? list[0] : null;
      if (pick) {
        addToCart(pick);
        setSearch('');
      } else if ((list || []).length === 0) {
        showBanner('warn', `No product found for "${term}".`);
      } else {
        showBanner('info', 'Several products match. Click the one you want from the list.');
      }
    } catch (err) {
      showBanner('bad', err.message);
    }
  };

  // ------------------------------------------------------------------ totals
  const discountType = activeBill?.discountType || 'NONE';
  const discountValue = activeBill?.discountValue ?? '0';
  const payments = activeBill?.payments || [{ method: 'CASH', amount: '', reference: '' }];

  const totals = useMemo(() => {
    const gross = cart.reduce((acc, line) => acc + line.product.selling_price * line.quantity, 0);
    const lineDiscounts = cart.reduce((acc, line) => {
      const lineGross = line.product.selling_price * line.quantity;
      return acc + Math.min(lineGross, Math.max(0, Number(line.line_discount) || 0));
    }, 0);
    const subtotal = round2(gross - lineDiscounts);
    const dv = Math.max(0, Number(discountValue) || 0);
    let discountAmount = 0;
    if (discountType === 'AMOUNT') discountAmount = Math.min(subtotal, round2(dv));
    if (discountType === 'PERCENT') discountAmount = round2(subtotal * (Math.min(100, dv) / 100));
    const taxable = Math.max(0, round2(subtotal - discountAmount));
    const vatAmount = round2(taxable * (vatRate / 100));
    const total = round2(taxable + vatAmount);
    const paid = round2(payments.reduce((acc, p) => acc + Math.max(0, Number(p.amount) || 0), 0));
    const effectivePaid = paid === 0 && payments.length === 1 && !payments[0].amount ? total : paid;
    const cashPaid = round2(
      payments
        .filter((p) => p.method === 'CASH')
        .reduce((acc, p) => acc + Math.max(0, Number(p.amount) || (payments.length === 1 && !p.amount ? total : 0)), 0)
    );
    const change = Math.max(0, round2(effectivePaid - total));
    const due = Math.max(0, round2(total - effectivePaid));
    const discountPct = gross > 0 ? ((lineDiscounts + discountAmount) / gross) * 100 : 0;
    return {
      subtotal,
      discountAmount,
      taxable,
      vatAmount,
      total,
      paid: effectivePaid,
      cashPaid,
      change,
      due,
      discountPct,
    };
  }, [cart, discountType, discountValue, vatRate, payments]);

  const overCashierLimit = role === 'CASHIER' && totals.discountPct > maxCashierDiscount + 0.0001;
  const changeExceedsCash = totals.change > totals.cashPaid + 0.0001;

  const setPaymentRow = (idx, field, val) => {
    patchActive((b) => ({
      payments: b.payments.map((p, i) => (i === idx ? { ...p, [field]: val } : p)),
    }));
  };

  const addPaymentSplit = () => {
    patchActive((b) => ({
      payments: [...b.payments, { method: 'MOBILE', amount: '', reference: '' }],
    }));
  };

  const removePaymentSplit = (idx) => {
    patchActive((b) => ({
      payments: b.payments.length <= 1 ? b.payments : b.payments.filter((_, i) => i !== idx),
    }));
  };

  const handleLocationChange = (newId) => {
    // Each branch keeps its own open bills, so nothing is thrown away when switching.
    setSearch('');
    setCategoryFilter('ALL');
    setLocationId(newId);
  };

  // ---------------------------------------------------------------- checkout
  const handleCheckout = async (e) => {
    e.preventDefault();
    if (!activeBill || !cart.length) {
      showBanner('warn', 'Add at least one item to the cart.');
      return;
    }
    if (activeBill.sendEmail && !activeBill.customerEmail.trim()) {
      showBanner('warn', 'Enter a customer email address to email the receipt.');
      return;
    }
    if (overCashierLimit) {
      showBanner('warn', `Cashiers can give at most ${maxCashierDiscount}% discount. Ask a shop manager.`);
      return;
    }
    if (changeExceedsCash) {
      showBanner('warn', 'Change cannot be more than the cash tendered. Lower the card/mobile amount.');
      return;
    }
    const normalizedPayments = payments.map((p) => ({
      method: p.method,
      amount:
        payments.length === 1 && !String(p.amount).trim()
          ? Number(totals.total.toFixed(2))
          : Number(p.amount || 0),
      reference: p.reference.trim() || null,
    }));

    setBusy(true);
    setFeedback(null);
    try {
      const created = await swApi.post('/sales', {
        location_id: Number(locationId),
        items: cart.map((line) => ({
          product_id: line.product.id,
          quantity: line.quantity,
          line_discount: Math.max(0, Number(line.line_discount) || 0),
        })),
        payments: normalizedPayments,
        discount_type: activeBill.discountType,
        discount_value: Math.max(0, Number(activeBill.discountValue) || 0),
        customer_name: activeBill.customerName.trim() || null,
        customer_phone: activeBill.customerPhone.trim() || null,
        customer_email: activeBill.customerEmail.trim() || null,
        send_email_receipt: activeBill.sendEmail,
        notes: activeBill.notes.trim() || null,
      });

      closeBill(activeBill.id, { force: true });

      let msg = `Sale ${created.invoice_number} completed (${money(created.total_amount)}).`;
      if (created.email_status === 'SENT') msg += ' Receipt emailed.';
      if (created.email_status === 'SKIPPED_NOT_CONFIGURED') {
        msg += ' Email skipped (SMTP is not configured in backend/.env).';
      }
      if (created.email_status === 'FAILED') {
        msg += ` Email failed: ${created.email_error || 'check SMTP settings'}.`;
      }
      showBanner('ok', msg);

      try {
        setReceiptData(await swApi.get(`/sales/${created.id}/receipt`));
      } catch {
        // the sale is saved; the receipt can be opened from Sales History
      }
      await Promise.all([loadProducts(), loadHistory()]);
    } catch (err) {
      showBanner('bad', err.message);
    } finally {
      setBusy(false);
    }
  };

  const openReceipt = async (saleId) => {
    try {
      const rec = await swApi.get(`/sales/${saleId}/receipt`);
      setReceiptData(rec);
    } catch (err) {
      showBanner('bad', err.message);
    }
  };

  const handlePrintServerHtml = async (saleId) => {
    try {
      const html = await swApi.getText(`/sales/${saleId}/receipt`, { format: 'html' });
      openPrintableHtml(html);
    } catch (err) {
      showBanner('bad', err.message || 'Could not load printable receipt.');
    }
  };

  const handleConfirmVoid = async (e) => {
    e.preventDefault();
    if (!voidTarget) return;
    setBusy(true);
    try {
      await swApi.post(`/sales/${voidTarget.id}/void`, { reason: voidReason.trim() });
      showBanner('ok', `${voidTarget.invoice_number} voided and stock restored.`);
      setVoidTarget(null);
      setVoidReason('');
      await Promise.all([loadProducts(), loadHistory()]);
    } catch (err) {
      showBanner('bad', err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleSendEmail = async (e) => {
    e.preventDefault();
    if (!emailModalSale) return;
    setBusy(true);
    try {
      const updated = await swApi.post(`/sales/${emailModalSale.id}/email-receipt`, {
        email: emailInput.trim() || null,
      });
      if (updated.email_status === 'SENT') {
        showBanner('ok', `Receipt emailed to ${updated.customer_email}.`);
      } else if (updated.email_status === 'SKIPPED_NOT_CONFIGURED') {
        showBanner('warn', 'SMTP is not configured in backend/.env. Use Print Receipt instead.');
      } else {
        showBanner('bad', `Email failed: ${updated.email_error || 'check SMTP credentials'}`);
      }
      setEmailModalSale(null);
      await loadHistory();
    } catch (err) {
      showBanner('bad', err.message);
    } finally {
      setBusy(false);
    }
  };

  const showTerminal = tab === 'terminal' && canSell;

  return (
    <div className="swf-page">
      <div className="swf-header swf-no-print">
        <div>
          <h1>POS Billing</h1>
          <p className="swf-subtitle">
            Fast branch checkout, live stock deduction, automatic VAT & printable receipts in ৳.
          </p>
        </div>
        <div className="swf-toolbar">
          <select
            className="swf-select"
            value={locationId}
            onChange={(e) => handleLocationChange(e.target.value)}
            aria-label="Branch location"
          >
            {(config?.locations || []).map((loc) => (
              <option key={loc.id} value={loc.id}>
                {loc.name} ({loc.kind === 'WAREHOUSE' ? 'Warehouse' : 'Shop'})
              </option>
            ))}
          </select>
          <div className="swf-tabs">
            {canSell && (
              <button
                type="button"
                className={`swf-tab ${tab === 'terminal' ? 'active' : ''}`}
                onClick={() => setTab('terminal')}
              >
                Checkout
              </button>
            )}
            <button
              type="button"
              className={`swf-tab ${tab === 'history' ? 'active' : ''}`}
              onClick={() => setTab('history')}
            >
              Sales History ({sales.length})
            </button>
          </div>
        </div>
      </div>

      {feedback && (
        <div className={`swf-banner swf-banner-${feedback.kind} swf-no-print`}>
          <span>{feedback.text}</span>
          <button type="button" className="swf-btn swf-btn-sm" onClick={() => setFeedback(null)}>
            Dismiss
          </button>
        </div>
      )}

      {summary && (
        <div className="swf-kpis swf-no-print">
          <div className="swf-kpi">
            <div className="swf-kpi-label">Today's Revenue</div>
            <div className="swf-kpi-val">{money(summary.net_revenue)}</div>
            <div className="swf-kpi-sub">{summary.sales_count} completed · {summary.voided_count} voided</div>
          </div>
          <div className="swf-kpi">
            <div className="swf-kpi-label">Cash / Card / Mobile</div>
            <div className="swf-kpi-val" style={{ fontSize: '0.96rem', lineHeight: 1.5 }}>
              {money(summary.by_payment_method?.CASH)} / {money(summary.by_payment_method?.CARD)} / {money(summary.by_payment_method?.MOBILE)}
            </div>
            <div className="swf-kpi-sub">VAT collected: {money(summary.total_vat)}</div>
          </div>
          <div className="swf-kpi">
            <div className="swf-kpi-label">Discounts Given</div>
            <div className="swf-kpi-val">{money(summary.total_discount)}</div>
            <div className="swf-kpi-sub">Gross: {money(summary.gross_subtotal)}</div>
          </div>
          <div className="swf-kpi">
            <div className="swf-kpi-label">Est. Profit (ex-VAT)</div>
            <div className="swf-kpi-val">{money(summary.estimated_profit)}</div>
            <div className="swf-kpi-sub">
              Email receipts: {config?.smtp_configured ? 'SMTP Ready' : 'Not configured (print only)'}
            </div>
          </div>
        </div>
      )}

      {showTerminal && (
        <div className="swf-pos-grid swf-no-print">
          {/* Product Picker */}
          <div className="swf-card">
            <div className="swf-toolbar">
              <div className="swf-search-wrap">
                <input
                  type="search"
                  className="swf-input"
                  style={{ width: '100%' }}
                  placeholder="Search by name, SKU or barcode — press Enter to add an exact code"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  onKeyDown={handleSearchKeyDown}
                  onFocus={() => setSearchFocused(true)}
                  onBlur={() => setTimeout(() => setSearchFocused(false), 120)}
                  autoComplete="off"
                />
                {searchFocused && suggestions.length > 0 && (
                  <div className="swf-suggest" role="listbox">
                    {suggestions.map((p) => (
                      <button
                        key={p.id}
                        type="button"
                        disabled={p.location_stock <= 0}
                        onMouseDown={(e) => {
                          e.preventDefault();
                          addToCart(p);
                          setSearch('');
                        }}
                      >
                        <span>
                          <strong>{p.name}</strong>{' '}
                          <span className="swf-muted" style={{ fontSize: '0.76rem' }}>{p.sku}</span>
                        </span>
                        <span className="swf-muted" style={{ fontSize: '0.8rem' }}>
                          {p.location_stock > 0 ? `${p.location_stock} · ${money(p.selling_price)}` : 'Out of stock'}
                        </span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
            <div className="swf-chips" style={{ marginTop: 10 }}>
              {categories.map((cat) => (
                <button
                  key={cat}
                  type="button"
                  className={`swf-chip ${categoryFilter === cat ? 'active' : ''}`}
                  onClick={() => setCategoryFilter(cat)}
                >
                  {cat}
                </button>
              ))}
            </div>

            {visibleProducts.length === 0 ? (
              <div className="swf-empty">No matching products found.</div>
            ) : (
              <div className="swf-product-grid">
                {visibleProducts.map((p) => {
                  const out = p.location_stock <= 0;
                  const low = !out && p.location_stock <= p.reorder_level;
                  return (
                    <button
                      key={p.id}
                      type="button"
                      className="swf-product-tile"
                      disabled={out}
                      onClick={() => addToCart(p)}
                    >
                      <div className="swf-row-between">
                        <span className="swf-muted" style={{ fontSize: '0.74rem', fontWeight: 700 }}>
                          {p.sku}
                        </span>
                        <span
                          className={`swf-badge ${out ? 'swf-badge-bad' : low ? 'swf-badge-warn' : 'swf-badge-ok'}`}
                        >
                          {out ? 'Out' : `${p.location_stock} ${p.unit_symbol || 'pcs'}`}
                        </span>
                      </div>
                      <div style={{ fontWeight: 600, fontSize: '0.9rem' }}>{p.name}</div>
                      <div className="swf-row-between" style={{ marginTop: 'auto' }}>
                        <span style={{ fontWeight: 700, color: 'var(--swf-accent)' }}>
                          {money(p.selling_price)}
                        </span>
                        {p.expiry_status === 'EXPIRED' && (
                          <span className="swf-badge swf-badge-bad">Expired</span>
                        )}
                        {p.expiry_status === 'EXPIRING' && (
                          <span className="swf-badge swf-badge-warn">Exp soon</span>
                        )}
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          {/* Cart & Checkout */}
          <form className="swf-card" onSubmit={handleCheckout}>
            <div className="swf-bill-tabs">
              {bills.map((bill) => (
                <div
                  key={bill.id}
                  role="button"
                  tabIndex={0}
                  className={`swf-bill-tab ${bill.id === activeBill?.id ? 'active' : ''}`}
                  onClick={() => switchBill(bill.id)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      switchBill(bill.id);
                    }
                  }}
                >
                  <span>{bill.label}{bill.cart.length > 0 ? ` (${bill.cart.length})` : ''}</span>
                  <button
                    type="button"
                    className="swf-bill-close"
                    aria-label={`Close ${bill.label}`}
                    onClick={(e) => {
                      e.stopPropagation();
                      closeBill(bill.id);
                    }}
                  >
                    ×
                  </button>
                </div>
              ))}
              <button type="button" className="swf-btn swf-btn-sm" onClick={addBill}>
                + New bill
              </button>
            </div>

            <div className="swf-row-between" style={{ marginBottom: 10 }}>
              <h2 style={{ margin: 0, fontSize: '1.08rem' }}>
                {activeBill?.label || 'Current Bill'} ({cart.length})
              </h2>
              {cart.length > 0 && (
                <button
                  type="button"
                  className="swf-btn swf-btn-sm"
                  onClick={() => patchActive({ cart: [] })}
                >
                  Clear
                </button>
              )}
            </div>

            {cart.length === 0 ? (
              <div className="swf-empty">Click products on the left, or scan a code and press Enter.</div>
            ) : (
              <div className="swf-table-wrap">
                <table className="swf-table">
                  <thead>
                    <tr>
                      <th>Item</th>
                      <th>Qty</th>
                      <th className="swf-num">Disc (৳)</th>
                      <th className="swf-num">Total</th>
                      <th />
                    </tr>
                  </thead>
                  <tbody>
                    {cart.map((line) => {
                      const gross = line.product.selling_price * line.quantity;
                      const disc = Math.min(gross, Math.max(0, Number(line.line_discount) || 0));
                      return (
                        <tr key={line.product.id}>
                          <td>
                            <div style={{ fontWeight: 600 }}>{line.product.name}</div>
                            <div className="swf-muted" style={{ fontSize: '0.75rem' }}>
                              {money(line.product.selling_price)} · avail {line.product.location_stock}
                            </div>
                          </td>
                          <td>
                            <div className="swf-stepper">
                              <button
                                type="button"
                                onClick={() => updateCartQty(line.product.id, line.quantity - 1)}
                              >
                                −
                              </button>
                              <input
                                type="number"
                                min="0"
                                max={line.product.location_stock}
                                value={line.quantity}
                                onChange={(e) => updateCartQty(line.product.id, e.target.value)}
                              />
                              <button
                                type="button"
                                onClick={() => updateCartQty(line.product.id, line.quantity + 1)}
                              >
                                +
                              </button>
                            </div>
                          </td>
                          <td className="swf-num">
                            <input
                              type="number"
                              min="0"
                              step="0.01"
                              className="swf-input"
                              style={{ width: 68, padding: '4px 6px', textAlign: 'right' }}
                              value={line.line_discount}
                              onChange={(e) => updateLineDiscount(line.product.id, e.target.value)}
                            />
                          </td>
                          <td className="swf-num" style={{ fontWeight: 600 }}>
                            {money(gross - disc)}
                          </td>
                          <td>
                            <button
                              type="button"
                              className="swf-btn swf-btn-sm swf-btn-danger"
                              onClick={() => updateCartQty(line.product.id, 0)}
                              aria-label="Remove item"
                            >
                              ×
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}

            <hr style={{ border: 'none', borderTop: '1px solid var(--swf-border)', margin: '12px 0' }} />

            <label className="swf-field">
              Order Discount
              <div style={{ display: 'flex', gap: 6 }}>
                <select
                  className="swf-select"
                  value={discountType}
                  onChange={(e) => patchActive({ discountType: e.target.value })}
                >
                  <option value="NONE">None</option>
                  <option value="AMOUNT">৳ Amount</option>
                  <option value="PERCENT">% Percent</option>
                </select>
                <input
                  type="number"
                  min="0"
                  step="0.01"
                  className="swf-input"
                  style={{ width: '100%' }}
                  disabled={discountType === 'NONE'}
                  value={discountValue}
                  onChange={(e) => patchActive({ discountValue: e.target.value })}
                />
              </div>
            </label>
            {role === 'CASHIER' && (
              <div
                className="swf-muted"
                style={{ fontSize: '0.76rem', marginTop: 4, color: overCashierLimit ? 'var(--swf-bad)' : undefined }}
              >
                Cashier discount limit: {maxCashierDiscount}% of the bill (now {totals.discountPct.toFixed(1)}%).
              </div>
            )}

            {/* Totals box */}
            <div
              style={{
                background: 'var(--swf-surface-alt)',
                borderRadius: 10,
                padding: 12,
                marginTop: 12,
                fontSize: '0.88rem',
                display: 'flex',
                flexDirection: 'column',
                gap: 4,
              }}
            >
              <div className="swf-row-between">
                <span className="swf-muted">Subtotal</span>
                <span>{money(totals.subtotal)}</span>
              </div>
              {totals.discountAmount > 0 && (
                <div className="swf-row-between">
                  <span className="swf-muted">Discount</span>
                  <span>−{money(totals.discountAmount)}</span>
                </div>
              )}
              <div className="swf-row-between">
                <span className="swf-muted">VAT ({vatRate}%) — added automatically</span>
                <span>{money(totals.vatAmount)}</span>
              </div>
              <div
                className="swf-row-between"
                style={{ fontSize: '1.15rem', fontWeight: 700, paddingTop: 6, borderTop: '1px solid var(--swf-border)' }}
              >
                <span>Total Due</span>
                <span>{money(totals.total)}</span>
              </div>
            </div>

            {/* Payments */}
            <div style={{ marginTop: 12 }}>
              <div className="swf-row-between" style={{ marginBottom: 6 }}>
                <span style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--swf-muted)' }}>
                  Payments
                </span>
                <button type="button" className="swf-btn swf-btn-sm" onClick={addPaymentSplit}>
                  + Split payment
                </button>
              </div>
              {payments.map((p, idx) => (
                <div key={idx} style={{ display: 'flex', gap: 6, marginBottom: 6, flexWrap: 'wrap' }}>
                  <select
                    className="swf-select"
                    value={p.method}
                    onChange={(e) => setPaymentRow(idx, 'method', e.target.value)}
                  >
                    {PAYMENT_OPTIONS.map((m) => (
                      <option key={m} value={m}>{m}</option>
                    ))}
                  </select>
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    className="swf-input"
                    style={{ width: 115 }}
                    placeholder={payments.length === 1 ? `${totals.total.toFixed(2)}` : 'Amount'}
                    value={p.amount}
                    onChange={(e) => setPaymentRow(idx, 'amount', e.target.value)}
                  />
                  <input
                    type="text"
                    className="swf-input"
                    style={{ flex: 1, minWidth: 95 }}
                    placeholder={p.method === 'CASH' ? 'Ref (opt)' : 'TxID / Last 4'}
                    value={p.reference}
                    onChange={(e) => setPaymentRow(idx, 'reference', e.target.value)}
                  />
                  {payments.length > 1 && (
                    <button
                      type="button"
                      className="swf-btn swf-btn-sm swf-btn-danger"
                      onClick={() => removePaymentSplit(idx)}
                    >
                      ×
                    </button>
                  )}
                </div>
              ))}
              <div className="swf-row-between" style={{ fontSize: '0.84rem', marginTop: 4 }}>
                <span className="swf-muted">
                  Tendered: {money(totals.paid)}
                </span>
                <strong style={{ color: totals.due > 0 || changeExceedsCash ? 'var(--swf-bad)' : 'var(--swf-ok)' }}>
                  {totals.due > 0 ? `Short: ${money(totals.due)}` : `Change: ${money(totals.change)}`}
                </strong>
              </div>
              {changeExceedsCash && (
                <div className="swf-banner swf-banner-warn" style={{ marginTop: 6 }}>
                  Change is more than the cash tendered. Lower the card/mobile amount.
                </div>
              )}
            </div>

            {/* Customer (optional) */}
            <div className="swf-grid-2" style={{ marginTop: 12 }}>
              <label className="swf-field">
                Customer Name (optional)
                <input
                  className="swf-input"
                  value={activeBill?.customerName || ''}
                  onChange={(e) => patchActive({ customerName: e.target.value })}
                  placeholder="Walk-in Customer"
                />
              </label>
              <label className="swf-field">
                Phone (optional)
                <input
                  className="swf-input"
                  value={activeBill?.customerPhone || ''}
                  onChange={(e) => patchActive({ customerPhone: e.target.value })}
                  placeholder="01XXXXXXXXX"
                />
              </label>
            </div>
            <label className="swf-field" style={{ marginTop: 8 }}>
              Customer Email (optional)
              <input
                type="email"
                className="swf-input"
                value={activeBill?.customerEmail || ''}
                onChange={(e) => patchActive({ customerEmail: e.target.value })}
                placeholder="customer@example.com"
              />
            </label>
            <label style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 8, fontSize: '0.83rem' }}>
              <input
                type="checkbox"
                checked={Boolean(activeBill?.sendEmail)}
                onChange={(e) => patchActive({ sendEmail: e.target.checked })}
              />
              Email receipt after checkout {!config?.smtp_configured && '(SMTP not set — safely skipped)'}
            </label>

            <button
              type="submit"
              className="swf-btn swf-btn-primary"
              style={{ width: '100%', marginTop: 14, padding: '11px 16px', fontSize: '0.96rem' }}
              disabled={busy || cart.length === 0 || overCashierLimit || changeExceedsCash}
            >
              {busy ? 'Processing…' : `Complete Sale · ${money(totals.total)}`}
            </button>
          </form>
        </div>
      )}

      {tab === 'history' && (
        <div className="swf-card swf-no-print">
          <div className="swf-toolbar" style={{ marginBottom: 12 }}>
            <input
              type="search"
              className="swf-input"
              style={{ flex: 1, minWidth: 200 }}
              placeholder="Search invoice, customer, phone or cashier..."
              value={historySearch}
              onChange={(e) => setHistorySearch(e.target.value)}
            />
            <select
              className="swf-select"
              value={historyMethod}
              onChange={(e) => setHistoryMethod(e.target.value)}
            >
              <option value="">All payments</option>
              {PAYMENT_OPTIONS.map((m) => (
                <option key={m} value={m}>{m}</option>
              ))}
            </select>
            <select
              className="swf-select"
              value={historyStatus}
              onChange={(e) => setHistoryStatus(e.target.value)}
            >
              <option value="">All statuses</option>
              <option value="COMPLETED">Completed</option>
              <option value="VOIDED">Voided</option>
            </select>
          </div>

          {sales.length === 0 ? (
            <div className="swf-empty">No sales recorded for the selected filters yet.</div>
          ) : (
            <div className="swf-table-wrap">
              <table className="swf-table">
                <thead>
                  <tr>
                    <th>Invoice</th>
                    <th>Date</th>
                    <th>Branch</th>
                    <th>Customer</th>
                    <th>Payment</th>
                    <th className="swf-num">Items</th>
                    <th className="swf-num">Total</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {sales.map((s) => (
                    <tr key={s.id}>
                      <td style={{ fontWeight: 700 }}>{s.invoice_number}</td>
                      <td>{fmtDateTime(s.created_at)}</td>
                      <td>{s.location_name}</td>
                      <td>{s.customer_name || 'Walk-in'}</td>
                      <td><span className="swf-badge swf-badge-info">{s.payment_summary}</span></td>
                      <td className="swf-num">{s.total_items}</td>
                      <td className="swf-num" style={{ fontWeight: 700 }}>{money(s.total_amount)}</td>
                      <td>
                        <span className={`swf-badge ${s.status === 'VOIDED' ? 'swf-badge-bad' : 'swf-badge-ok'}`}>
                          {s.status}
                        </span>
                      </td>
                      <td>
                        <div style={{ display: 'flex', gap: 6 }}>
                          <button type="button" className="swf-btn swf-btn-sm" onClick={() => openReceipt(s.id)}>
                            Receipt
                          </button>
                          {canSell && (
                            <button
                              type="button"
                              className="swf-btn swf-btn-sm"
                              onClick={() => {
                                setEmailModalSale(s);
                                setEmailInput(s.customer_email || '');
                              }}
                            >
                              Email
                            </button>
                          )}
                          {canVoid && s.status === 'COMPLETED' && (
                            <button
                              type="button"
                              className="swf-btn swf-btn-sm swf-btn-danger"
                              onClick={() => {
                                setVoidTarget(s);
                                setVoidReason('');
                              }}
                            >
                              Void
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Printable Receipt Modal */}
      {receiptData && (
        <div className="swf-modal-backdrop" onClick={() => setReceiptData(null)}>
          <div className="swf-modal swf-modal-sm" onClick={(e) => e.stopPropagation()}>
            <div className="swf-receipt-paper">
              <div style={{ textAlign: 'center' }}>
                <div style={{ fontSize: '1.1rem', fontWeight: 700 }}>{receiptData.shop?.name}</div>
                <div>{receiptData.shop?.branch}</div>
                <div style={{ color: '#4b5563', fontSize: '0.76rem' }}>{receiptData.shop?.address}</div>
                {receiptData.shop?.phone && <div>{receiptData.shop.phone}</div>}
              </div>
              {receiptData.sale.status === 'VOIDED' && (
                <div style={{ background: '#fee2e2', color: '#991b1b', textAlign: 'center', fontWeight: 700, padding: 6, marginTop: 8 }}>
                  VOIDED RECEIPT
                </div>
              )}
              <hr />
              <div>Invoice: <strong>{receiptData.sale.invoice_number}</strong></div>
              <div>Date: {fmtDateTime(receiptData.sale.created_at)}</div>
              <div>Cashier: {receiptData.sale.cashier_name}</div>
              {receiptData.sale.customer_name && <div>Customer: {receiptData.sale.customer_name}</div>}
              <hr />
              {receiptData.sale.items.map((item) => (
                <div key={item.id} style={{ display: 'flex', justifyContent: 'space-between', gap: 8, marginBottom: 4 }}>
                  <div>
                    <div>{item.product_name}</div>
                    <div style={{ color: '#4b5563', fontSize: '0.74rem' }}>
                      {item.quantity} × {money(item.unit_price)}
                      {item.line_discount > 0 ? ` (−${money(item.line_discount)})` : ''}
                    </div>
                  </div>
                  <div style={{ fontWeight: 600 }}>{money(item.line_total)}</div>
                </div>
              ))}
              <hr />
              <div className="swf-row-between"><span>Subtotal</span><span>{money(receiptData.sale.subtotal)}</span></div>
              {receiptData.sale.discount_amount > 0 && (
                <div className="swf-row-between"><span>Discount</span><span>−{money(receiptData.sale.discount_amount)}</span></div>
              )}
              {(receiptData.sale.vat_amount > 0 || receiptData.sale.vat_rate > 0) && (
                <div className="swf-row-between"><span>VAT ({receiptData.sale.vat_rate}%)</span><span>{money(receiptData.sale.vat_amount)}</span></div>
              )}
              <div className="swf-row-between" style={{ fontWeight: 700, fontSize: '1rem', marginTop: 4 }}>
                <span>TOTAL</span><span>{money(receiptData.sale.total_amount)}</span>
              </div>
              <hr />
              {receiptData.sale.payments.map((p) => (
                <div key={p.id} className="swf-row-between">
                  <span>{p.method}{p.reference ? ` (${p.reference})` : ''}</span>
                  <span>{money(p.amount)}</span>
                </div>
              ))}
              {receiptData.sale.change_due > 0 && (
                <div className="swf-row-between" style={{ fontWeight: 700 }}>
                  <span>Change Due</span><span>{money(receiptData.sale.change_due)}</span>
                </div>
              )}
              <hr />
              <div style={{ textAlign: 'center', fontSize: '0.76rem', color: '#4b5563' }}>
                Thank you for shopping with us!
              </div>
            </div>

            <div className="swf-toolbar swf-no-print" style={{ marginTop: 14, justifyContent: 'flex-end' }}>
              <button type="button" className="swf-btn" onClick={() => handlePrintServerHtml(receiptData.sale.id)}>
                Print Receipt
              </button>
              <button type="button" className="swf-btn swf-btn-primary" onClick={() => setReceiptData(null)}>
                Done
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Void Sale Modal */}
      {voidTarget && (
        <div className="swf-modal-backdrop" onClick={() => setVoidTarget(null)}>
          <form className="swf-modal swf-modal-sm" onSubmit={handleConfirmVoid} onClick={(e) => e.stopPropagation()}>
            <h2 style={{ margin: '0 0 8px' }}>Void {voidTarget.invoice_number}?</h2>
            <p className="swf-muted" style={{ margin: '0 0 12px', fontSize: '0.88rem' }}>
              This marks the sale voided and restores {voidTarget.total_items} unit(s) back into {voidTarget.location_name}.
            </p>
            <label className="swf-field">
              Reason (required)
              <input
                className="swf-input"
                required
                minLength={3}
                value={voidReason}
                onChange={(e) => setVoidReason(e.target.value)}
                placeholder="e.g. Customer returned items"
              />
            </label>
            <div className="swf-toolbar" style={{ marginTop: 14, justifyContent: 'flex-end' }}>
              <button type="button" className="swf-btn" onClick={() => setVoidTarget(null)}>Cancel</button>
              <button type="submit" className="swf-btn swf-btn-danger" disabled={busy}>
                {busy ? 'Voiding…' : 'Confirm Void'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Email Receipt Modal */}
      {emailModalSale && (
        <div className="swf-modal-backdrop" onClick={() => setEmailModalSale(null)}>
          <form className="swf-modal swf-modal-sm" onSubmit={handleSendEmail} onClick={(e) => e.stopPropagation()}>
            <h2 style={{ margin: '0 0 8px' }}>Email Receipt {emailModalSale.invoice_number}</h2>
            {!config?.smtp_configured && (
              <div className="swf-banner swf-banner-warn" style={{ marginBottom: 10 }}>
                SMTP is not configured in backend/.env yet — sending will be safely skipped.
              </div>
            )}
            <label className="swf-field">
              Recipient Email
              <input
                type="email"
                className="swf-input"
                required
                value={emailInput}
                onChange={(e) => setEmailInput(e.target.value)}
                placeholder="customer@example.com"
              />
            </label>
            <div className="swf-toolbar" style={{ marginTop: 14, justifyContent: 'flex-end' }}>
              <button type="button" className="swf-btn" onClick={() => setEmailModalSale(null)}>Cancel</button>
              <button type="submit" className="swf-btn swf-btn-primary" disabled={busy}>
                {busy ? 'Sending…' : 'Send Email'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
