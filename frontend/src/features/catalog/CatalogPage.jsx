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
  Textarea,
  SearchBox,
  useConfirm,
  useFeedback,
} from '../../shared/components/ui';
import { api } from '../../services/client';
import SupplierProducts from './SupplierProducts';
import UnitConverter from './UnitConverter';

const PAYMENT_TERMS = ['Cash on Delivery', 'Net 7', 'Net 15', 'Net 30', 'Net 60'];

const stars = (row) => {
  if (!row.total_deliveries) return <span className="muted">No ratings yet</span>;
  const filled = Math.round(Number(row.rating));
  return (
    <span className="mono">
      {'★'.repeat(filled)}
      {'☆'.repeat(5 - filled)} {Number(row.rating).toFixed(1)}
    </span>
  );
};

const RESOURCES = {
  categories: {
    singular: 'category',
    title: 'Categories',
    path: '/catalog/categories',
    columns: [
      { key: 'name', label: 'Name' },
      { key: 'description', label: 'Description', muted: true },
    ],
    fields: [
      { key: 'name', label: 'Category name', placeholder: 'Beverages', required: true },
      { key: 'description', label: 'Description', type: 'textarea', placeholder: 'Optional note' },
    ],
  },
  brands: {
    singular: 'brand',
    title: 'Brands',
    path: '/catalog/brands',
    columns: [
      { key: 'name', label: 'Name' },
      { key: 'description', label: 'Description', muted: true },
    ],
    fields: [
      { key: 'name', label: 'Brand name', placeholder: 'FreshCo', required: true },
      { key: 'description', label: 'Description', type: 'textarea', placeholder: 'Optional note' },
    ],
  },
  units: {
    singular: 'unit',
    title: 'Units',
    path: '/catalog/units',
    columns: [
      { key: 'name', label: 'Unit name' },
      { key: 'symbol', label: 'Symbol' },
    ],
    fields: [
      { key: 'name', label: 'Unit name', placeholder: 'Kilogram', required: true },
      { key: 'symbol', label: 'Symbol', placeholder: 'kg', required: true },
    ],
  },
  suppliers: {
    singular: 'supplier',
    title: 'Suppliers',
    path: '/catalog/suppliers',
    columns: [
      { key: 'code', label: 'Code', render: (row) => <span className="mono muted">{row.code || '—'}</span> },
      { key: 'name', label: 'Name', render: (row) => <span className="cell-title">{row.name}</span> },
      { key: 'contact_person', label: 'Contact' },
      { key: 'phone', label: 'Phone', render: (row) => <span className="mono">{row.phone || '—'}</span> },
      { key: 'payment_terms', label: 'Terms' },
      { key: 'rating', label: 'Rating', render: stars },
      { key: 'product_count', label: 'Products', render: (row) => <span className="mono">{row.product_count ?? 0}</span> },
      {
        key: 'is_active',
        label: 'Status',
        render: (row) => <Badge tone={row.is_active ? 'ok' : 'neutral'}>{row.is_active ? 'Active' : 'Inactive'}</Badge>,
      },
    ],
    fields: [
      { key: 'name', label: 'Supplier name', placeholder: 'Sweet Source Ltd.', required: true },
      { key: 'contact_person', label: 'Contact person', placeholder: 'Rahim Uddin' },
      { key: 'email', label: 'Email', inputType: 'email', placeholder: 'sales@supplier.com' },
      { key: 'phone', label: 'Phone', placeholder: '+8801XXXXXXXXX' },
      {
        key: 'payment_terms',
        label: 'Payment terms',
        type: 'select',
        options: PAYMENT_TERMS.map((t) => ({ value: t, label: t })),
        default: 'Net 30',
        required: true,
      },
      {
        key: 'is_active',
        label: 'Status',
        type: 'boolean',
        options: [
          { value: 'true', label: 'Active' },
          { value: 'false', label: 'Inactive' },
        ],
        default: 'true',
      },
      { key: 'address', label: 'Address', type: 'textarea', placeholder: 'Optional' },
    ],
  },
};

const emptyForm = (resource) =>
  Object.fromEntries(resource.fields.map((field) => [field.key, field.default ?? '']));

export default function CatalogPage() {
  const [tab, setTab] = useState('categories');
  const [rows, setRows] = useState([]);
  const [form, setForm] = useState(() => emptyForm(RESOURCES.categories));
  const [editingId, setEditingId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [query, setQuery] = useState('');
  const { setError, setNotice } = useFeedback();
  const confirm = useConfirm();

  const resource = RESOURCES[tab];

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setRows(await api.get(resource.path));
      setError('');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [resource.path]);

  useEffect(() => {
    load();
    setForm(emptyForm(resource));
    setEditingId(null);
    setQuery('');
  }, [load, resource]);

  const startEdit = (row) => {
    setEditingId(row.id);
    setForm(
      Object.fromEntries(
        resource.fields.map((field) => {
          const value = row[field.key];
          return [field.key, value === null || value === undefined ? '' : String(value)];
        })
      )
    );
    setNotice('');
  };

  const resetForm = () => {
    setEditingId(null);
    setForm(emptyForm(resource));
  };

  const submit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError('');
    setNotice('');
    try {
      const payload = Object.fromEntries(
        resource.fields.map((field) => {
          const raw = (form[field.key] ?? '').toString().trim();
          if (field.type === 'boolean') return [field.key, raw === 'true'];
          return [field.key, raw || null];
        })
      );
      if (editingId) {
        await api.patch(`${resource.path}/${editingId}`, payload);
        setNotice(`${resource.singular} updated.`);
      } else {
        await api.post(resource.path, payload);
        setNotice(`${resource.singular} added.`);
      }
      resetForm();
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const remove = async (row) => {
    if (!(await confirm(`Delete ${resource.singular} "${row.name}"?`))) return;
    setError('');
    setNotice('');
    try {
      await api.del(`${resource.path}/${row.id}`);
      setNotice(`${resource.singular} deleted.`);
      if (editingId === row.id) resetForm();
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const needle = query.trim().toLowerCase();
  const visible = rows.filter(
    (row) =>
      !needle ||
      `${row.name} ${row.symbol ?? ''} ${row.description ?? ''} ${row.code ?? ''} ${row.contact_person ?? ''} ${row.email ?? ''} ${row.phone ?? ''}`
        .toLowerCase()
        .includes(needle)
  );

  const renderInput = (field) => {
    const value = form[field.key] ?? '';
    const onChange = (event) => setForm({ ...form, [field.key]: event.target.value });
    if (field.type === 'textarea') {
      return <Textarea rows={3} value={value} onChange={onChange} />;
    }
    if (field.type === 'select' || field.type === 'boolean') {
      return (
        <Select value={value} required={field.required} onChange={onChange}>
          {field.options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </Select>
      );
    }
    return (
      <Input
        type={field.inputType}
        value={value}
        placeholder={field.placeholder}
        required={field.required}
        onChange={onChange}
      />
    );
  };

  return (
    <>
      <PageHeader title="Category, Brand, Unit & Supplier Management" />

      <div className="tabs">
        {Object.entries(RESOURCES).map(([key, item]) => (
          <button
            key={key}
            type="button"
            className={`tab ${tab === key ? 'is-active' : ''}`}
            onClick={() => setTab(key)}
          >
            {item.title}
          </button>
        ))}
      </div>

      <div className="split">
        <Card title={editingId ? `Edit ${resource.singular}` : `Add ${resource.singular}`}>
          <form onSubmit={submit} className="form-stack">
            {resource.fields.map((field) => (
              <Field key={field.key} label={field.label}>
                {renderInput(field)}
              </Field>
            ))}
            <div className="form-actions">
              <Button type="submit" disabled={saving}>
                {saving ? 'Saving…' : editingId ? 'Save changes' : `Add ${resource.singular}`}
              </Button>
              {editingId && (
                <Button variant="ghost" onClick={resetForm}>
                  Cancel
                </Button>
              )}
            </div>
          </form>
        </Card>

        <Card
          title={`${resource.title}${!loading ? ` (${visible.length})` : ''}`}
          actions={<SearchBox value={query} onChange={setQuery} />}
        >
          {loading ? (
            <Skeleton rows={4} />
          ) : visible.length === 0 ? (
            <EmptyState title="Nothing here yet" />
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    {resource.columns.map((column) => (
                      <th key={column.key}>{column.label}</th>
                    ))}
                    <th className="align-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {visible.map((row) => (
                    <tr
                      key={row.id}
                      className={`is-clickable ${editingId === row.id ? 'is-editing' : ''}`}
                      onClick={() => startEdit(row)}
                    >
                      {resource.columns.map((column) => (
                        <td key={column.key} className={column.muted ? 'muted' : ''}>
                          {column.render ? column.render(row) : row[column.key] || '—'}
                        </td>
                      ))}
                      <td className="align-right">
                        <div className="row-actions" onClick={(event) => event.stopPropagation()}>
                          <Button variant="ghost" onClick={() => startEdit(row)}>
                            Edit
                          </Button>
                          <Button variant="danger" onClick={() => remove(row)}>
                            Delete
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
      </div>

      {tab === 'units' && <UnitConverter />}

      {tab === 'suppliers' && editingId && (
        <SupplierProducts supplierId={editingId} onChanged={load} />
      )}
    </>
  );
}
