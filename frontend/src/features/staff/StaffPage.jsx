import { useCallback, useEffect, useMemo, useState } from 'react';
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
  Th,
  formatDate,
  useConfirm,
  useFeedback,
  useSort,
} from '../../shared/components/ui';
import { api } from '../../services/client';
import { ROLE_LABELS } from '../../shared/permissions';
import { useAuth } from '../auth/AuthProvider';
import './staff.css';

// Feature 5 - Shop & Staff Management (owner only).
// Create shop branches and staff accounts, give each person a role and a branch.

const ROLE_TONE = { OWNER: 'danger', WAREHOUSE_MANAGER: 'info', SHOP_MANAGER: 'warn', CASHIER: 'neutral' };

const query = (params) => {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== '' && value !== null && value !== undefined) qs.set(key, String(value));
  });
  const text = qs.toString();
  return text ? `?${text}` : '';
};

/** Which kind of location a role works at: shops for shop roles, warehouses for the warehouse manager. */
const kindFor = (role) => (role === 'SHOP_MANAGER' || role === 'CASHIER' ? 'SHOP' : role === 'WAREHOUSE_MANAGER' ? 'WAREHOUSE' : null);

const blankStaff = { full_name: '', email: '', password: '', role: 'CASHIER', location_id: '', phone: '' };

/* ------------------------------------------------------------------ */
/* Staff tab                                                           */
/* ------------------------------------------------------------------ */
function StaffTab({ options, me }) {
  const { setError, setNotice } = useFeedback();
  const confirm = useConfirm();
  const sorter = useSort({ key: 'full_name', dir: 'asc' });

  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [role, setRole] = useState('');
  const [locationId, setLocationId] = useState('');
  const [active, setActive] = useState('');
  const [form, setForm] = useState(null); // create / edit dialog
  const [resetFor, setResetFor] = useState(null);
  const [newPassword, setNewPassword] = useState('');
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setRows(await api.get(`/staff${query({ search: search.trim(), role, location_id: locationId, active })}`));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [search, role, locationId, active]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const timer = setTimeout(load, 250);
    return () => clearTimeout(timer);
  }, [load]);

  const counts = useMemo(() => {
    const out = { active: 0 };
    rows.forEach((r) => {
      if (r.is_active) out.active += 1;
      out[r.role] = (out[r.role] || 0) + 1;
    });
    return out;
  }, [rows]);

  const locationsFor = (formRole) => {
    const kind = kindFor(formRole);
    return options.locations.filter((l) => l.kind === kind);
  };

  const openCreate = () => setForm({ ...blankStaff });
  const openEdit = (person) =>
    setForm({
      id: person.id,
      email: person.email,
      full_name: person.full_name,
      role: person.role,
      location_id: person.location_id ? String(person.location_id) : '',
      phone: person.phone || '',
      isSelf: person.id === me.id,
    });

  const changeRole = (nextRole) =>
    setForm((current) => {
      const stillValid = locationsFor(nextRole).some((l) => String(l.id) === current.location_id);
      return { ...current, role: nextRole, location_id: stillValid ? current.location_id : '' };
    });

  const submit = async (event) => {
    event.preventDefault();
    const needsLocation = kindFor(form.role) === 'SHOP';
    if (needsLocation && !form.location_id) {
      setError('Choose the shop where this person works.');
      return;
    }
    setSaving(true);
    try {
      const hasLocation = kindFor(form.role) && form.location_id;
      if (form.id) {
        const body = {
          full_name: form.full_name,
          phone: form.phone,
          ...(form.isSelf ? {} : { role: form.role }),
          ...(hasLocation ? { location_id: Number(form.location_id) } : { clear_location: true }),
        };
        const saved = await api.patch(`/staff/${form.id}`, body);
        setNotice(`${saved.full_name} updated.`);
      } else {
        const saved = await api.post('/staff', {
          full_name: form.full_name,
          email: form.email,
          password: form.password,
          role: form.role,
          location_id: hasLocation ? Number(form.location_id) : null,
          phone: form.phone || null,
        });
        setNotice(`${saved.full_name} can now sign in as ${ROLE_LABELS[saved.role]}.`);
      }
      setForm(null);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const toggleActive = async (person) => {
    if (person.is_active) {
      const ok = await confirm(`Disable ${person.full_name}? They will be signed out and cannot sign in.`, 'Disable');
      if (!ok) return;
    }
    try {
      await api.patch(`/staff/${person.id}`, { is_active: !person.is_active });
      setNotice(`${person.full_name} ${person.is_active ? 'disabled' : 'enabled'}.`);
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const submitReset = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      const result = await api.post(`/staff/${resetFor.id}/reset-password`, { password: newPassword });
      setNotice(result.message);
      setResetFor(null);
      setNewPassword('');
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const selectedRole = options.roles.find((r) => r.value === form?.role);

  return (
    <>
      <div className="stat-grid">
        <Stat label="Staff accounts" value={rows.length} />
        <Stat label="Active" tone="ok" value={counts.active} />
        <Stat label="Managers" value={(counts.WAREHOUSE_MANAGER || 0) + (counts.SHOP_MANAGER || 0)} />
        <Stat label="Cashiers" value={counts.CASHIER || 0} />
      </div>

      <Card
        title="Staff"
        actions={<Button onClick={openCreate}>+ New staff account</Button>}
      >
        <div className="staff-toolbar">
          <SearchBox value={search} onChange={setSearch} />
          <Select value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="">All roles</option>
            {options.roles.map((r) => (
              <option key={r.value} value={r.value}>
                {r.label}
              </option>
            ))}
          </Select>
          <Select value={locationId} onChange={(e) => setLocationId(e.target.value)}>
            <option value="">All branches</option>
            {options.locations.map((l) => (
              <option key={l.id} value={l.id}>
                {l.name}
              </option>
            ))}
          </Select>
          <Chips
            value={active}
            onChange={setActive}
            options={[
              { value: '', label: 'All' },
              { value: 'true', label: 'Active' },
              { value: 'false', label: 'Disabled' },
            ]}
          />
        </div>

        {loading ? (
          <Skeleton rows={4} />
        ) : rows.length === 0 ? (
          <EmptyState title="No staff match" description="Create an account or change the filters." />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <Th sorter={sorter} k="full_name">Person</Th>
                  <Th sorter={sorter} k="role">Role</Th>
                  <Th sorter={sorter} k="location_name">Works at</Th>
                  <th>Phone</th>
                  <Th sorter={sorter} k="last_login_at">Last sign-in</Th>
                  <Th sorter={sorter} k="is_active">Status</Th>
                  <th className="align-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {sorter.apply(rows).map((person) => (
                  <tr key={person.id} className={person.is_active ? '' : 'row-voided'}>
                    <td>
                      <div className="person-cell">
                        <span className="cell-title">
                          {person.full_name}
                          {person.id === me.id && <Badge tone="info">You</Badge>}
                        </span>
                        <span className="cell-sub">{person.email}</span>
                      </div>
                    </td>
                    <td>
                      <Badge tone={ROLE_TONE[person.role] || 'neutral'}>{ROLE_LABELS[person.role] || person.role}</Badge>
                    </td>
                    <td>{person.location_name || <span className="muted">—</span>}</td>
                    <td className="muted">{person.phone || '—'}</td>
                    <td className="muted">{person.last_login_at ? formatDate(person.last_login_at) : 'Never'}</td>
                    <td>
                      <Badge tone={person.is_active ? 'ok' : 'neutral'}>{person.is_active ? 'Active' : 'Disabled'}</Badge>
                    </td>
                    <td className="align-right">
                      <div className="row-actions">
                        <Button variant="ghost" onClick={() => openEdit(person)}>
                          Edit
                        </Button>
                        <Button variant="ghost" onClick={() => { setResetFor(person); setNewPassword(''); }}>
                          Reset password
                        </Button>
                        {person.id !== me.id && (
                          <Button variant={person.is_active ? 'danger' : 'secondary'} onClick={() => toggleActive(person)}>
                            {person.is_active ? 'Disable' : 'Enable'}
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {form && (
        <Modal title={form.id ? `Edit ${form.full_name}` : 'New staff account'} onClose={() => setForm(null)}>
          <form onSubmit={submit} className="form-stack">
            <div className="form-grid">
              <Field label="Full name">
                <Input
                  required
                  minLength={2}
                  maxLength={120}
                  value={form.full_name}
                  onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                />
              </Field>
              <Field label="Email (sign-in)">
                <Input
                  required
                  type="email"
                  readOnly={Boolean(form.id)}
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                />
              </Field>
              {!form.id && (
                <Field label="Temporary password">
                  <Input
                    required
                    minLength={8}
                    type="text"
                    autoComplete="off"
                    placeholder="8+ characters, letters and a number"
                    value={form.password}
                    onChange={(e) => setForm({ ...form, password: e.target.value })}
                  />
                </Field>
              )}
              <Field label="Phone (optional)">
                <Input maxLength={30} value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
              </Field>
              <Field label="Role">
                <Select value={form.role} disabled={form.isSelf} onChange={(e) => changeRole(e.target.value)}>
                  {options.roles.map((r) => (
                    <option key={r.value} value={r.value}>
                      {r.label}
                    </option>
                  ))}
                </Select>
                {selectedRole && <p className="role-help">{form.isSelf ? 'You cannot change your own role.' : selectedRole.help}</p>}
              </Field>
              {kindFor(form.role) && (
                <Field label={kindFor(form.role) === 'SHOP' ? 'Shop' : 'Warehouse (optional)'}>
                  <Select
                    required={kindFor(form.role) === 'SHOP'}
                    value={form.location_id}
                    onChange={(e) => setForm({ ...form, location_id: e.target.value })}
                  >
                    <option value="">{kindFor(form.role) === 'SHOP' ? 'Choose a shop…' : 'Any warehouse'}</option>
                    {locationsFor(form.role).map((l) => (
                      <option key={l.id} value={l.id}>
                        {l.name}
                      </option>
                    ))}
                  </Select>
                </Field>
              )}
            </div>
            <div className="form-actions">
              <Button type="submit" disabled={saving}>
                {saving ? 'Saving…' : form.id ? 'Save changes' : 'Create account'}
              </Button>
              <Button variant="ghost" onClick={() => setForm(null)}>
                Cancel
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {resetFor && (
        <Modal title={`Reset password · ${resetFor.full_name}`} small onClose={() => setResetFor(null)}>
          <form onSubmit={submitReset} className="form-stack">
            <Field label="New password">
              <Input
                required
                minLength={8}
                type="text"
                autoComplete="off"
                placeholder="8+ characters, letters and a number"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
              />
            </Field>
            <p className="role-help">Share it with {resetFor.full_name} privately. They can sign in with it straight away.</p>
            <div className="form-actions">
              <Button type="submit" disabled={saving}>
                {saving ? 'Saving…' : 'Set password'}
              </Button>
              <Button variant="ghost" onClick={() => setResetFor(null)}>
                Cancel
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}

/* ------------------------------------------------------------------ */
/* Shops tab                                                           */
/* ------------------------------------------------------------------ */
function ShopsTab({ onChanged }) {
  const { setError, setNotice } = useFeedback();
  const confirm = useConfirm();
  const [shops, setShops] = useState([]);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setShops(await api.get('/shops'));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    load();
  }, [load]);

  const submit = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      if (form.id) {
        await api.patch(`/shops/${form.id}`, { name: form.name, address: form.address, phone: form.phone });
        setNotice(`${form.name} updated.`);
      } else {
        await api.post('/shops', {
          name: form.name,
          kind: form.kind,
          address: form.address || null,
          phone: form.phone || null,
        });
        setNotice(`${form.name} created. Assign staff to it from the Staff tab.`);
      }
      setForm(null);
      await load();
      onChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const toggle = async (shop) => {
    if (shop.is_active) {
      const ok = await confirm(`Deactivate ${shop.name}? It will disappear from billing and stock screens.`, 'Deactivate');
      if (!ok) return;
    }
    try {
      await api.patch(`/shops/${shop.id}`, { is_active: !shop.is_active });
      setNotice(`${shop.name} ${shop.is_active ? 'deactivated' : 'reactivated'}.`);
      await load();
      onChanged();
    } catch (err) {
      setError(err.message);
    }
  };

  const activeShops = shops.filter((s) => s.is_active);
  return (
    <>
      <div className="stat-grid">
        <Stat label="Shop branches" value={activeShops.filter((s) => s.kind === 'SHOP').length} />
        <Stat label="Warehouses" value={activeShops.filter((s) => s.kind === 'WAREHOUSE').length} />
        <Stat label="Staff assigned" value={activeShops.reduce((sum, s) => sum + s.staff_count, 0)} />
        <Stat label="Inactive" value={shops.length - activeShops.length} />
      </div>

      <Card
        title="Branches"
        actions={
          <Button onClick={() => setForm({ name: '', kind: 'SHOP', address: '', phone: '' })}>+ New branch</Button>
        }
      >
        {loading ? (
          <Skeleton rows={3} />
        ) : shops.length === 0 ? (
          <EmptyState title="No branches yet" />
        ) : (
          <div className="shop-grid">
            {shops.map((shop) => (
              <article key={shop.id} className={`shop-card ${shop.is_active ? '' : 'is-off'}`}>
                <div className="shop-card-top">
                  <div>
                    <h3>{shop.name}</h3>
                    <div className="cell-sub">{shop.address || 'No address yet'}</div>
                    {shop.phone && <div className="cell-sub">{shop.phone}</div>}
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 4, alignItems: 'flex-end' }}>
                    <Badge tone={shop.kind === 'SHOP' ? 'info' : 'warn'}>{shop.kind === 'SHOP' ? 'Shop' : 'Warehouse'}</Badge>
                    {shop.is_primary && <Badge tone="neutral">Main</Badge>}
                    {!shop.is_active && <Badge tone="danger">Inactive</Badge>}
                  </div>
                </div>
                <div className="shop-meta">
                  <div>
                    <small>Staff</small>
                    <strong>{shop.staff_count}</strong>
                  </div>
                  <div>
                    <small>Units in stock</small>
                    <strong>{shop.units_in_stock}</strong>
                  </div>
                </div>
                <div className="shop-card-foot">
                  <Button
                    variant="ghost"
                    onClick={() => setForm({ id: shop.id, name: shop.name, kind: shop.kind, address: shop.address || '', phone: shop.phone || '' })}
                  >
                    Edit
                  </Button>
                  {!shop.is_primary && (
                    <Button variant={shop.is_active ? 'danger' : 'secondary'} onClick={() => toggle(shop)}>
                      {shop.is_active ? 'Deactivate' : 'Reactivate'}
                    </Button>
                  )}
                </div>
              </article>
            ))}
          </div>
        )}
      </Card>

      {form && (
        <Modal title={form.id ? `Edit ${form.name}` : 'New branch'} small onClose={() => setForm(null)}>
          <form onSubmit={submit} className="form-stack">
            <Field label="Branch name">
              <Input required minLength={2} maxLength={100} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </Field>
            {!form.id && (
              <Field label="Type">
                <Select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}>
                  <option value="SHOP">Shop (sells to customers)</option>
                  <option value="WAREHOUSE">Warehouse (stores stock)</option>
                </Select>
              </Field>
            )}
            <Field label="Address">
              <Input maxLength={255} value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
            </Field>
            <Field label="Phone">
              <Input maxLength={30} value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            </Field>
            <div className="form-actions">
              <Button type="submit" disabled={saving}>
                {saving ? 'Saving…' : form.id ? 'Save changes' : 'Create branch'}
              </Button>
              <Button variant="ghost" onClick={() => setForm(null)}>
                Cancel
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}

/* ------------------------------------------------------------------ */
/* Page                                                                */
/* ------------------------------------------------------------------ */
export default function StaffPage() {
  const { user } = useAuth();
  const { setError } = useFeedback();
  const [tab, setTab] = useState('staff');
  const [options, setOptions] = useState(null);

  const loadOptions = useCallback(async () => {
    try {
      setOptions(await api.get('/staff/options'));
    } catch (err) {
      setError(err.message);
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadOptions();
  }, [loadOptions]);

  return (
    <>
      <PageHeader title="Shops & Staff" />
      <div className="tabs" role="tablist">
        <button type="button" className={`tab ${tab === 'staff' ? 'is-active' : ''}`} onClick={() => setTab('staff')}>
          Staff accounts
        </button>
        <button type="button" className={`tab ${tab === 'shops' ? 'is-active' : ''}`} onClick={() => setTab('shops')}>
          Shops &amp; warehouses
        </button>
      </div>
      {!options ? (
        <Skeleton rows={4} />
      ) : tab === 'staff' ? (
        <StaffTab options={options} me={user} />
      ) : (
        <ShopsTab onChanged={loadOptions} />
      )}
    </>
  );
}
