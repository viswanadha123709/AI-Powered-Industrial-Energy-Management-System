import { useCallback, useEffect, useMemo, useState } from 'react';
import type { FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { FormInput } from '../components/FormInput';
import { ErrorBanner, LoadingState } from '../components/PageStateBanner';
import { StatusBadge, powerStatusTone } from '../components/StatusBadge';
import { extractApiErrors } from '../services/api';
import {
  createAppliance,
  createThreshold,
  deleteAppliance,
  fetchAppliances,
  fetchChannels,
  fetchDevices,
  fetchThresholds,
  updateThreshold,
} from '../services/consumerService';
import type {
  Appliance,
  ApplianceThreshold,
  Device,
  DeviceChannel,
} from '../types/consumer';
import { formatMetric } from '../utils/formatters';

interface ThresholdFormState {
  minVoltage: string;
  maxVoltage: string;
  maxCurrent: string;
  maxPower: string;
  maxTemperature: string;
  emergencyMultiplier: string;
}

function parseOptionalNumber(raw: string): number | null {
  const trimmed = raw.trim();
  if (!trimmed) return null;
  const num = Number(trimmed);
  return Number.isFinite(num) ? num : null;
}

export function ApplianceManagement() {
  const [devices, setDevices] = useState<Device[]>([]);
  const [channels, setChannels] = useState<DeviceChannel[]>([]);
  const [appliances, setAppliances] = useState<Appliance[]>([]);
  const [thresholds, setThresholds] = useState<ApplianceThreshold[]>([]);

  const [selectedChannelId, setSelectedChannelId] = useState<string>('');
  const [name, setName] = useState('');
  const [applianceType, setApplianceType] = useState('');
  const [ratedPower, setRatedPower] = useState('');
  const [isControllable, setIsControllable] = useState(true);

  const [formErrors, setFormErrors] = useState<Record<string, string>>({});
  const [submitErrors, setSubmitErrors] = useState<string[]>([]);
  const [successMsg, setSuccessMsg] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const [isLoading, setIsLoading] = useState(true);
  const [errors, setErrors] = useState<string[]>([]);

  const [deleteTarget, setDeleteTarget] = useState<Appliance | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  // Threshold editor modal state
  const [thresholdTarget, setThresholdTarget] = useState<Appliance | null>(null);
  const [thresholdForm, setThresholdForm] = useState<ThresholdFormState>({
    minVoltage: '',
    maxVoltage: '',
    maxCurrent: '',
    maxPower: '',
    maxTemperature: '',
    emergencyMultiplier: '2.0',
  });
  const [thresholdErrors, setThresholdErrors] = useState<string[]>([]);
  const [isSavingThreshold, setIsSavingThreshold] = useState(false);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    const results = await Promise.allSettled([
      fetchDevices(),
      fetchChannels(),
      fetchAppliances(),
      fetchThresholds(),
    ]);
    const labels = ['Devices', 'Channels', 'Appliances', 'Thresholds'];
    const nextErrors: string[] = [];

    if (results[0].status === 'fulfilled') setDevices(results[0].value);
    if (results[1].status === 'fulfilled') setChannels(results[1].value);
    if (results[2].status === 'fulfilled') setAppliances(results[2].value);
    if (results[3].status === 'fulfilled') setThresholds(results[3].value);

    results.forEach((res, idx) => {
      if (res.status === 'rejected') {
        nextErrors.push(`${labels[idx]}: ${extractApiErrors(res.reason)[0]}`);
      }
    });

    setErrors(nextErrors);
    setIsLoading(false);
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const deviceById = useMemo(
    () => new Map(devices.map((d) => [d.id, d])),
    [devices]
  );
  const channelById = useMemo(
    () => new Map(channels.map((c) => [c.id, c])),
    [channels]
  );
  const assignedChannelIds = useMemo(
    () => new Set(appliances.map((a) => a.channel)),
    [appliances]
  );
  const thresholdByApplianceId = useMemo(
    () => new Map(thresholds.map((t) => [t.appliance, t])),
    [thresholds]
  );

  // Only active, unassigned channels can be assigned a new appliance in UI.
  const availableChannels = useMemo(
    () =>
      channels.filter((ch) => ch.is_active && !assignedChannelIds.has(ch.id)),
    [channels, assignedChannelIds]
  );

  useEffect(() => {
    if (availableChannels.length === 0) {
      setSelectedChannelId('');
    } else if (
      !availableChannels.some((ch) => String(ch.id) === selectedChannelId)
    ) {
      setSelectedChannelId(String(availableChannels[0].id));
    }
  }, [availableChannels, selectedChannelId]);

  const handleAssignAppliance = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSubmitErrors([]);
    setSuccessMsg('');

    const nextFieldErrors: Record<string, string> = {};
    if (!selectedChannelId) {
      nextFieldErrors.channel =
        'Select an active, unassigned channel before assigning an appliance.';
    }
    if (!name.trim()) {
      nextFieldErrors.name = 'Appliance name is required.';
    }
    if (!applianceType.trim()) {
      nextFieldErrors.applianceType = 'Appliance type is required.';
    }
    if (ratedPower.trim()) {
      const parsed = Number(ratedPower);
      if (!Number.isFinite(parsed) || parsed < 0) {
        nextFieldErrors.ratedPower = 'Rated power must be a valid number (0 or greater).';
      }
    }

    if (Object.keys(nextFieldErrors).length > 0) {
      setFormErrors(nextFieldErrors);
      return;
    }

    setIsSubmitting(true);
    try {
      const created = await createAppliance({
        channel: Number(selectedChannelId),
        name: name.trim(),
        appliance_type: applianceType.trim(),
        rated_power: parseOptionalNumber(ratedPower),
        is_controllable: isControllable,
      });

      setAppliances((prev) => [created, ...prev]);
      setName('');
      setApplianceType('');
      setRatedPower('');
      setIsControllable(true);
      setFormErrors({});
      setSuccessMsg(`Appliance "${created.name}" assigned successfully.`);
    } catch (error) {
      setSubmitErrors(extractApiErrors(error));
    } finally {
      setIsSubmitting(false);
    }
  };

  const openThresholdModal = (appliance: Appliance) => {
    const existing = thresholdByApplianceId.get(appliance.id);
    setThresholdTarget(appliance);
    setThresholdErrors([]);
    setThresholdForm({
      minVoltage:
        existing?.min_voltage !== null && existing?.min_voltage !== undefined
          ? String(existing.min_voltage)
          : '',
      maxVoltage:
        existing?.max_voltage !== null && existing?.max_voltage !== undefined
          ? String(existing.max_voltage)
          : '',
      maxCurrent:
        existing?.max_current !== null && existing?.max_current !== undefined
          ? String(existing.max_current)
          : '',
      maxPower:
        existing?.max_power !== null && existing?.max_power !== undefined
          ? String(existing.max_power)
          : '',
      maxTemperature:
        existing?.max_temperature !== null && existing?.max_temperature !== undefined
          ? String(existing.max_temperature)
          : '',
      emergencyMultiplier:
        existing?.emergency_multiplier !== undefined
          ? String(existing.emergency_multiplier)
          : '2.0',
    });
  };

  const handleSaveThreshold = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!thresholdTarget) return;
    setThresholdErrors([]);

    const multiplier = Number(thresholdForm.emergencyMultiplier || '2.0');
    if (!Number.isFinite(multiplier) || multiplier <= 0) {
      setThresholdErrors(['Emergency multiplier must be greater than 0.']);
      return;
    }

    const payload = {
      appliance: thresholdTarget.id,
      min_voltage: parseOptionalNumber(thresholdForm.minVoltage),
      max_voltage: parseOptionalNumber(thresholdForm.maxVoltage),
      max_current: parseOptionalNumber(thresholdForm.maxCurrent),
      max_power: parseOptionalNumber(thresholdForm.maxPower),
      max_temperature: parseOptionalNumber(thresholdForm.maxTemperature),
      emergency_multiplier: multiplier,
    };

    setIsSavingThreshold(true);
    try {
      const existing = thresholdByApplianceId.get(thresholdTarget.id);
      const saved = existing
        ? await updateThreshold(existing.id, payload)
        : await createThreshold(payload);

      setThresholds((prev) =>
        existing
          ? prev.map((t) => (t.id === saved.id ? saved : t))
          : [...prev, saved]
      );
      setThresholdTarget(null);
    } catch (error) {
      setThresholdErrors(extractApiErrors(error));
    } finally {
      setIsSavingThreshold(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setIsDeleting(true);
    try {
      await deleteAppliance(deleteTarget.id);
      setAppliances((prev) => prev.filter((a) => a.id !== deleteTarget.id));
      setDeleteTarget(null);
    } catch (error) {
      setErrors(extractApiErrors(error));
      setDeleteTarget(null);
    } finally {
      setIsDeleting(false);
    }
  };

  if (isLoading) {
    return <LoadingState message="Loading appliances..." />;
  }

  return (
    <div className="page-stack">
      <div className="page-actions-bar">
        <p className="page-lead">
          Assign electrical appliances to active ESP32 channels and configure
          safety thresholds.
        </p>
        <Link to="/customer/channels" className="btn btn-secondary">
          Manage Channels
        </Link>
      </div>

      <ErrorBanner errors={errors} />

      <div className="two-col-layout">
        {/* Assign Appliance Form */}
        <section className="panel-card" aria-label="Assign appliance to channel">
          <div className="panel-card-header">
            <div>
              <h2 className="panel-card-title">Assign Appliance</h2>
              <p className="panel-card-subtitle">
                Each active channel supports one assigned appliance.
              </p>
            </div>
          </div>

          {availableChannels.length === 0 ? (
            <div className="empty-state compact">
              <p>
                No active, unassigned channels are available. Create or activate
                a channel first.
              </p>
              <Link to="/customer/channels" className="btn btn-primary btn-sm">
                Go to Channels
              </Link>
            </div>
          ) : (
            <form className="auth-form" onSubmit={handleAssignAppliance} noValidate>
              <ErrorBanner errors={submitErrors} />
              {successMsg && (
                <div className="alert alert-success" role="status">
                  {successMsg}
                </div>
              )}

              <div className="form-field">
                <label htmlFor="appliance-channel" className="form-label">
                  Available Channel
                  <span className="required-mark" aria-hidden="true">
                    *
                  </span>
                </label>
                <select
                  id="appliance-channel"
                  className={`form-input ${formErrors.channel ? 'has-error' : ''}`}
                  value={selectedChannelId}
                  onChange={(e) => {
                    setSelectedChannelId(e.target.value);
                    setFormErrors((prev) => ({ ...prev, channel: '' }));
                  }}
                  disabled={isSubmitting}
                >
                  {availableChannels.map((ch) => {
                    const dev = deviceById.get(ch.device);
                    return (
                      <option key={ch.id} value={String(ch.id)}>
                        {ch.name} ({ch.channel_id}) —{' '}
                        {dev ? dev.name : `Device #${ch.device}`}
                      </option>
                    );
                  })}
                </select>
                {formErrors.channel && (
                  <span className="field-error" role="alert">
                    {formErrors.channel}
                  </span>
                )}
              </div>

              <FormInput
                id="appliance-name"
                name="name"
                label="Appliance Name"
                value={name}
                onChange={(e) => {
                  setName(e.target.value);
                  setFormErrors((prev) => ({ ...prev, name: '' }));
                }}
                placeholder="Water Pump Motor"
                required
                maxLength={100}
                disabled={isSubmitting}
                error={formErrors.name}
              />

              <div className="form-field">
                <label htmlFor="appliance-type" className="form-label">
                  Appliance Type
                  <span className="required-mark" aria-hidden="true">
                    *
                  </span>
                </label>
                <input
                  id="appliance-type"
                  list="appliance-type-options"
                  className={`form-input ${
                    formErrors.applianceType ? 'has-error' : ''
                  }`}
                  value={applianceType}
                  onChange={(e) => {
                    setApplianceType(e.target.value);
                    setFormErrors((prev) => ({ ...prev, applianceType: '' }));
                  }}
                  placeholder="DC Motor, Light, Cooling Fan..."
                  maxLength={100}
                  disabled={isSubmitting}
                />
                <datalist id="appliance-type-options">
                  <option value="Light" />
                  <option value="DC Motor" />
                  <option value="Cooling Fan" />
                  <option value="Air Conditioner" />
                  <option value="Water Pump" />
                  <option value="Other Appliance" />
                </datalist>
                {formErrors.applianceType && (
                  <span className="field-error" role="alert">
                    {formErrors.applianceType}
                  </span>
                )}
              </div>

              <FormInput
                id="appliance-rated-power"
                name="ratedPower"
                label="Rated Power (Watts)"
                type="number"
                value={ratedPower}
                onChange={(e) => {
                  setRatedPower(e.target.value);
                  setFormErrors((prev) => ({ ...prev, ratedPower: '' }));
                }}
                placeholder="750"
                min={0}
                step={0.1}
                disabled={isSubmitting}
                error={formErrors.ratedPower}
              />

              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={isControllable}
                  onChange={(e) => setIsControllable(e.target.checked)}
                  disabled={isSubmitting}
                />
                <span>Controllable (allow remote ON/OFF commands)</span>
              </label>

              <button
                type="submit"
                className="btn btn-primary btn-full"
                disabled={isSubmitting}
              >
                {isSubmitting ? 'Assigning Appliance...' : 'Assign Appliance'}
              </button>
            </form>
          )}
        </section>

        {/* Appliances Table */}
        <section className="panel-card" aria-label="Registered appliances">
          <div className="panel-card-header">
            <div>
              <h2 className="panel-card-title">
                Registered Appliances ({appliances.length})
              </h2>
              <p className="panel-card-subtitle">
                Manage connected loads and safety thresholds.
              </p>
            </div>
          </div>

          {appliances.length === 0 ? (
            <div className="empty-state compact">
              No appliances assigned yet.
            </div>
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Appliance</th>
                    <th>Channel / Device</th>
                    <th>Rated Power</th>
                    <th>Status</th>
                    <th>Thresholds</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {appliances.map((item) => {
                    const ch = channelById.get(item.channel);
                    const dev = ch ? deviceById.get(ch.device) : undefined;
                    const thresh = thresholdByApplianceId.get(item.id);

                    return (
                      <tr key={item.id}>
                        <td>
                          <div className="cell-primary">{item.name}</div>
                          <div className="cell-secondary">
                            {item.appliance_type} ·{' '}
                            {item.is_controllable ? 'Controllable' : 'Monitor Only'}
                          </div>
                        </td>
                        <td>
                          <div className="cell-primary">
                            {ch?.name || `Channel #${item.channel}`}
                          </div>
                          <div className="cell-mono">
                            {dev?.device_id || '—'} / {ch?.channel_id || '—'}
                          </div>
                        </td>
                        <td>{formatMetric(item.rated_power, 'W', 0)}</td>
                        <td>
                          <StatusBadge
                            label={item.power_status.toUpperCase()}
                            tone={powerStatusTone(item.power_status)}
                          />
                        </td>
                        <td>
                          {thresh ? (
                            <span className="badge badge-info">Configured</span>
                          ) : (
                            <span className="cell-secondary">Not set</span>
                          )}
                        </td>
                        <td>
                          <div className="btn-row">
                            <button
                              type="button"
                              className="btn btn-secondary btn-xs"
                              onClick={() => openThresholdModal(item)}
                            >
                              Thresholds
                            </button>
                            <button
                              type="button"
                              className="btn btn-danger-outline btn-xs"
                              onClick={() => setDeleteTarget(item)}
                            >
                              Delete
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      {/* Threshold Modal */}
      {thresholdTarget && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="threshold-modal-title"
        >
          <div className="modal-card modal-card-wide">
            <div className="modal-header">
              <h2 id="threshold-modal-title" className="modal-title">
                Safety Thresholds — {thresholdTarget.name}
              </h2>
            </div>

            <form className="auth-form" onSubmit={handleSaveThreshold}>
              <ErrorBanner errors={thresholdErrors} />

              <div className="form-grid-2">
                <FormInput
                  id="thresh-min-v"
                  name="minVoltage"
                  label="Min Voltage (V)"
                  type="number"
                  step={0.1}
                  value={thresholdForm.minVoltage}
                  onChange={(e) =>
                    setThresholdForm((p) => ({ ...p, minVoltage: e.target.value }))
                  }
                  placeholder="190"
                  disabled={isSavingThreshold}
                />
                <FormInput
                  id="thresh-max-v"
                  name="maxVoltage"
                  label="Max Voltage (V)"
                  type="number"
                  step={0.1}
                  value={thresholdForm.maxVoltage}
                  onChange={(e) =>
                    setThresholdForm((p) => ({ ...p, maxVoltage: e.target.value }))
                  }
                  placeholder="250"
                  disabled={isSavingThreshold}
                />
                <FormInput
                  id="thresh-max-i"
                  name="maxCurrent"
                  label="Max Current (A)"
                  type="number"
                  step={0.1}
                  value={thresholdForm.maxCurrent}
                  onChange={(e) =>
                    setThresholdForm((p) => ({ ...p, maxCurrent: e.target.value }))
                  }
                  placeholder="16"
                  disabled={isSavingThreshold}
                />
                <FormInput
                  id="thresh-max-p"
                  name="maxPower"
                  label="Max Power (W)"
                  type="number"
                  step={1}
                  value={thresholdForm.maxPower}
                  onChange={(e) =>
                    setThresholdForm((p) => ({ ...p, maxPower: e.target.value }))
                  }
                  placeholder="2000"
                  disabled={isSavingThreshold}
                />
                <FormInput
                  id="thresh-max-t"
                  name="maxTemperature"
                  label="Max Temperature (°C)"
                  type="number"
                  step={0.5}
                  value={thresholdForm.maxTemperature}
                  onChange={(e) =>
                    setThresholdForm((p) => ({
                      ...p,
                      maxTemperature: e.target.value,
                    }))
                  }
                  placeholder="75"
                  disabled={isSavingThreshold}
                />
                <FormInput
                  id="thresh-em-mult"
                  name="emergencyMultiplier"
                  label="Emergency Multiplier"
                  type="number"
                  step={0.1}
                  min={0.1}
                  required
                  value={thresholdForm.emergencyMultiplier}
                  onChange={(e) =>
                    setThresholdForm((p) => ({
                      ...p,
                      emergencyMultiplier: e.target.value,
                    }))
                  }
                  disabled={isSavingThreshold}
                />
              </div>

              <div className="modal-actions">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setThresholdTarget(null)}
                  disabled={isSavingThreshold}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={isSavingThreshold}
                >
                  {isSavingThreshold ? 'Saving...' : 'Save Thresholds'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Appliance"
        message={
          deleteTarget
            ? `Remove appliance "${deleteTarget.name}" from its channel? The channel itself will remain available for reassignment.`
            : ''
        }
        confirmLabel="Delete Appliance"
        variant="danger"
        isConfirming={isDeleting}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
