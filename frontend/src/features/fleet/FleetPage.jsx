import { useCallback, useEffect, useState } from 'react';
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
  formatDate,
  Chips,
  SearchBox,
  Stat,
  Th,
  useConfirm,
  useFeedback,
  useSort,
} from '../../shared/components/ui';
import { api } from '../../services/client';
import ShipmentsPanel from './ShipmentsPanel';

const VEHICLE_STATUSES = ['AVAILABLE', 'IN_TRANSIT', 'MAINTENANCE'];
const DRIVER_STATUSES = ['ACTIVE', 'ON_LEAVE', 'INACTIVE'];

const statusTone = { AVAILABLE: 'ok', IN_TRANSIT: 'info', MAINTENANCE: 'warn', ACTIVE: 'ok', ON_LEAVE: 'warn', INACTIVE: 'neutral' };

const blankVehicle = { plate_number: '', model: '', capacity_kg: '0', status: 'AVAILABLE' };
const blankDriver = { full_name: '', phone: '', license_number: '', license_expiry: '', status: 'ACTIVE', user_id: '', login_email: '', login_password: '' };

export default function FleetPage() {
  const [vehicles, setVehicles] = useState([]);
  const [drivers, setDrivers] = useState([]);
  const [accounts, setAccounts] = useState([]);
  const [loading, setLoading] = useState(true);
  const { setError, setNotice } = useFeedback();
  const confirm = useConfirm();

  const [vehicleModal, setVehicleModal] = useState(null);
  const [vehicleForm, setVehicleForm] = useState(blankVehicle);
  const [driverModal, setDriverModal] = useState(null);
  const [driverForm, setDriverForm] = useState(blankDriver);
  const [saving, setSaving] = useState(false);
  const [vf, setVf] = useState('');
  const [dq, setDq] = useState('');
  const vSort = useSort({ key: 'plate_number', dir: 'asc' });
  const dSort = useSort({ key: 'full_name', dir: 'asc' });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [vehicleList, driverList, accountList] = await Promise.all([
        api.get('/fleet/vehicles'),
        api.get('/fleet/drivers'),
        api.get('/fleet/driver-accounts'),
      ]);
      setVehicles(vehicleList);
      setDrivers(driverList);
      setAccounts(accountList);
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

  const openVehicle = (vehicle) => {
    setVehicleModal(vehicle || { id: null });
    setVehicleForm(
      vehicle
        ? {
            plate_number: vehicle.plate_number,
            model: vehicle.model,
            capacity_kg: String(vehicle.capacity_kg),
            status: vehicle.status,
          }
        : blankVehicle
    );
    setError('');
  };

  const openDriver = (driver) => {
    setDriverModal(driver || { id: null });
    setDriverForm(
      driver
        ? {
            full_name: driver.full_name,
            phone: driver.phone,
            license_number: driver.license_number,
            license_expiry: driver.license_expiry || '',
            status: driver.status,
            user_id: driver.user_id ? String(driver.user_id) : '',
          }
        : blankDriver
    );
    setError('');
  };

  const saveVehicle = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError('');
    try {
      const payload = {
        plate_number: vehicleForm.plate_number.trim(),
        model: vehicleForm.model.trim(),
        capacity_kg: Number(vehicleForm.capacity_kg || 0),
        status: vehicleForm.status,
      };
      if (vehicleModal?.id) {
        await api.patch(`/fleet/vehicles/${vehicleModal.id}`, payload);
        setNotice(`Vehicle ${payload.plate_number} updated.`);
      } else {
        await api.post('/fleet/vehicles', payload);
        setNotice(`Vehicle ${payload.plate_number} added to the fleet.`);
      }
      setVehicleModal(null);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const saveDriver = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError('');
    try {
      const payload = {
        full_name: driverForm.full_name.trim(),
        phone: driverForm.phone.trim(),
        license_number: driverForm.license_number.trim(),
        license_expiry: driverForm.license_expiry || null,
        status: driverForm.status,
        user_id: driverForm.user_id && driverForm.user_id !== 'new' ? Number(driverForm.user_id) : null,
        ...(driverForm.user_id === 'new'
          ? { login_email: driverForm.login_email.trim(), login_password: driverForm.login_password }
          : {}),
      };
      if (driverModal?.id) {
        await api.patch(`/fleet/drivers/${driverModal.id}`, payload);
        setNotice(`Driver ${payload.full_name} updated.`);
      } else {
        await api.post('/fleet/drivers', payload);
        setNotice(`Driver ${payload.full_name} registered.`);
      }
      setDriverModal(null);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const assignDriver = async (vehicle, driverId) => {
    setError('');
    try {
      // A driver already on another vehicle is moved here, after the user agrees.
      const current = vehicles.find((v) => v.driver_id === Number(driverId) && v.id !== vehicle.id);
      if (current && !(await confirm(`Move this driver from ${current.plate_number} to ${vehicle.plate_number}?`))) return;
      await api.patch(`/fleet/vehicles/${vehicle.id}/driver`, {
        driver_id: driverId ? Number(driverId) : null,
        move: Boolean(current),
      });
      setNotice(
        driverId ? 'Driver assigned.' : `Driver unassigned from ${vehicle.plate_number}.`
      );
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const removeVehicle = async (vehicle) => {
    if (!(await confirm(`Delete vehicle ${vehicle.plate_number}?`))) return;
    try {
      await api.del(`/fleet/vehicles/${vehicle.id}`);
      setNotice('Vehicle deleted.');
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  const removeDriver = async (driver) => {
    if (!(await confirm(`Delete driver ${driver.full_name}?`))) return;
    try {
      await api.del(`/fleet/drivers/${driver.id}`);
      setNotice('Driver deleted.');
      await load();
    } catch (err) {
      setError(err.message);
    }
  };

  // Every active driver can be picked; one already on another vehicle is moved (after a confirm).
  const availableDrivers = () => drivers.filter((driver) => driver.status === 'ACTIVE');
  const driverLabel = (driver, vehicleId) => {
    const owner = vehicles.find((vehicle) => vehicle.driver_id === driver.id);
    return owner && owner.id !== vehicleId ? `${driver.full_name} (on ${owner.plate_number})` : driver.full_name;
  };

  const shownVehicles = vehicles.filter((vehicle) => !vf || vehicle.status === vf);
  const needle = dq.trim().toLowerCase();
  const shownDrivers = drivers.filter((driver) =>
    `${driver.full_name} ${driver.license_number} ${driver.phone}`.toLowerCase().includes(needle)
  );

  return (
    <>
      <PageHeader
        title="Vehicle & Driver Management"
      />

      <div className="stat-grid">
        <Stat label="Vehicles" value={vehicles.length} />
        <Stat label="Available now" tone="ok" onClick={() => setVf(vf === 'AVAILABLE' ? '' : 'AVAILABLE')} active={vf === 'AVAILABLE'} value={vehicles.filter((vehicle) => vehicle.status === 'AVAILABLE').length} />
        <Stat label="Drivers" value={drivers.length} />
        <Stat label="Unassigned vehicles" value={vehicles.filter((vehicle) => !vehicle.driver_id).length} />
      </div>

      <Card
        title="Fleet vehicles"
        actions={<Button onClick={() => openVehicle(null)}>+ Add vehicle</Button>}
      >
        <div className="toolbar">
          <Chips
            value={vf}
            onChange={setVf}
            options={[
              { value: '', label: 'All', count: vehicles.length },
              ...VEHICLE_STATUSES.map((status) => ({
                value: status,
                label: status.replace('_', ' ').charAt(0) + status.replace('_', ' ').slice(1).toLowerCase(),
                count: vehicles.filter((vehicle) => vehicle.status === status).length,
              })),
            ]}
          />
        </div>

        {loading ? (
          <Skeleton rows={3} />
        ) : shownVehicles.length === 0 ? (
          <EmptyState title="No vehicles" />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <Th sorter={vSort} k="plate_number">Plate number</Th>
                  <Th sorter={vSort} k="model">Model</Th>
                  <Th sorter={vSort} k="capacity_kg" className="align-right">Capacity</Th>
                  <Th sorter={vSort} k="status">Status</Th>
                  <Th sorter={vSort} k="driver_name">Driver</Th>
                  <th className="align-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {vSort.apply(shownVehicles).map((vehicle) => (
                  <tr key={vehicle.id}>
                    <td>
                      <span className="plate-tag">{vehicle.plate_number}</span>
                    </td>
                    <td>{vehicle.model}</td>
                    <td className="align-right mono">{vehicle.capacity_kg} kg</td>
                    <td>
                      <Badge tone={statusTone[vehicle.status] || 'neutral'}>
                        {vehicle.status.replace('_', ' ')}
                      </Badge>
                    </td>
                    <td>
                      <Select
                        value={vehicle.driver_id ?? ''}
                        onChange={(event) => assignDriver(vehicle, event.target.value)}
                      >
                        <option value="">Unassigned</option>
                        {availableDrivers().map((driver) => (
                          <option key={driver.id} value={driver.id}>
                            {driverLabel(driver, vehicle.id)}
                          </option>
                        ))}
                      </Select>
                    </td>
                    <td className="align-right">
                      <div className="row-actions">
                        <Button variant="ghost" onClick={() => openVehicle(vehicle)}>
                          Edit
                        </Button>
                        <Button variant="danger" onClick={() => removeVehicle(vehicle)}>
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

      <Card
        title="Drivers"
        actions={<Button onClick={() => openDriver(null)}>+ Add driver</Button>}
      >
        <div className="toolbar">
          <SearchBox value={dq} onChange={setDq} />
        </div>

        {loading ? (
          <Skeleton rows={3} />
        ) : shownDrivers.length === 0 ? (
          <EmptyState title="No drivers" />
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <Th sorter={dSort} k="full_name">Name</Th>
                  <Th sorter={dSort} k="phone">Phone</Th>
                  <Th sorter={dSort} k="license_number">Licence</Th>
                  <Th sorter={dSort} k="license_expiry">Expires</Th>
                  <Th sorter={dSort} k="status">Status</Th>
                  <th className="align-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {dSort.apply(shownDrivers).map((driver) => (
                  <tr key={driver.id}>
                    <td>
                      <div className="cell-title">{driver.full_name}</div>
                      <div className="cell-sub">
                        {vehicles.find((vehicle) => vehicle.driver_id === driver.id)?.plate_number ||
                          'Not assigned'}
                      </div>
                    </td>
                    <td className="mono">{driver.phone}</td>
                    <td className="mono">{driver.license_number}</td>
                    <td className="muted">{formatDate(driver.license_expiry)}</td>
                    <td>
                      <Badge tone={statusTone[driver.status] || 'neutral'}>
                        {driver.status.replace('_', ' ')}
                      </Badge>
                    </td>
                    <td className="align-right">
                      <div className="row-actions">
                        <Button variant="ghost" onClick={() => openDriver(driver)}>
                          Edit
                        </Button>
                        <Button variant="danger" onClick={() => removeDriver(driver)}>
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

      <ShipmentsPanel vehicles={vehicles} drivers={drivers} onChanged={load} />

      {vehicleModal && (
        <Modal
          title={vehicleModal.id ? 'Edit vehicle' : 'Add vehicle'}
          onClose={() => setVehicleModal(null)}
        >
          <form onSubmit={saveVehicle} className="form-stack">
            <Field label="Plate number">
              <Input
                required
                value={vehicleForm.plate_number}
                onChange={(event) => setVehicleForm({ ...vehicleForm, plate_number: event.target.value })}
              />
            </Field>
            <Field label="Model">
              <Input
                required
                value={vehicleForm.model}
                onChange={(event) => setVehicleForm({ ...vehicleForm, model: event.target.value })}
              />
            </Field>
            <Field label="Capacity (kg)">
              <Input
                type="number"
                min="0"
                value={vehicleForm.capacity_kg}
                onChange={(event) => setVehicleForm({ ...vehicleForm, capacity_kg: event.target.value })}
              />
            </Field>
            <Field label="Status">
              <Select
                value={vehicleForm.status}
                onChange={(event) => setVehicleForm({ ...vehicleForm, status: event.target.value })}
              >
                {VEHICLE_STATUSES.map((status) => (
                  <option key={status} value={status}>
                    {status.replace('_', ' ')}
                  </option>
                ))}
              </Select>
            </Field>
            <div className="form-actions">
              <Button type="submit" disabled={saving}>
                {saving ? 'Saving…' : 'Save vehicle'}
              </Button>
              <Button variant="ghost" onClick={() => setVehicleModal(null)}>
                Cancel
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {driverModal && (
        <Modal
          title={driverModal.id ? 'Edit driver' : 'Add driver'}
          onClose={() => setDriverModal(null)}
        >
          <form onSubmit={saveDriver} className="form-stack">
            <Field label="Full name">
              <Input
                required
                value={driverForm.full_name}
                onChange={(event) => setDriverForm({ ...driverForm, full_name: event.target.value })}
              />
            </Field>
            <Field label="Phone">
              <Input
                required
                value={driverForm.phone}
                onChange={(event) => setDriverForm({ ...driverForm, phone: event.target.value })}
              />
            </Field>
            <Field label="Licence number">
              <Input
                required
                value={driverForm.license_number}
                onChange={(event) => setDriverForm({ ...driverForm, license_number: event.target.value })}
              />
            </Field>
            <Field label="Licence expiry">
              <Input
                type="date"
                value={driverForm.license_expiry}
                onChange={(event) => setDriverForm({ ...driverForm, license_expiry: event.target.value })}
              />
            </Field>
            <Field label="Login account (for the driver panel)">
              <Select
                value={driverForm.user_id}
                onChange={(event) => setDriverForm({ ...driverForm, user_id: event.target.value })}
              >
                <option value="">None</option>
                <option value="new">+ Create a new login for this driver</option>
                {accounts
                  .filter((account) => !drivers.some((d) => d.user_id === account.id && d.id !== driverModal.id))
                  .map((account) => (
                    <option key={account.id} value={account.id}>
                      {account.full_name} ({account.email})
                    </option>
                  ))}
              </Select>
            </Field>
            {driverForm.user_id === 'new' && (
              <>
                <Field label="Driver's login email">
                  <Input
                    required
                    type="email"
                    autoComplete="off"
                    value={driverForm.login_email}
                    onChange={(event) => setDriverForm({ ...driverForm, login_email: event.target.value })}
                  />
                </Field>
                <Field label="Password (8+ characters, a letter and a number)">
                  <Input
                    required
                    type="password"
                    minLength={8}
                    autoComplete="new-password"
                    value={driverForm.login_password}
                    onChange={(event) => setDriverForm({ ...driverForm, login_password: event.target.value })}
                  />
                </Field>
              </>
            )}
            <Field label="Status">
              <Select
                value={driverForm.status}
                onChange={(event) => setDriverForm({ ...driverForm, status: event.target.value })}
              >
                {DRIVER_STATUSES.map((status) => (
                  <option key={status} value={status}>
                    {status.replace('_', ' ')}
                  </option>
                ))}
              </Select>
            </Field>
            <div className="form-actions">
              <Button type="submit" disabled={saving}>
                {saving ? 'Saving…' : 'Save driver'}
              </Button>
              <Button variant="ghost" onClick={() => setDriverModal(null)}>
                Cancel
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}
