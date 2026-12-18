import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Badge,
  Button,
  Card,
  Chips,
  EmptyState,
  Field,
  Input,
  Modal,
  PageHeader,
  SearchBox,
  Select,
  Skeleton,
  Stat,
  Textarea,
  Th,
  formatDate,
  money,
  useFeedback,
  useSort,
} from '../../shared/components/ui';
import { api } from '../../services/client';
import { canEditCatalogue } from '../../shared/permissions';
import { useAuth } from '../auth/AuthProvider';
import './products.css';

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
  track_expiry: false,
  expiry_date: '',
  expiry_alert_days: '30',
  photo: null,
};

const PHOTO_MAX_SIDE = 480;

/** Reads a chosen image and shrinks it to a small JPEG data URL that is cheap to store. */
function preparePhoto(file) {
  return new Promise((resolve, reject) => {
    if (!/^image\/(jpeg|png|webp)$/.test(file.type)) {
      reject(new Error('Choose a JPEG, PNG or WebP image.'));
      return;
    }
    if (file.size > 8 * 1024 * 1024) {
      reject(new Error('That image is larger than 8 MB.'));
      return;
    }
    const url = URL.createObjectURL(file);
    const image = new Image();
    image.onload = () => {
      const scale = Math.min(1, PHOTO_MAX_SIDE / Math.max(image.width, image.height));
      const canvas = document.createElement('canvas');
      canvas.width = Math.max(1, Math.round(image.width * scale));
      canvas.height = Math.max(1, Math.round(image.height * scale));
      const context = canvas.getContext('2d');
      context.fillStyle = '#ffffff';
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(image, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);
      resolve(canvas.toDataURL('image/jpeg', 0.82));
    };
    image.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error('That file could not be read as an image.'));
    };
    image.src = url;
  });
}

function ExpiryCell({ product }) {
  if (!product.track_expiry) return <span className="muted">Not tracked</span>;
  const days = product.days_to_expiry;
  return (
    <div className="expiry-cell">
      <span className="muted">{formatDate(product.expiry_date)}</span>
      {product.expiry_status === 'EXPIRED' && <Badge tone="danger">Expired</Badge>}
      {product.expiry_status === 'EXPIRING' && (
        <Badge tone="warn">{days === 0 ? 'Expires today' : `${days} day${days === 1 ? '' : 's'} left`}</Badge>
      )}
      {product.expiry_status === 'OK' && <Badge tone="ok">OK</Badge>}
    </div>
  );
}

export default function ProductCataloguePage({ params }) {
  const { user } = useAuth();
  const canEdit = canEditCatalogue(user);

  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [brands, setBrands] = useState([]);
  const [units, setUnits] = useState([]);
  const [expirySummary, setExpirySummary] = useState({ tracked: 0, expiring: 0, expired: 0 });
  const [viewMode, setViewMode] = useState('table');

  const [filters, setFilters] = useState({
    search: params?.search || '',
    category_id: '',
    brand_id: '',
    unit_id: '',
    expiry: '',
    low_stock: Boolean(params?.lowStock),
    removed: false,
  });
  const [loading, setLoading] = useState(true);
  const { setError, setNotice } = useFeedback();
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(blankForm);
  const [photoChanged, setPhotoChanged] = useState(false);
  const [saving, setSaving] = useState(false);
  const fileInput = useRef(null);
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

  const loadSummary = useCallback(async () => {
    try {
      setExpirySummary(await api.get('/products/expiry-summary'));
    } catch {
      /* the stat cards simply keep their last value */
    }
  }, []);

  const loadProducts = useCallback(async () => {
    setLoading(true);
    try {
      const query = new URLSearchParams();
      if (filters.search.trim()) query.set('search', filters.search.trim());
      if (filters.category_id) query.set('category_id', filters.category_id);
      if (filters.brand_id) query.set('brand_id', filters.brand_id);
      if (filters.unit_id) query.set('unit_id', filters.unit_id);
      if (filters.expiry) query.set('expiry', filters.expiry);
      if (filters.low_stock) query.set('low_stock', 'true');
      if (filters.removed) query.set('removed', 'true');
      const text = query.toString();
      setProducts(await api.get(`/products${text ? `?${text}` : ''}`));
      setError('');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    loadLookups().catch((err) => setError(err.message));
    loadSummary();
  }, [loadLookups, loadSummary]);

  useEffect(() => {
    const timer = setTimeout(loadProducts, 250);
    return () => clearTimeout(timer);
  }, [loadProducts]);

  const refresh = async () => {
    await Promise.all([loadProducts(), loadSummary()]);
  };

  const lowCount = products.filter((product) => product.is_low_stock).length;
  const hasFilters = Boolean(
    filters.search || filters.category_id || filters.brand_id || filters.unit_id || filters.expiry || filters.low_stock
  );
  const clearFilters = () =>
    setFilters({ search: '', category_id: '', brand_id: '', unit_id: '', expiry: '', low_stock: false, removed: filters.removed });

  const openCreate = () => {
    setEditing(null);
    setForm(blankForm);
    setPhotoChanged(false);
    setModalOpen(true);
    setError('');
  };

  const openEdit = (product) => {
    setEditing(product);
    setModalOpen(true);
    setPhotoChanged(false);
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
      track_expiry: Boolean(product.track_expiry),
      expiry_date: product.expiry_date ?? '',
      expiry_alert_days: String(product.expiry_alert_days ?? 30),
      photo: product.photo ?? null,
    });
    setError('');
  };

  const closeModal = () => {
    setModalOpen(false);
    setEditing(null);
    setForm(blankForm);
    setPhotoChanged(false);
  };

  useEffect(() => {
    if (params?.action === 'create' && canEdit) openCreate();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const choosePhoto = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    try {
      const photo = await preparePhoto(file);
      setForm((current) => ({ ...current, photo }));
      setPhotoChanged(true);
    } catch (err) {
      setError(err.message);
    }
  };

  const removePhoto = () => {
    setForm({ ...form, photo: null });
    setPhotoChanged(true);
  };

  const submit = async (event) => {
    event.preventDefault();
    if (form.track_expiry && !form.expiry_date) {
      setError('Enter an expiry date, or turn expiry tracking off.');
      return;
    }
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
        track_expiry: form.track_expiry,
        expiry_date: form.track_expiry ? form.expiry_date : null,
        expiry_alert_days: Number(form.expiry_alert_days || 30),
      };

      if (editing) {
        if (photoChanged) payload.photo = form.photo;
        await api.patch(`/products/${editing.id}`, payload);
        setNotice(`"${payload.name}" updated.`);
      } else {
        await api.post('/products', {
          ...payload,
          photo: form.photo,
          stock_quantity: Number(form.stock_quantity || 0),
        });
        setNotice(`"${payload.name}" added to the catalogue.`);
      }
      closeModal();
      await refresh();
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
            await refresh();
          } catch (err) {
            setError(err.message);
          }
        },
      });
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  };

  const restore = async (product) => {
    try {
      await api.patch(`/products/${product.id}`, { is_active: true });
      setNotice(`"${product.name}" restored to the catalogue.`);
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  };

  const setFilter = (patch) => setFilters({ ...filters, ...patch });
  const sortedProducts = sorter.apply(products);

  return (
    <>
      <PageHeader
        title="Product Catalogue"
        actions={
          <>
            <div className="view-toggle" role="group" aria-label="View layout">
              <button
                type="button"
                className={viewMode === 'table' ? 'is-active' : ''}
                onClick={() => setViewMode('table')}
              >
                Ledger
              </button>
              <button
                type="button"
                className={viewMode === 'grid' ? 'is-active' : ''}
                onClick={() => setViewMode('grid')}
              >
                Shelf cards
              </button>
            </div>
            {canEdit && <Button onClick={openCreate}>+ New product</Button>}
          </>
        }
      />

      <div className="stat-grid">
        <Stat label="Products listed" value={products.length} />
        <Stat
          label="Need restock"
          onClick={() => setFilter({ low_stock: !filters.low_stock })}
          active={filters.low_stock}
          tone={lowCount ? 'warn' : ''}
          value={lowCount}
        />
        <Stat
          label="Expiring soon"
          onClick={() => setFilter({ expiry: filters.expiry === 'expiring' ? '' : 'expiring', removed: false })}
          active={filters.expiry === 'expiring'}
          tone={expirySummary.expiring ? 'warn' : ''}
          value={expirySummary.expiring}
        />
        <Stat
          label="Expired"
          onClick={() => setFilter({ expiry: filters.expiry === 'expired' ? '' : 'expired', removed: false })}
          active={filters.expiry === 'expired'}
          tone={expirySummary.expired ? 'danger' : ''}
          value={expirySummary.expired}
        />
      </div>

      <Card>
        <div className="toolbar">
          <SearchBox value={filters.search} onChange={(search) => setFilter({ search })} />
          <div className="filter-row">
            <Select value={filters.category_id} onChange={(event) => setFilter({ category_id: event.target.value })}>
              <option value="">All categories</option>
              {categories.map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
            </Select>
            <Select value={filters.brand_id} onChange={(event) => setFilter({ brand_id: event.target.value })}>
              <option value="">All brands</option>
              {brands.map((brand) => (
                <option key={brand.id} value={brand.id}>
                  {brand.name}
                </option>
              ))}
            </Select>
            <Select value={filters.unit_id} onChange={(event) => setFilter({ unit_id: event.target.value })}>
              <option value="">All units</option>
              {units.map((unit) => (
                <option key={unit.id} value={unit.id}>
                  {unit.name} ({unit.symbol})
                </option>
              ))}
            </Select>
            <Select value={filters.expiry} onChange={(event) => setFilter({ expiry: event.target.value })}>
              <option value="">Any expiry</option>
              <option value="tracked">Expiry tracked</option>
              <option value="expiring">Expiring soon / expired</option>
              <option value="expired">Expired only</option>
            </Select>
          </div>
          <Chips
            value={filters.removed}
            onChange={(removed) => setFilter({ removed })}
            options={[
              { value: false, label: 'Active' },
              { value: true, label: 'Removed' },
            ]}
          />
          <Chips
            value={filters.low_stock}
            onChange={(low_stock) => setFilter({ low_stock })}
            options={[
              { value: false, label: 'All stock' },
              { value: true, label: 'Low stock', count: lowCount },
            ]}
          />
          {hasFilters && (
            <Button variant="ghost" onClick={clearFilters}>
              Clear filters
            </Button>
          )}
        </div>

        {loading ? (
          <Skeleton rows={5} />
        ) : products.length === 0 ? (
          <EmptyState title={filters.removed ? 'No removed products' : 'No products match'} />
        ) : viewMode === 'grid' ? (
          <div className="shelf-grid">
            {sortedProducts.map((product) => {
              const margin =
                Number(product.selling_price) > 0
                  ? Math.round(((Number(product.selling_price) - Number(product.cost_price)) / Number(product.selling_price)) * 100)
                  : null;
              return (
                <article key={product.id} className="shelf-card" onClick={() => openEdit(product)}>
                  <div className="shelf-card-top">
                    {product.photo ? (
                      <img className="shelf-photo" src={product.photo} alt={product.name} />
                    ) : (
                      <span className="shelf-photo shelf-photo-empty" aria-hidden="true">
                        {product.name.slice(0, 1).toUpperCase()}
                      </span>
                    )}
                    <div style={{ minWidth: 0 }}>
                      <div className="cell-title" style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        {product.name}
                      </div>
                      <div className="cell-sub">{product.sku}</div>
                    </div>
                  </div>

                  <div className="shelf-meta">
                    {product.category_name && <span className="shelf-tag">{product.category_name}</span>}
                    {product.brand_name && <span className="shelf-tag">{product.brand_name}</span>}
                  </div>

                  <div className="shelf-prices">
                    <div>
                      <small>Cost</small>
                      <strong>{money(product.cost_price)}</strong>
                    </div>
                    <div>
                      <small>Price</small>
                      <strong>{money(product.selling_price)}</strong>
                    </div>
                    {margin !== null && <Badge tone={margin >= 15 ? 'ok' : 'neutral'}>{margin}%</Badge>}
                  </div>

                  <div className="shelf-stock-row">
                    <span className="stock-value">
                      {product.stock_quantity} {product.unit_symbol || ''}
                    </span>
                    <span className="meter" style={{ flex: 1 }}>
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
                  </div>

                  <div className="shelf-card-foot" onClick={(event) => event.stopPropagation()}>
                    <ExpiryCell product={product} />
                    {canEdit && (
                      <div className="row-actions">
                        {product.is_active ? (
                          <Button variant="danger" onClick={() => deactivate(product)}>
                            Remove
                          </Button>
                        ) : (
                          <Button variant="ghost" onClick={() => restore(product)}>
                            Restore
                          </Button>
                        )}
                      </div>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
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
                  {canEdit && <th className="align-right">Actions</th>}
                </tr>
              </thead>
              <tbody>
                {sortedProducts.map((product) => (
                  <tr key={product.id} className="is-clickable" onClick={() => openEdit(product)}>
                    <td>
                      <div className="product-cell">
                        {product.photo ? (
                          <img className="thumb" src={product.photo} alt={product.name} />
                        ) : (
                          <span className="thumb thumb-empty" aria-hidden="true">
                            {product.name.slice(0, 1).toUpperCase()}
                          </span>
                        )}
                        <div>
                          <div className="cell-title">{product.name}</div>
                          <div className="cell-sub">{product.sku}</div>
                        </div>
                      </div>
                    </td>
                    <td>{product.category_name || '—'}</td>
                    <td>{product.brand_name || '—'}</td>
                    <td className="align-right mono">{money(product.cost_price)}</td>
                    <td className="align-right mono">{money(product.selling_price)}</td>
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
                    <td>
                      <ExpiryCell product={product} />
                    </td>
                    {canEdit && (
                      <td className="align-right">
                        <div className="row-actions" onClick={(event) => event.stopPropagation()}>
                          {product.is_active ? (
                            <>
                              <Button variant="ghost" onClick={() => openEdit(product)}>
                                Edit
                              </Button>
                              <Button variant="danger" onClick={() => deactivate(product)}>
                                Remove
                              </Button>
                            </>
                          ) : (
                            <Button variant="ghost" onClick={() => restore(product)}>
                              Restore
                            </Button>
                          )}
                        </div>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {modalOpen && (
        <Modal
          title={editing ? (canEdit ? `Edit ${editing.name}` : editing.name) : 'New product'}
          onClose={closeModal}
        >
          <form id="product-form" onSubmit={submit}>
            <fieldset className="plain-fieldset" disabled={!canEdit}>
              <div className="form-grid">
                <div className="span-2">
                  <div className="photo-field">
                    {form.photo ? (
                      <img className="photo-preview" src={form.photo} alt="Product" />
                    ) : (
                      <div className="photo-preview">No photo</div>
                    )}
                    {canEdit && (
                      <div className="photo-actions">
                        <input
                          ref={fileInput}
                          className="file-input"
                          type="file"
                          accept="image/jpeg,image/png,image/webp"
                          onChange={choosePhoto}
                        />
                        <Button variant="ghost" onClick={() => fileInput.current?.click()}>
                          {form.photo ? 'Change photo' : 'Upload photo'}
                        </Button>
                        {form.photo && (
                          <Button variant="ghost" onClick={removePhoto}>
                            Remove photo
                          </Button>
                        )}
                        <span className="photo-hint">JPEG, PNG or WebP. Resized automatically.</span>
                      </div>
                    )}
                  </div>
                </div>

                <Field label="Product code (SKU)">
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

                <div className="span-2 expiry-box">
                  <label className="check-row">
                    <input
                      type="checkbox"
                      checked={form.track_expiry}
                      onChange={(event) => setForm({ ...form, track_expiry: event.target.checked })}
                    />
                    Track expiry for this product
                  </label>
                  {form.track_expiry && (
                    <div className="form-grid">
                      <Field label="Expiry date">
                        <Input
                          type="date"
                          required
                          value={form.expiry_date}
                          onChange={(event) => setForm({ ...form, expiry_date: event.target.value })}
                        />
                      </Field>
                      <Field label="Warn before expiry (days)">
                        <Input
                          type="number"
                          min="1"
                          max="365"
                          value={form.expiry_alert_days}
                          onChange={(event) => setForm({ ...form, expiry_alert_days: event.target.value })}
                        />
                      </Field>
                    </div>
                  )}
                </div>

                <div className="span-2">
                  <Field label="Description">
                    <Textarea
                      rows={2}
                      value={form.description}
                      onChange={(event) => setForm({ ...form, description: event.target.value })}
                    />
                  </Field>
                </div>
              </div>
            </fieldset>
            <div className="form-actions" style={{ marginTop: 14 }}>
              {canEdit && (
                <Button type="submit" disabled={saving}>
                  {saving ? 'Saving…' : editing ? 'Save changes' : 'Create product'}
                </Button>
              )}
              <Button variant="ghost" onClick={closeModal}>
                {canEdit ? 'Cancel' : 'Close'}
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}
