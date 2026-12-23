import { useCallback, useEffect, useMemo, useState } from 'react';
import type { FormEvent } from 'react';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { FormInput } from '../components/FormInput';
import { ErrorBanner, LoadingState } from '../components/PageStateBanner';
import {
  StatusBadge,
  commandStatusTone,
  deviceStatusTone,
  powerStatusTone,
} from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { extractApiErrors, isNotFoundOrUnwiredError } from '../services/api';
import {
  createProducer,
  fetchBatteries,
  fetchIndustryDevices,
  fetchProducers,
  sendDevicePowerCommand,
} from '../services/industryService';
import type { CommandAction } from '../types/consumer';
import type { Battery, IndustryDevice, ProducerProfile } from '../types/industry';
import { formatDateTime, formatMetric } from '../utils/formatters';

interface PendingDeviceToggle {
  device: IndustryDevice;
  action: CommandAction;
}

function batteryStatusTone(
  status: string
): 'success' | 'warning' | 'neutral' {
  if (status === 'charging') return 'success';
  if (status === 'discharging') return 'warning';
  return 'neutral';
}

export function IndustryDashboard() {
  const { user } = useAuth();

  const [producers, setProducers] = useState<ProducerProfile[]>([]);
  const [batteries, setBatteries] = useState<Battery[]>([]);
  const [devices, setDevices] = useState<IndustryDevice[]>([]);
  const [producerMissing, setProducerMissing] = useState(false);

  const [producerNameInput, setProducerNameInput] = useState('');
  const [isCreatingProducer, setIsCreatingProducer] = useState(false);
  const [producerCreateError, setProducerCreateError] = useState<string[]>([]);

  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);

  const [commandBanner, setCommandBanner] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);
  const [confirmTarget, setConfirmTarget] = useState<PendingDeviceToggle | null>(
    null
  );
  const [isSendingCommand, setIsSendingCommand] = useState(false);

  const loadDashboard = useCallback(async (silent = false) => {
    if (silent) {
      setIsRefreshing(true);
    } else {
      setIsLoading(true);
    }

    const results = await Promise.allSettled([
      fetchProducers(),
      fetchBatteries(),
      fetchIndustryDevices(),
    ]);

    const nextErrors: string[] = [];
    const [producersRes, batteriesRes, devicesRes] = results;

    if (producersRes.status === 'fulfilled') {
      setProducers(producersRes.value);
      setProducerMissing(producersRes.value.length === 0);
    } else {
      nextErrors.push(
        `Producer Profile: ${extractApiErrors(producersRes.reason)[0]}`
      );
    }

    if (batteriesRes.status === 'fulfilled') {
      setBatteries(batteriesRes.value);
      setProducerMissing(false);
    } else if (isNotFoundOrUnwiredError(batteriesRes.reason)) {
      setBatteries([]);
      setProducerMissing(true);
    } else {
      nextErrors.push(`Batteries: ${extractApiErrors(batteriesRes.reason)[0]}`);
    }

    if (devicesRes.status === 'fulfilled') {
      setDevices(devicesRes.value);
    } else {
      nextErrors.push(
        `Registered Devices: ${extractApiErrors(devicesRes.reason)[0]}`
      );
    }

    setErrors(nextErrors);
    setIsLoading(false);
    setIsRefreshing(false);
  }, []);

  useEffect(() => {
    void loadDashboard(false);
  }, [loadDashboard]);

  const hasPendingCommands = useMemo(
    () => devices.some((dev) => dev.latest_command?.status === 'pending'),
    [devices]
  );

  useEffect(() => {
    if (!hasPendingCommands) {
      return;
    }
    const timer = window.setInterval(() => {
      void loadDashboard(true);
    }, 3000);
    return () => window.clearInterval(timer);
  }, [hasPendingCommands, loadDashboard]);

  const handleCreateProducer = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setProducerCreateError([]);

    const trimmed = producerNameInput.trim();
    if (!trimmed) {
      setProducerCreateError(['Producer name is required.']);
      return;
    }

    setIsCreatingProducer(true);
    try {
      const created = await createProducer(trimmed);
      setProducers([created]);
      setProducerMissing(false);
      setProducerNameInput('');
      await loadDashboard(true);
    } catch (error) {
      setProducerCreateError(extractApiErrors(error));
    } finally {
      setIsCreatingProducer(false);
    }
  };

  const handleConfirmPowerCommand = async () => {
    if (!confirmTarget) return;
    setIsSendingCommand(true);
    setCommandBanner(null);

    try {
      const created = await sendDevicePowerCommand(
        confirmTarget.device.id,
        confirmTarget.action
      );
      setDevices((prev) =>
        prev.map((dev) =>
          dev.id === confirmTarget.device.id
            ? { ...dev, latest_command: created }
            : dev
        )
      );
      setCommandBanner({
        type: 'success',
        text: `Command ${created.command.toUpperCase()} queued for "${confirmTarget.device.name}" (${confirmTarget.device.device_id}). Status remains ${confirmTarget.device.power_status.toUpperCase()} until ESP32 acknowledgement.`,
      });
      setConfirmTarget(null);
    } catch (error) {
      setCommandBanner({
        type: 'error',
        text: extractApiErrors(error).join(' '),
      });
      setConfirmTarget(null);
    } finally {
      setIsSendingCommand(false);
    }
  };

  if (isLoading) {
    return (
      <section className="dashboard-page">
        <div className="container">
          <LoadingState message="Loading Industry Panel..." />
        </div>
      </section>
    );
  }

  return (
    <section className="dashboard-page">
      <div className="container page-stack">
        <div className="panel-card">
          <div className="page-actions-bar">
            <div>
              <span className="account-badge">Account Type: Industry</span>
              <h1 className="dashboard-title">
                {producers[0]?.name || user?.name || 'Industry Operator'}
              </h1>
              <p className="dashboard-subtitle">
                Live battery storage monitoring and registered consumer device
                power control ({user?.email || '—'}).
              </p>
            </div>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => void loadDashboard(true)}
              disabled={isRefreshing}
            >
              {isRefreshing ? 'Refreshing...' : 'Refresh Status'}
            </button>
          </div>
        </div>

        <ErrorBanner
          errors={errors}
          title="Some Industry Panel requests returned errors"
        />

        {commandBanner && (
          <div
            className={`alert ${
              commandBanner.type === 'success' ? 'alert-success' : 'alert-error'
            }`}
            role="status"
          >
            {commandBanner.text}
          </div>
        )}

        {/* Section A: Battery Storage */}
        <section className="panel-card" aria-label="Battery Storage">
          <div className="panel-card-header">
            <div>
              <h2 className="panel-card-title">Battery Storage</h2>
              <p className="panel-card-subtitle">
                Live battery state of charge, stored energy, and latest reading
                timestamp.
              </p>
            </div>
          </div>

          {producerMissing ? (
            <div className="empty-state">
              <p>
                No producer profile is initialized for this industry yet. Create
                one to register and monitor batteries.
              </p>
              <form
                className="inline-form"
                onSubmit={handleCreateProducer}
                noValidate
              >
                <ErrorBanner errors={producerCreateError} />
                <div className="inline-form-row">
                  <FormInput
                    id="producer-name"
                    name="producerName"
                    label="Producer / Plant Name"
                    value={producerNameInput}
                    onChange={(e) => setProducerNameInput(e.target.value)}
                    placeholder="Main Industrial Storage Plant"
                    required
                    disabled={isCreatingProducer}
                  />
                  <button
                    type="submit"
                    className="btn btn-primary"
                    disabled={isCreatingProducer}
                  >
                    {isCreatingProducer ? 'Creating...' : 'Create Producer'}
                  </button>
                </div>
              </form>
            </div>
          ) : batteries.length === 0 ? (
            <div className="empty-state compact">
              No batteries registered under this industry yet.
            </div>
          ) : (
            <div className="live-cards-grid">
              {batteries.map((battery) => {
                const reading = battery.latest_reading;
                const soc = reading ? Math.min(100, Math.max(0, reading.battery_percentage)) : 0;

                return (
                  <article key={battery.id} className="battery-card">
                    <div className="panel-card-header">
                      <div>
                        <h3 className="panel-card-title">{battery.name}</h3>
                        <p className="cell-mono">Battery ID #{battery.id}</p>
                      </div>
                      <div className="btn-row">
                        <StatusBadge
                          label={battery.is_active ? 'ONLINE' : 'OFFLINE'}
                          tone={battery.is_active ? 'success' : 'neutral'}
                        />
                        {reading && (
                          <StatusBadge
                            label={reading.status.toUpperCase()}
                            tone={batteryStatusTone(reading.status)}
                          />
                        )}
                      </div>
                    </div>

                    {!reading ? (
                      <div className="empty-state compact">
                        No battery readings received yet. Capacity:{' '}
                        <strong>{formatMetric(battery.capacity, 'kWh')}</strong>
                      </div>
                    ) : (
                      <>
                        <div className="soc-row">
                          <div className="soc-header">
                            <span>State of Charge (SOC)</span>
                            <strong>{soc.toFixed(1)}%</strong>
                          </div>
                          <div className="soc-track" aria-hidden="true">
                            <div
                              className="soc-fill"
                              style={{ width: `${soc}%` }}
                            />
                          </div>
                        </div>

                        <div className="telemetry-grid compact">
                          <div className="telemetry-tile">
                            <span className="telemetry-label">Stored Energy</span>
                            <strong className="telemetry-value">
                              {formatMetric(reading.stored_energy, 'kWh')}
                            </strong>
                          </div>
                          <div className="telemetry-tile">
                            <span className="telemetry-label">Capacity</span>
                            <strong className="telemetry-value">
                              {formatMetric(battery.capacity, 'kWh')}
                            </strong>
                          </div>
                          <div className="telemetry-tile">
                            <span className="telemetry-label">Voltage</span>
                            <strong className="telemetry-value">
                              {formatMetric(reading.voltage, 'V')}
                            </strong>
                          </div>
                          <div className="telemetry-tile">
                            <span className="telemetry-label">Power</span>
                            <strong className="telemetry-value">
                              {formatMetric(reading.power, 'kW')}
                            </strong>
                          </div>
                        </div>

                        <div className="card-footer-meta">
                          <span>Current: {formatMetric(reading.current, 'A')}</span>
                          <span>
                            Latest Reading: {formatDateTime(reading.created_at)}
                          </span>
                        </div>
                      </>
                    )}
                  </article>
                );
              })}
            </div>
          )}
        </section>

        {/* Section B: Registered Consumer Devices */}
        <section className="panel-card" aria-label="Registered Consumer Devices">
          <div className="panel-card-header">
            <div>
              <h2 className="panel-card-title">
                Registered Consumer Devices ({devices.length})
              </h2>
              <p className="panel-card-subtitle">
                Monitor registered consumer ESP32 devices and control device
                power supply via ESP32 command acknowledgement.
              </p>
            </div>
          </div>

          {devices.length === 0 ? (
            <div className="empty-state compact">
              No consumer devices are registered under your industry yet.
            </div>
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Device</th>
                    <th>Customer</th>
                    <th>Connection</th>
                    <th>Power Supply</th>
                    <th>Command Status</th>
                    <th>Latest Reading / Last Seen</th>
                    <th>Control</th>
                  </tr>
                </thead>
                <tbody>
                  {devices.map((device) => {
                    const cmd = device.latest_command;
                    const isPending = cmd?.status === 'pending';
                    const isRevoked = device.status === 'revoked';

                    return (
                      <tr key={device.id}>
                        <td>
                          <div className="cell-primary">{device.name}</div>
                          <div className="cell-mono">{device.device_id}</div>
                        </td>
                        <td>
                          <div className="cell-primary">
                            {device.customer_name || 'Customer'}
                          </div>
                          <div className="cell-secondary">
                            {device.customer_email || '—'}
                          </div>
                        </td>
                        <td>
                          <StatusBadge
                            label={device.status.toUpperCase()}
                            tone={deviceStatusTone(device.status)}
                          />
                        </td>
                        <td>
                          <StatusBadge
                            label={device.power_status.toUpperCase()}
                            tone={powerStatusTone(device.power_status)}
                          />
                        </td>
                        <td>
                          {cmd ? (
                            <div className="stack-xs">
                              <span className="cell-secondary">
                                Requested: <strong>{cmd.command.toUpperCase()}</strong>
                              </span>
                              <StatusBadge
                                label={cmd.status.toUpperCase()}
                                tone={commandStatusTone(cmd.status)}
                              />
                              {cmd.response_message && (
                                <span className="cell-secondary">
                                  {cmd.response_message}
                                </span>
                              )}
                            </div>
                          ) : (
                            <span className="cell-secondary">No commands sent</span>
                          )}
                        </td>
                        <td>
                          {device.latest_reading ? (
                            <div className="cell-secondary">
                              {formatMetric(device.latest_reading.power, 'W', 1)} ·{' '}
                              {formatMetric(device.latest_reading.voltage, 'V', 1)}
                              <br />
                              {formatDateTime(device.latest_reading.updated_at)}
                            </div>
                          ) : (
                            <div className="cell-secondary">
                              Last seen: {formatDateTime(device.last_seen_at)}
                            </div>
                          )}
                        </td>
                        <td>
                          <div className="btn-row">
                            <button
                              type="button"
                              className="btn btn-primary btn-xs"
                              disabled={isPending || isRevoked}
                              onClick={() =>
                                setConfirmTarget({ device, action: 'on' })
                              }
                            >
                              Turn ON
                            </button>
                            <button
                              type="button"
                              className="btn btn-danger-outline btn-xs"
                              disabled={isPending || isRevoked}
                              onClick={() =>
                                setConfirmTarget({ device, action: 'off' })
                              }
                            >
                              Turn OFF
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
        open={Boolean(confirmTarget)}
        title={`Confirm Device Power ${confirmTarget?.action.toUpperCase() || ''}`}
        message={
          confirmTarget
            ? `Send a ${confirmTarget.action.toUpperCase()} power-supply command to "${confirmTarget.device.name}" (${confirmTarget.device.device_id})? Confirmed power status updates only after the ESP32 acknowledges execution.`
            : ''
        }
        confirmLabel={`Send ${confirmTarget?.action.toUpperCase() || ''}`}
        variant={confirmTarget?.action === 'off' ? 'danger' : 'primary'}
        isConfirming={isSendingCommand}
        onConfirm={() => void handleConfirmPowerCommand()}
        onCancel={() => setConfirmTarget(null)}
      />
    </section>
  );
}
