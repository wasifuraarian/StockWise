import { useCallback, useEffect, useState } from 'react';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Field,
  Input,
  Select,
  Skeleton,
  money,
  useConfirm,
  useFeedback,
} from '../../shared/components/ui';
import { api } from '../../services/client';

const PRODUCTS_PATH = '/products';

const blankForm = { product_id: '', supplier_price: '', lead_time_days: '' };

export default function SupplierProducts({ supplierId, onChanged }) {
  const [supplier, setSupplier] = useState(null);
  const [products, setProducts] = useState([]);
  const [form, setForm] = useState(blankForm);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const { setError, setNotice } = useFeedback();
  const confirm = useConfirm();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setSupplier(await api.get(`/catalog/suppliers/${supplierId}`));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [supplierId]);

  useEffect(() => {
    load();
    setForm(blankForm);
  }, [load]);

  useEffect(() => {
    api
      .get(PRODUCTS_PATH)
      .then((data) => setProducts(Array.isArray(data) ? data : data.items ?? []))
      .catch((err) => setError(err.message));
  }, []);

  const linkedIds = new Set((supplier?.products ?? []).map((p) => p.product_id));
  const available = products.filter((p) => !linkedIds.has(p.id));

  const add = async (event) => {
    event.preventDefault();
    if (!form.product_id) return;
    setSaving(true);
    setError('');
    setNotice('');
    try {
      const price = form.supplier_price.trim();
      const lead = form.lead_time_days.trim();
      await api.post(`/catalog/suppliers/${supplierId}/products`, {
        product_id: Number(form.product_id),
        supplier_price: price === '' ? null : Number(price),
        lead_time_days: lead === '' ? null : Number(lead),
      });
      setNotice('Product added to supplier.');
      setForm(blankForm);
      await load();
      onChanged?.();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const remove = async (item) => {
    if (!(await confirm(`Remove "${item.product_name}" from this supplier?`, 'Remove'))) return;
    setError('');
    setNotice('');
    try {
      await api.del(`/catalog/suppliers/${supplierId}/products/${item.product_id}`);
      setNotice('Product removed from supplier.');
      await load();
      onChanged?.();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <Card title={supplier ? `Supplied products — ${supplier.name}` : 'Supplied products'}>
      {loading && !supplier ? (
        <Skeleton rows={3} />
      ) : (
        <>
          {supplier && (
            <div className="supplier-meta-strip">
              <Badge tone="neutral">{supplier.code}</Badge>
              <Badge tone="info">{supplier.payment_terms}</Badge>
              <Badge tone="neutral">
                Deliveries: {supplier.total_deliveries} ({supplier.on_time_deliveries} on time)
              </Badge>
              <Badge tone={supplier.total_deliveries ? 'ok' : 'neutral'}>
                Rating: {supplier.total_deliveries ? `${Number(supplier.rating).toFixed(1)} / 5` : 'No ratings yet'}
              </Badge>
            </div>
          )}

          <form onSubmit={add} className="supplier-link-grid">
            <Field label="Product">
              <Select
                value={form.product_id}
                required
                onChange={(e) => setForm({ ...form, product_id: e.target.value })}
              >
                <option value="">Select a product…</option>
                {available.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.sku ? `${p.sku} — ` : ''}
                    {p.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Supplier price">
              <Input
                type="number"
                min="0"
                step="0.01"
                value={form.supplier_price}
                onChange={(e) => setForm({ ...form, supplier_price: e.target.value })}
              />
            </Field>
            <Field label="Lead time (days)">
              <Input
                type="number"
                min="0"
                max="365"
                value={form.lead_time_days}
                onChange={(e) => setForm({ ...form, lead_time_days: e.target.value })}
              />
            </Field>
            <Button type="submit" disabled={saving || !form.product_id}>
              {saving ? 'Adding…' : 'Add product'}
            </Button>
          </form>

          {(supplier?.products ?? []).length === 0 ? (
            <EmptyState title="No products linked yet" />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>SKU</th>
                    <th>Product</th>
                    <th>Price</th>
                    <th>Lead time</th>
                    <th className="align-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {supplier.products.map((item) => (
                    <tr key={item.id}>
                      <td className="mono muted">{item.product_code || '—'}</td>
                      <td className="cell-title">{item.product_name}</td>
                      <td className="mono">{item.supplier_price != null ? money(item.supplier_price) : '—'}</td>
                      <td className="mono">{item.lead_time_days != null ? `${item.lead_time_days} d` : '—'}</td>
                      <td className="align-right">
                        <Button variant="danger" onClick={() => remove(item)}>
                          Remove
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </Card>
  );
}
