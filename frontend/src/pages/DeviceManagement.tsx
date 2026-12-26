import { useCallback, useEffect, useMemo, useState } from 'react';
import type { FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { FormInput } from '../components/FormInput';
import { ErrorBanner, LoadingState } from '../components/PageStateBanner';
import {
  StatusBadge,
  approvalStatusTone,
  deviceStatusTone,
  supplyStatusTone,
} from '../components/StatusBadge';
import { extractApiErrors } from '../services/api';
import {
  createDevice,
  deleteDevice,
  fetchChannels,
  fetchDevices,
} from '../services/consumerService';
import type { Device, DeviceChannel } from '../types/consumer';
import { formatDateTime } from '../utils/formatters';

interface OneTimeApiKeyNotice {
  deviceId: string;
  deviceName: string;
  apiKey: string;
}

export function DeviceManagement() {
  const [devices, setDevices] = useState<Device[]>([]);
  const [channels, setChannels] = useState<DeviceChannel[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [errors, setErrors] = useState<string[]>([]);

  const [deviceId, setDeviceId] = useState('');
  const [deviceName, setDeviceName] = useState('');
  const [industryId, setIndustryId] = useState('');
  const [formErrors, setFormErrors] = useState<{
    deviceId?: string;
    deviceName?: string;
  }>({});
  const [submitErrors, setSubmitErrors] = useState<string[]>([]);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Ephemeral in-memory only; never persisted to storage.
  const [issuedApiKey, setIssuedApiKey] = useState<OneTimeApiKeyNotice | null>(
    null
  );
  const [copiedKey, setCopiedKey] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState<Device | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    const results = await Promise.allSettled([fetchDevices(), fetchChannels()]);
    const nextErrors: string[] = [];

    if (results[0].status === 'fulfilled') {
      setDevices(results[0].value);
    } else {
      nextErrors.push(`Devices: ${extractApiErrors(results[0].reason)[0]}`);
    }

    if (results[1].status === 'fulfilled') {
      setChannels(results[1].value);
    } else {
      nextErrors.push(`Channels: ${extractApiErrors(results[1].reason)[0]}`);
    }

    setErrors(nextErrors);
    setIsLoading(false);
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const channelCountByDevice = useMemo(() => {
    const counts = new Map<number, number>();
    channels.forEach((ch) => {
      counts.set(ch.device, (counts.get(ch.device) || 0) + 1);
    });
    return counts;
  }, [channels]);

  const handleRegister = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSubmitErrors([]);

    const trimmedId = deviceId.trim();
    const trimmedName = deviceName.trim();
    const nextFieldErrors: { deviceId?: string; deviceName?: string } = {};

    if (!trimmedId) {
      nextFieldErrors.deviceId = 'Device ID is required.';
    }
    if (!trimmedName) {
      nextFieldErrors.deviceName = 'Device name is required.';
    }

    if (Object.keys(nextFieldErrors).length > 0) {
      setFormErrors(nextFieldErrors);
      return;
    }

    setIsSubmitting(true);
    try {
      const created = await createDevice({
        device_id: trimmedId,
        name: trimmedName,
        ...(industryId.trim() ? { industry_id: industryId.trim() } : {}),
      });

      setDevices((prev) => [created, ...prev]);
      setDeviceId('');
      setDeviceName('');
      setIndustryId('');
      setFormErrors({});
      setCopiedKey(false);

      if (created.api_key) {
        setIssuedApiKey({
          deviceId: created.device_id,
          deviceName: created.name,
          apiKey: created.api_key,
        });
      }
    } catch (error) {
      setSubmitErrors(extractApiErrors(error));
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleCopyKey = async () => {
    if (!issuedApiKey) return;
    try {
      await navigator.clipboard.writeText(issuedApiKey.apiKey);
      setCopiedKey(true);
    } catch {
      setCopiedKey(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setIsDeleting(true);
    try {
      await deleteDevice(deleteTarget.id);
      setDevices((prev) => prev.filter((d) => d.id !== deleteTarget.id));
      setChannels((prev) => prev.filter((c) => c.device !== deleteTarget.id));
      setDeleteTarget(null);
    } catch (error) {
      setErrors(extractApiErrors(error));
      setDeleteTarget(null);
    } finally {
      setIsDeleting(false);
    }
  };

  if (isLoading) {
    return <LoadingState message="Loading ESP32 devices..." />;
  }

  return (
    <div className="page-stack">
      <div className="page-actions-bar">
        <p className="page-lead">
          Register ESP32 hardware controllers, inspect connection status, and
          manage device channels.
        </p>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => void loadData()}
        >
          Refresh Devices
        </button>
      </div>

      <ErrorBanner errors={errors} />

      {/* One-time API key display */}
      {issuedApiKey && (
        <section className="api-key-banner" role="alert" aria-live="polite">
          <div className="api-key-header">
            <div>
              <span className="badge badge-warning">One-Time Device API Key</span>
              <h2 className="api-key-title">
                Device &ldquo;{issuedApiKey.deviceName}&rdquo; (
                {issuedApiKey.deviceId}) Registered
              </h2>
            </div>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setIssuedApiKey(null)}
            >
              I Have Saved This Key
            </button>
          </div>

          <p className="api-key-warning">
            Copy and store this API key securely in your ESP32 firmware now (sent
            via the <code>X-Device-Key</code> header). For security, it is hashed
            on the server and <strong>cannot be retrieved again</strong> after you
            dismiss this notice.
          </p>

          <div className="api-key-box">
            <code className="api-key-value">{issuedApiKey.apiKey}</code>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => void handleCopyKey()}
            >
              {copiedKey ? 'Copied!' : 'Copy Key'}
            </button>
          </div>
        </section>
      )}

      <div className="two-col-layout">
        {/* Register Device Form */}
        <section className="panel-card" aria-label="Register ESP32 device">
          <div className="panel-card-header">
            <div>
              <h2 className="panel-card-title">Register ESP32 Device</h2>
              <p className="panel-card-subtitle">
                Creates a new hardware controller and generates a one-time key.
              </p>
            </div>
          </div>

          <form className="auth-form" onSubmit={handleRegister} noValidate>
            <ErrorBanner errors={submitErrors} />

            <FormInput
              id="device-id"
              name="deviceId"
              label="Device ID"
              value={deviceId}
              onChange={(e) => {
                setDeviceId(e.target.value);
                setFormErrors((prev) => ({ ...prev, deviceId: undefined }));
              }}
              placeholder="ESP32_HOME_01"
              required
              maxLength={100}
              disabled={isSubmitting}
              error={formErrors.deviceId}
              hint="Unique hardware identifier flashed to your ESP32."
            />

            <FormInput
              id="device-name"
              name="deviceName"
              label="Device Name"
              value={deviceName}
              onChange={(e) => {
                setDeviceName(e.target.value);
                setFormErrors((prev) => ({ ...prev, deviceName: undefined }));
              }}
              placeholder="Main Distribution Board"
              required
              maxLength={100}
              disabled={isSubmitting}
              error={formErrors.deviceName}
            />

            <FormInput
              id="device-industry-id"
              name="industryId"
              label="Industry ID (Optional — Auto-Linked)"
              value={industryId}
              onChange={(e) => setIndustryId(e.target.value)}
              placeholder="Auto-linked to central IEMS Industry"
              maxLength={150}
              disabled={isSubmitting}
              hint="Devices automatically link to the central Industry and require Industry approval before operating."
            />

            <button
              type="submit"
              className="btn btn-primary btn-full"
              disabled={isSubmitting}
            >
              {isSubmitting ? 'Registering Device...' : 'Register Device'}
            </button>
          </form>
        </section>

        {/* Registered Devices List */}
        <section className="panel-card" aria-label="Registered devices">
          <div className="panel-card-header">
            <div>
              <h2 className="panel-card-title">
                Registered Devices ({devices.length})
              </h2>
              <p className="panel-card-subtitle">
                Devices linked to your customer account.
              </p>
            </div>
          </div>

          {devices.length === 0 ? (
            <div className="empty-state compact">
              No ESP32 devices registered yet. Register your first device using
              the form.
            </div>
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Device</th>
                    <th>Connection</th>
                    <th>Approval &amp; Supply</th>
                    <th>Channels</th>
                    <th>Last Seen</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {devices.map((device) => (
                    <tr key={device.id}>
                      <td>
                        <div className="cell-primary">{device.name}</div>
                        <div className="cell-mono">{device.device_id}</div>
                      </td>
                      <td>
                        <StatusBadge
                          label={device.status.toUpperCase()}
                          tone={deviceStatusTone(device.status)}
                        />
                      </td>
                      <td>
                        <div className="stack-xs">
                          <StatusBadge
                            label={(device.approval_status || 'pending').toUpperCase()}
                            tone={approvalStatusTone(device.approval_status || 'pending')}
                          />
                          <StatusBadge
                            label={
                              device.supply_enabled === false
                                ? 'SUPPLY DISABLED'
                                : 'SUPPLY ENABLED'
                            }
                            tone={supplyStatusTone(device.supply_enabled !== false)}
                          />
                        </div>
                      </td>
                      <td>{channelCountByDevice.get(device.id) || 0}</td>
                      <td>{formatDateTime(device.last_seen_at)}</td>
                      <td>
                        <div className="btn-row">
                          <Link
                            to={`/customer/channels?device=${device.id}`}
                            className="btn btn-secondary btn-xs"
                          >
                            Channels
                          </Link>
                          <button
                            type="button"
                            className="btn btn-danger-outline btn-xs"
                            onClick={() => setDeleteTarget(device)}
                          >
                            Delete
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete ESP32 Device"
        message={
          deleteTarget
            ? `Delete "${deleteTarget.name}" (${deleteTarget.device_id})? This will also remove all channels and appliances attached to this device.`
            : ''
        }
        confirmLabel="Delete Device"
        variant="danger"
        isConfirming={isDeleting}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
