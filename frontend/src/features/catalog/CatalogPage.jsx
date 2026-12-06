import { useCallback, useEffect, useState } from 'react';
import {
  Button,
  Card,
  EmptyState,
  Field,
  Input,
  PageHeader,
  Skeleton,
  Textarea,
  SearchBox,
  useConfirm,
  useFeedback,
} from '../../shared/components/ui';
import { api } from '../../services/client';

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
};

const emptyForm = (resource) =>
  Object.fromEntries(resource.fields.map((field) => [field.key, '']));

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
    setForm(Object.fromEntries(resource.fields.map((field) => [field.key, row[field.key] ?? ''])));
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
        resource.fields.map((field) => [field.key, form[field.key]?.trim() || null])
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
  const visible = rows.filter((row) => !needle || `${row.name} ${row.symbol ?? ''} ${row.description ?? ''}`.toLowerCase().includes(needle));

  return (
    <>
      <PageHeader
        title="Category, Brand & Unit Management"
      />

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
        <Card
          title={editingId ? `Edit ${resource.singular}` : `Add ${resource.singular}`}
        >
          <form onSubmit={submit} className="form-stack">
            {resource.fields.map((field) => (
              <Field key={field.key} label={field.label}>
                {field.type === 'textarea' ? (
                  <Textarea
                    rows={3}
                    value={form[field.key] ?? ''}
                   
                    onChange={(event) =>
                      setForm({ ...form, [field.key]: event.target.value })
                    }
                  />
                ) : (
                  <Input
                    value={form[field.key] ?? ''}
                   
                    required={field.required}
                    onChange={(event) =>
                      setForm({ ...form, [field.key]: event.target.value })
                    }
                  />
                )}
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

        <Card title={resource.title} actions={<SearchBox value={query} onChange={setQuery} />}>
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
                    <tr key={row.id} className={`is-clickable ${editingId === row.id ? 'is-editing' : ''}`} onClick={() => startEdit(row)}>
                      {resource.columns.map((column) => (
                        <td key={column.key} className={column.muted ? 'muted' : ''}>
                          {row[column.key] || '—'}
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
    </>
  );
}
