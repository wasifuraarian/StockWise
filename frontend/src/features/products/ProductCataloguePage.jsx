import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Field,
  Input,
  Modal,
  PageHeader,
  Select,
  Skeleton,
  Textarea,
  formatDate,
  money,
  Chips,
  SearchBox,
  Stat,
  Th,
  useFeedback,
  useSort,
} from '../../shared/components/ui';
import { api } from '../../services/client';

const blankForm = {
  sku: '',
  name: '',
  description: '',
  category_id: '',
  brand_id: '',
  unit_id: '',
  cost_price: '',
  selling_price: '',
  reorder_level: '10',
  stock_quantity: '0',
  expiry_date: '',
};

export default function ProductCataloguePage({ params }) {
  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [brands, setBrands] = useState([]);
  const [units, setUnits] = useState([]);

  const [filters, setFilters] = useState({ search: '', category_id: '', low_stock: Boolean(params?.lowStock) });
  const [loading, setLoading] = useState(true);
  const { setError, setNotice } = useFeedback();
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(blankForm);
  const [saving, setSaving] = useState(false);
  const sorter = useSort({ key: 'name', dir: 'asc' });

  const loadLookups = useCallback(async () => {
    const [categoryList, brandList, unitList] = await Promise.all([
      api.get('/catalog/categories'),
      api.get('/catalog/brands'),
      api.get('/catalog/units'),
    ]);
    setCategories(categoryList);
    setBrands(brandList);
    setUnits(unitList);
  }, []);

  const loadProducts = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (filters.search.trim()) params.set('search', filters.search.trim());
      if (filters.category_id) params.set('category_id', filters.category_id);
      if (filters.low_stock) params.set('low_stock', 'true');
      const query = params.toString();
      setProducts(await api.get(`/products${query ? `?${query}` : ''}`));
      setError('');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    loadLookups().catch((err) => setError(err.message));
  }, [loadLookups]);

  useEffect(() => {
    const timer = setTimeout(loadProducts, 250);
    return () => clearTimeout(timer);
  }, [loadProducts]);

  const stats = useMemo(() => {
    const low = products.filter((product) => product.is_low_stock).length;
    return { total: products.length, low };
  }, [products]);

  const openCreate = () => {
    setEditing(null);
    setForm(blankForm);
    setModalOpen(true);
    setError('');
  };

  const openEdit = (product) => {
    setEditing(product);
    setModalOpen(true);
    setForm({
      sku: product.sku,
      name: product.name,
      description: product.description ?? '',
      category_id: product.category_id ?? '',
      brand_id: product.brand_id ?? '',
      unit_id: product.unit_id ?? '',
      cost_price: String(product.cost_price ?? ''),
      selling_price: String(product.selling_price ?? ''),
      reorder_level: String(product.reorder_level ?? 0),
      stock_quantity: String(product.stock_quantity ?? 0),
      expiry_date: product.expiry_date ?? '',
    });
    setError('');
  };

  const closeModal = () => {
    setModalOpen(false);
    setEditing(null);
    setForm(blankForm);
  };

  useEffect(() => {
    if (params?.action === 'create') openCreate();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const submit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError('');
    try {
      const payload = {
        sku: form.sku.trim(),
        name: form.name.trim(),
        description: form.description.trim() || null,
        category_id: form.category_id ? Number(form.category_id) : null,
        brand_id: form.brand_id ? Number(form.brand_id) : null,
        unit_id: form.unit_id ? Number(form.unit_id) : null,
        cost_price: Number(form.cost_price || 0),
        selling_price: Number(form.selling_price || 0),
        reorder_level: Number(form.reorder_level || 0),
        expiry_date: form.expiry_date || null,
      };

      if (editing) {
        await api.patch(`/products/${editing.id}`, payload);
        setNotice(`"${payload.name}" updated.`);
      } else {
        await api.post('/products', {
          ...payload,
          stock_quantity: Number(form.stock_quantity || 0),
        });
        setNotice(`"${payload.name}" added to the catalogue.`);
      }
      closeModal();
      await loadProducts();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const deactivate = async (product) => {
    try {
      await api.del(`/products/${product.id}`);
      setNotice(`"${product.name}" removed.`, {
        label: 'Undo',
        onClick: async () => {
          try {
            await api.patch(`/products/${product.id}`, { is_active: true });
            await loadProducts();
          } catch (err) {
            setError(err.message);
          }
        },
      });
      await loadProducts();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <>
      <PageHeader
        title="Product Catalogue"
        actions={<Button onClick={openCreate}>+ New product</Button>}
      />

      <div className="stat-grid">
        <Stat label="Products listed" value={stats.total} />
        <Stat label="Need restock" onClick={() => setFilters({ ...filters, low_stock: !filters.low_stock })} active={filters.low_stock} tone={stats.low ? 'warn' : ''} value={stats.low} />
      </div>

      <Card>
        <div className="toolbar">
          <SearchBox value={filters.search} onChange={(search) => setFilters({ ...filters, search })} />
          <Select
            value={filters.category_id}
            onChange={(event) => setFilters({ ...filters, category_id: event.target.value })}
          >
            <option value="">All categories</option>
            {categories.map((category) => (
              <option key={category.id} value={category.id}>
                {category.name}
              </option>
            ))}
          </Select>
          <Chips
            value={filters.low_stock}
            onChange={(low_stock) => setFilters({ ...filters, low_stock })}
            options={[
              { value: false, label: 'All' },
              { value: true, label: 'Low stock', count: stats.low },
            ]}
          />
        </div>

        {loading ? (
          <Skeleton rows={5} />
        ) : products.length === 0 ? (
          <EmptyState
            title="No products match"
          />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <Th sorter={sorter} k="name">Product</Th>
                  <Th sorter={sorter} k="category_name">Category</Th>
                  <Th sorter={sorter} k="brand_name">Brand</Th>
                  <Th sorter={sorter} k="cost_price" className="align-right">Cost</Th>
                  <Th sorter={sorter} k="selling_price" className="align-right">Price</Th>
                  <Th sorter={sorter} k="stock_quantity" className="align-right">Stock</Th>
                  <Th sorter={sorter} k="expiry_date">Expiry</Th>
                  <th className="align-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {sorter.apply(products).map((product) => (
                  <tr key={product.id} className="is-clickable" onClick={() => openEdit(product)}>
                    <td>
                      <div className="cell-title">{product.name}</div>
                      <div className="cell-sub">{product.sku}</div>
                    </td>
                    <td>{product.category_name || '—'}</td>
                    <td>{product.brand_name || '—'}</td>
                    <td className="align-right">{money(product.cost_price)}</td>
                    <td className="align-right">{money(product.selling_price)}</td>
                    <td className="align-right">
                      <span className="stock-value">
                        {product.stock_quantity} {product.unit_symbol || ''}
                      </span>
                      <span className="meter">
                        <i
                          className={product.is_out_of_stock ? 'danger' : product.is_low_stock ? 'warn' : 'ok'}
                          style={{ width: `${Math.min(100, (product.stock_quantity / Math.max(1, product.reorder_level * 2)) * 100)}%` }}
                        />
                      </span>
                      {product.is_out_of_stock ? (
                        <Badge tone="danger">Out</Badge>
                      ) : product.is_low_stock ? (
                        <Badge tone="warn">Low</Badge>
                      ) : (
                        <Badge tone="ok">OK</Badge>
                      )}
                    </td>
                    <td className="muted">{formatDate(product.expiry_date)}</td>
                    <td className="align-right">
                      <div className="row-actions" onClick={(event) => event.stopPropagation()}>
                        <Button variant="ghost" onClick={() => openEdit(product)}>
                          Edit
                        </Button>
                        <Button variant="danger" onClick={() => deactivate(product)}>
                          Remove
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {modalOpen && (
        <Modal
          title={editing ? `Edit ${editing.name}` : 'New product'}
          onClose={closeModal}
        >
          <form id="product-form" onSubmit={submit} className="form-grid">
            <Field label="SKU">
              <Input
                required
                value={form.sku}
                onChange={(event) => setForm({ ...form, sku: event.target.value })}
              />
            </Field>
            <Field label="Product name">
              <Input
                required
                value={form.name}
                onChange={(event) => setForm({ ...form, name: event.target.value })}
              />
            </Field>
            <Field label="Category">
              <Select
                value={form.category_id}
                onChange={(event) => setForm({ ...form, category_id: event.target.value })}
              >
                <option value="">Unassigned</option>
                {categories.map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Brand">
              <Select
                value={form.brand_id}
                onChange={(event) => setForm({ ...form, brand_id: event.target.value })}
              >
                <option value="">Unassigned</option>
                {brands.map((brand) => (
                  <option key={brand.id} value={brand.id}>
                    {brand.name}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Unit">
              <Select
                value={form.unit_id}
                onChange={(event) => setForm({ ...form, unit_id: event.target.value })}
              >
                <option value="">Unassigned</option>
                {units.map((unit) => (
                  <option key={unit.id} value={unit.id}>
                    {unit.name} ({unit.symbol})
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Reorder level">
              <Input
                type="number"
                min="0"
                value={form.reorder_level}
                onChange={(event) => setForm({ ...form, reorder_level: event.target.value })}
              />
            </Field>
            <Field label="Cost price (৳)">
              <Input
                type="number"
                min="0"
                step="0.01"
                value={form.cost_price}
                onChange={(event) => setForm({ ...form, cost_price: event.target.value })}
              />
            </Field>
            <Field label="Selling price (৳)">
              <Input
                type="number"
                min="0"
                step="0.01"
                value={form.selling_price}
                onChange={(event) => setForm({ ...form, selling_price: event.target.value })}
              />
            </Field>
            {!editing && (
              <Field label="Opening stock">
                <Input
                  type="number"
                  min="0"
                  value={form.stock_quantity}
                  onChange={(event) => setForm({ ...form, stock_quantity: event.target.value })}
                />
              </Field>
            )}
            <Field label="Expiry date">
              <Input
                type="date"
                value={form.expiry_date}
                onChange={(event) => setForm({ ...form, expiry_date: event.target.value })}
              />
            </Field>
            <div className="span-2">
              <Field label="Description">
                <Textarea
                  rows={2}
                  value={form.description}
                  onChange={(event) => setForm({ ...form, description: event.target.value })}
                />
              </Field>
            </div>
            <div className="span-2 form-actions">
              <Button type="submit" disabled={saving}>
                {saving ? 'Saving…' : editing ? 'Save changes' : 'Create product'}
              </Button>
              <Button variant="ghost" onClick={closeModal}>
                Cancel
              </Button>
            </div>
          </form>
        </Modal>
      )}

    </>
  );
}
