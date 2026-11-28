import { useCallback, useEffect, useState } from 'react';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Field,
  Input,
  PageHeader,
  Select,
  Skeleton,
  formatDate,
  SearchBox,
  Stat,
  Stepper,
  Th,
  useFeedback,
  useSort,
} from '../../shared/components/ui';
import { api } from '../../services/client';

const blankForm = {
  product_id: '',
  counted_quantity: '',
  counted_by: '',
  reason: '',
};

export default function StockCountPage() {
  const [products, setProducts] = useState([]);
  const [counts, setCounts] = useState([]);
  const [summary, setSummary] = useState(null);
  const [form, setForm] = useState(blankForm);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [query, setQuery] = useState('');
  const sorter = useSort({ key: 'created_at', dir: 'desc' });
  const { setError, setNotice } = useFeedback();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [productList, countList, stockSummary] = await Promise.all([
        api.get('/products'),
        api.get('/stock/counts?limit=25'),
        api.get('/stock/summary'),
      ]);
      setProducts(productList);
      setCounts(countList);
      setSummary(stockSummary);
      setError('');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const selected = products.find((product) => String(product.id) === String(form.product_id));

  const preview = selected && form.counted_quantity !== ''
    ? Number(form.counted_quantity) - selected.stock_quantity
    : null;

  const submit = async (event) => {
    event.preventDefault();
    if (!form.product_id) {
      setError('Select the product you counted.');
      return;
    }
    setSaving(true);
    setError('');
    setNotice('');
    try {
      const record = await api.post('/stock/counts', {
        product_id: Number(form.product_id),
        counted_quantity: Number(form.counted_quantity),
        counted_by: form.counted_by.trim(),
        reason: form.reason.trim() || null,
      });
      setNotice(
        `${record.count_number} recorded — stock adjusted by ${record.difference >= 0 ? '+' : ''}${record.difference}.`
      );
      setForm({ ...blankForm, counted_by: form.counted_by });
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const needle = query.trim().toLowerCase();
  const visible = counts.filter(
    (count) => !needle || `${count.count_number} ${count.product_name} ${count.sku} ${count.counted_by}`.toLowerCase().includes(needle)
  );

  return (
    <>
      <PageHeader
        title="Stock Count & Adjustment"
      />

      <div className="stat-grid">
        <Stat label="Active products" value={summary?.total_products ?? '—'} />
        <Stat label="Low stock" tone="warn" value={summary?.low_stock ?? '—'} />
        <Stat label="Out of stock" tone="danger" value={summary?.out_of_stock ?? '—'} />
        <Stat label="Units on hand" value={summary?.total_units ?? '—'} />
        <Stat label="Counts recorded" value={summary?.counts_recorded ?? '—'} />
      </div>

      <div className="split">
        <Card title="Record a physical count">
          <form onSubmit={submit} className="form-stack">
            <Field label="Product">
              <Select
                value={form.product_id}
                onChange={(event) => setForm({ ...form, product_id: event.target.value })}
              >
                <option value="">Select a product…</option>
                {products.map((product) => (
                  <option key={product.id} value={product.id}>
                    {product.name} ({product.sku})
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="System quantity">
              <Input readOnly value={selected ? selected.stock_quantity : ''} />
            </Field>
            <Field label="Counted quantity">
              <Stepper
                value={form.counted_quantity}
                onChange={(counted_quantity) => setForm({ ...form, counted_quantity })}
              />
            </Field>
            {selected && (
              <div className="diff-row">
                {preview !== null && (
                  <span className={`diff diff-${preview === 0 ? 'none' : preview > 0 ? 'up' : 'down'}`}>
                    {preview > 0 ? '+' : ''}
                    {preview}
                  </span>
                )}
                <Button
                  variant="ghost"
                  onClick={() => setForm({ ...form, counted_quantity: String(selected.stock_quantity) })}
                >
                  Matches system
                </Button>
              </div>
            )}
            <Field label="Counted by">
              <Input
                required
                value={form.counted_by}
                onChange={(event) => setForm({ ...form, counted_by: event.target.value })}
              />
            </Field>
            <Field label="Reason">
              <Input
                value={form.reason}
               
                onChange={(event) => setForm({ ...form, reason: event.target.value })}
              />
            </Field>
            <div className="form-actions">
              <Button type="submit" disabled={saving}>
                {saving ? 'Recording…' : 'Record count'}
              </Button>
            </div>
          </form>
        </Card>

        <Card title="Count history" actions={<SearchBox value={query} onChange={setQuery} />}>
          {loading ? (
            <Skeleton rows={4} />
          ) : visible.length === 0 ? (
            <EmptyState title="No counts yet" />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <Th sorter={sorter} k="count_number">Count</Th>
                    <Th sorter={sorter} k="product_name">Product</Th>
                    <Th sorter={sorter} k="system_quantity" className="align-right">System</Th>
                    <Th sorter={sorter} k="counted_quantity" className="align-right">Counted</Th>
                    <Th sorter={sorter} k="difference" className="align-right">Diff</Th>
                    <Th sorter={sorter} k="counted_by">By</Th>
                    <Th sorter={sorter} k="created_at">When</Th>
                  </tr>
                </thead>
                <tbody>
                  {sorter.apply(visible).map((count) => (
                    <tr key={count.id}>
                      <td className="mono">{count.count_number}</td>
                      <td>
                        <div className="cell-title">{count.product_name}</div>
                        <div className="cell-sub">{count.sku}</div>
                      </td>
                      <td className="align-right">{count.system_quantity}</td>
                      <td className="align-right">{count.counted_quantity}</td>
                      <td className="align-right">
                        <Badge tone={count.difference === 0 ? 'neutral' : count.difference > 0 ? 'ok' : 'warn'}>
                          {count.difference > 0 ? '+' : ''}
                          {count.difference}
                        </Badge>
                      </td>
                      <td>{count.counted_by}</td>
                      <td className="muted">{formatDate(count.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </>
  );
}
