import { useCallback, useEffect, useMemo, useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { FormInput } from '../components/FormInput';
import { ErrorBanner, LoadingState } from '../components/PageStateBanner';
import { StatusBadge } from '../components/StatusBadge';
import { extractApiErrors } from '../services/api';
import {
  createChannel,
  deleteChannel,
  fetchAppliances,
  fetchChannels,
  fetchDevices,
  updateChannel,
} from '../services/consumerService';
import type { Appliance, Device, DeviceChannel } from '../types/consumer';

type ChannelAction =
  | { type: 'toggle'; channel: DeviceChannel }
  | { type: 'delete'; channel: DeviceChannel };

export function ChannelManagement() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialDeviceParam = searchParams.get('device') || 'all';

  const [devices, setDevices] = useState<Device[]>([]);
  const [channels, setChannels] = useState<DeviceChannel[]>([]);
  const [appliances, setAppliances] = useState<Appliance[]>([]);
  const [deviceFilter, setDeviceFilter] = useState<string>(initialDeviceParam);

  const [selectedDeviceId, setSelectedDeviceId] = useState<string>('');
  const [channelId, setChannelId] = useState('');
  const [channelNumber, setChannelNumber] = useState('');
  const [channelName, setChannelName] = useState('');
  const [isActive, setIsActive] = useState(true);

  const [formErrors, setFormErrors] = useState<Record<string, string>>({});
  const [submitErrors, setSubmitErrors] = useState<string[]>([]);
  const [successMsg, setSuccessMsg] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const [isLoading, setIsLoading] = useState(true);
  const [errors, setErrors] = useState<string[]>([]);
  const [pendingAction, setPendingAction] = useState<ChannelAction | null>(null);
  const [isProcessingAction, setIsProcessingAction] = useState(false);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    const results = await Promise.allSettled([
      fetchDevices(),
      fetchChannels(),
      fetchAppliances(),
    ]);
    const nextErrors: string[] = [];

    if (results[0].status === 'fulfilled') {
      const loadedDevices = results[0].value;
      setDevices(loadedDevices);
      setSelectedDeviceId((prev) => {
        if (prev) return prev;
        if (
          initialDeviceParam !== 'all' &&
          loadedDevices.some((d) => String(d.id) === initialDeviceParam)
        ) {
          return initialDeviceParam;
        }
        return loadedDevices[0] ? String(loadedDevices[0].id) : '';
      });
    } else {
      nextErrors.push(`Devices: ${extractApiErrors(results[0].reason)[0]}`);
    }

    if (results[1].status === 'fulfilled') {
      setChannels(results[1].value);
    } else {
      nextErrors.push(`Channels: ${extractApiErrors(results[1].reason)[0]}`);
    }

    if (results[2].status === 'fulfilled') {
      setAppliances(results[2].value);
    } else {
      nextErrors.push(`Appliances: ${extractApiErrors(results[2].reason)[0]}`);
    }

    setErrors(nextErrors);
    setIsLoading(false);
  }, [initialDeviceParam]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const deviceById = useMemo(
    () => new Map(devices.map((d) => [d.id, d])),
    [devices]
  );
  const applianceByChannelId = useMemo(
    () => new Map(appliances.map((a) => [a.channel, a])),
    [appliances]
  );

  const filteredChannels = useMemo(() => {
    if (deviceFilter === 'all') return channels;
    return channels.filter((c) => String(c.device) === deviceFilter);
  }, [channels, deviceFilter]);

  const handleFilterChange = (value: string) => {
    setDeviceFilter(value);
    if (value === 'all') {
      searchParams.delete('device');
    } else {
      searchParams.set('device', value);
    }
    setSearchParams(searchParams, { replace: true });
  };

  const handleCreateChannel = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSubmitErrors([]);
    setSuccessMsg('');

    const nextFieldErrors: Record<string, string> = {};
    if (!selectedDeviceId) {
      nextFieldErrors.device = 'Please select an ESP32 device.';
    }
    if (!channelId.trim()) {
      nextFieldErrors.channelId = 'Channel ID is required.';
    }
    const parsedNum = Number(channelNumber);
    if (!channelNumber.trim() || !Number.isInteger(parsedNum) || parsedNum < 1) {
      nextFieldErrors.channelNumber =
        'Channel number must be a positive whole number (1 or greater).';
    }
    if (!channelName.trim()) {
      nextFieldErrors.channelName = 'Channel name is required.';
    }

    if (Object.keys(nextFieldErrors).length > 0) {
      setFormErrors(nextFieldErrors);
      return;
    }

    setIsSubmitting(true);
    try {
      const created = await createChannel({
        device: Number(selectedDeviceId),
        channel_id: channelId.trim(),
        channel_number: parsedNum,
        name: channelName.trim(),
        is_active: isActive,
      });

      setChannels((prev) => [...prev, created]);
      setChannelId('');
      setChannelNumber('');
      setChannelName('');
      setIsActive(true);
      setFormErrors({});
      setSuccessMsg(`Channel "${created.name}" (${created.channel_id}) added.`);
    } catch (error) {
      setSubmitErrors(extractApiErrors(error));
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleConfirmAction = async () => {
    if (!pendingAction) return;
    setIsProcessingAction(true);

    try {
      if (pendingAction.type === 'toggle') {
        const updated = await updateChannel(pendingAction.channel.id, {
          is_active: !pendingAction.channel.is_active,
        });
        setChannels((prev) =>
          prev.map((c) => (c.id === updated.id ? updated : c))
        );
      } else {
        await deleteChannel(pendingAction.channel.id);
        setChannels((prev) =>
          prev.filter((c) => c.id !== pendingAction.channel.id)
        );
        setAppliances((prev) =>
          prev.filter((a) => a.channel !== pendingAction.channel.id)
        );
      }
      setPendingAction(null);
    } catch (error) {
      setErrors(extractApiErrors(error));
      setPendingAction(null);
    } finally {
      setIsProcessingAction(false);
    }
  };

  if (isLoading) {
    return <LoadingState message="Loading device channels..." />;
  }

  return (
    <div className="page-stack">
      <div className="page-actions-bar">
        <p className="page-lead">
          Configure physical sensing/relay channels on each registered ESP32
          device.
        </p>
        <div className="btn-row">
          <select
            className="form-select"
            aria-label="Filter channels by device"
            value={deviceFilter}
            onChange={(e) => handleFilterChange(e.target.value)}
          >
            <option value="all">All Devices</option>
            {devices.map((device) => (
              <option key={device.id} value={String(device.id)}>
                {device.name} ({device.device_id})
              </option>
            ))}
          </select>
          <Link to="/customer/appliances" className="btn btn-primary">
            Assign Appliances
          </Link>
        </div>
      </div>

      <ErrorBanner errors={errors} />

      <div className="two-col-layout">
        {/* Create Channel Form */}
        <section className="panel-card" aria-label="Add channel">
          <div className="panel-card-header">
            <div>
              <h2 className="panel-card-title">Add Device Channel</h2>
              <p className="panel-card-subtitle">
                Each channel must have a unique ID and channel number per device.
              </p>
            </div>
          </div>

          {devices.length === 0 ? (
            <div className="empty-state compact">
              <p>Register an ESP32 device before creating channels.</p>
              <Link to="/customer/devices" className="btn btn-primary btn-sm">
                Register Device
              </Link>
            </div>
          ) : (
            <form className="auth-form" onSubmit={handleCreateChannel} noValidate>
              <ErrorBanner errors={submitErrors} />
              {successMsg && (
                <div className="alert alert-success" role="status">
                  {successMsg}
                </div>
              )}

              <div className="form-field">
                <label htmlFor="channel-device" className="form-label">
                  ESP32 Device
                  <span className="required-mark" aria-hidden="true">
                    *
                  </span>
                </label>
                <select
                  id="channel-device"
                  className={`form-input ${formErrors.device ? 'has-error' : ''}`}
                  value={selectedDeviceId}
                  onChange={(e) => {
                    setSelectedDeviceId(e.target.value);
                    setFormErrors((prev) => ({ ...prev, device: '' }));
                  }}
                  disabled={isSubmitting}
                >
                  {devices.map((device) => (
                    <option key={device.id} value={String(device.id)}>
                      {device.name} ({device.device_id})
                    </option>
                  ))}
                </select>
                {formErrors.device && (
                  <span className="field-error" role="alert">
                    {formErrors.device}
                  </span>
                )}
              </div>

              <FormInput
                id="channel-id"
                name="channelId"
                label="Channel ID"
                value={channelId}
                onChange={(e) => {
                  setChannelId(e.target.value);
                  setFormErrors((prev) => ({ ...prev, channelId: '' }));
                }}
                placeholder="CH_01"
                required
                maxLength={100}
                disabled={isSubmitting}
                error={formErrors.channelId}
              />

              <FormInput
                id="channel-number"
                name="channelNumber"
                label="Channel Number"
                type="number"
                value={channelNumber}
                onChange={(e) => {
                  setChannelNumber(e.target.value);
                  setFormErrors((prev) => ({ ...prev, channelNumber: '' }));
                }}
                placeholder="1"
                required
                min={1}
                step={1}
                disabled={isSubmitting}
                error={formErrors.channelNumber}
              />

              <FormInput
                id="channel-name"
                name="channelName"
                label="Channel Name"
                value={channelName}
                onChange={(e) => {
                  setChannelName(e.target.value);
                  setFormErrors((prev) => ({ ...prev, channelName: '' }));
                }}
                placeholder="Main Lighting Circuit"
                required
                maxLength={100}
                disabled={isSubmitting}
                error={formErrors.channelName}
              />

              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={isActive}
                  onChange={(e) => setIsActive(e.target.checked)}
                  disabled={isSubmitting}
                />
                <span>Channel is active (accept readings and commands)</span>
              </label>

              <button
                type="submit"
                className="btn btn-primary btn-full"
                disabled={isSubmitting}
              >
                {isSubmitting ? 'Adding Channel...' : 'Add Channel'}
              </button>
            </form>
          )}
        </section>

        {/* Channel Table */}
        <section className="panel-card" aria-label="Configured channels">
          <div className="panel-card-header">
            <div>
              <h2 className="panel-card-title">
                Device Channels ({filteredChannels.length})
              </h2>
              <p className="panel-card-subtitle">
                Activate, deactivate, or inspect assigned appliances.
              </p>
            </div>
          </div>

          {filteredChannels.length === 0 ? (
            <div className="empty-state compact">
              No channels found for the selected filter.
            </div>
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Channel</th>
                    <th>Device</th>
                    <th>#</th>
                    <th>Status</th>
                    <th>Appliance</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredChannels.map((ch) => {
                    const device = deviceById.get(ch.device);
                    const appliance = applianceByChannelId.get(ch.id);

                    return (
                      <tr key={ch.id}>
                        <td>
                          <div className="cell-primary">{ch.name}</div>
                          <div className="cell-mono">{ch.channel_id}</div>
                        </td>
                        <td>
                          <div className="cell-primary">
                            {device?.name || `Device #${ch.device}`}
                          </div>
                          <div className="cell-mono">{device?.device_id || '—'}</div>
                        </td>
                        <td>{ch.channel_number}</td>
                        <td>
                          <StatusBadge
                            label={ch.is_active ? 'ACTIVE' : 'INACTIVE'}
                            tone={ch.is_active ? 'success' : 'neutral'}
                          />
                        </td>
                        <td>
                          {appliance ? (
                            <span className="cell-primary">{appliance.name}</span>
                          ) : (
                            <span className="cell-secondary">Unassigned</span>
                          )}
                        </td>
                        <td>
                          <div className="btn-row">
                            <button
                              type="button"
                              className="btn btn-secondary btn-xs"
                              onClick={() =>
                                setPendingAction({ type: 'toggle', channel: ch })
                              }
                            >
                              {ch.is_active ? 'Deactivate' : 'Activate'}
                            </button>
                            <button
                              type="button"
                              className="btn btn-danger-outline btn-xs"
                              onClick={() =>
                                setPendingAction({ type: 'delete', channel: ch })
                              }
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

      <ConfirmDialog
        open={Boolean(pendingAction)}
        title={
          pendingAction?.type === 'delete'
            ? 'Delete Channel'
            : pendingAction?.channel.is_active
              ? 'Deactivate Channel'
              : 'Activate Channel'
        }
        message={
          pendingAction?.type === 'delete'
            ? `Delete channel "${pendingAction.channel.name}" (${pendingAction.channel.channel_id})? Any assigned appliance and reading history on this channel will also be removed.`
            : pendingAction?.channel.is_active
              ? `Deactivate channel "${pendingAction.channel.name}"? While inactive, the backend will reject new readings and commands for this channel.`
              : `Activate channel "${pendingAction?.channel.name}" so it can accept readings and commands?`
        }
        confirmLabel={
          pendingAction?.type === 'delete'
            ? 'Delete Channel'
            : pendingAction?.channel.is_active
              ? 'Deactivate'
              : 'Activate'
        }
        variant={pendingAction?.type === 'delete' ? 'danger' : 'primary'}
        isConfirming={isProcessingAction}
        onConfirm={() => void handleConfirmAction()}
        onCancel={() => setPendingAction(null)}
      />
    </div>
  );
}
