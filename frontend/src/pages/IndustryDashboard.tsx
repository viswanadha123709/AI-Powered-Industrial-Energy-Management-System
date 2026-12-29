import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { ErrorBanner, LoadingState } from '../components/PageStateBanner';
import {
  StatusBadge,
  approvalStatusTone,
  commandStatusTone,
  deviceStatusTone,
  powerStatusTone,
  supplyStatusTone,
} from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';
import { extractApiErrors } from '../services/api';
import {
  approveIndustryDevice,
  fetchBatteries,
  fetchIndustryConsumers,
  fetchIndustryDevices,
  fetchIndustryOverview,
  fetchProducers,
  rejectIndustryDevice,
  restoreIndustryDevice,
  stopIndustryDevice,
} from '../services/industryService';
import type {
  Battery,
  IndustryConsumerSummary,
  IndustryDevice,
  IndustrySystemOverview,
  ProducerProfile,
} from '../types/industry';
import { formatDateTime, formatMetric } from '../utils/formatters';

interface PendingDeviceAction {
  device: IndustryDevice;
  type: 'approve' | 'reject' | 'stop' | 'restore';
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

  const [overview, setOverview] = useState<IndustrySystemOverview | null>(null);
  const [producers, setProducers] = useState<ProducerProfile[]>([]);
  const [batteries, setBatteries] = useState<Battery[]>([]);
  const [devices, setDevices] = useState<IndustryDevice[]>([]);
  const [consumers, setConsumers] = useState<IndustryConsumerSummary[]>([]);

  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);

  const [actionBanner, setActionBanner] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);
  const [confirmAction, setConfirmAction] = useState<PendingDeviceAction | null>(
    null
  );
  const [isExecutingAction, setIsExecutingAction] = useState(false);

  const loadDashboard = useCallback(async (silent = false) => {
    if (silent) {
      setIsRefreshing(true);
    } else {
      setIsLoading(true);
    }

    const results = await Promise.allSettled([
      fetchIndustryOverview(),
      fetchProducers(),
      fetchBatteries(),
      fetchIndustryDevices(),
      fetchIndustryConsumers(),
    ]);

    const nextErrors: string[] = [];
    const labels = [
      'System Overview',
      'Producer Profile',
      'Batteries',
      'Registered Devices',
      'Consumers',
    ];
    const [overviewRes, producersRes, batteriesRes, devicesRes, consumersRes] =
      results;

    if (overviewRes.status === 'fulfilled') setOverview(overviewRes.value);
    if (producersRes.status === 'fulfilled') setProducers(producersRes.value);
    if (batteriesRes.status === 'fulfilled') setBatteries(batteriesRes.value);
    if (devicesRes.status === 'fulfilled') setDevices(devicesRes.value);
    if (consumersRes.status === 'fulfilled') setConsumers(consumersRes.value);

    results.forEach((res, idx) => {
      if (res.status === 'rejected') {
        nextErrors.push(`${labels[idx]}: ${extractApiErrors(res.reason)[0]}`);
      }
    });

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
    if (!hasPendingCommands) return;
    const timer = window.setInterval(() => {
      void loadDashboard(true);
    }, 3000);
    return () => window.clearInterval(timer);
  }, [hasPendingCommands, loadDashboard]);

  const handleConfirmAction = async () => {
    if (!confirmAction) return;
    setIsExecutingAction(true);
    setActionBanner(null);

    const { device, type } = confirmAction;
    try {
      if (type === 'approve') {
        await approveIndustryDevice(device.id);
        setActionBanner({
          type: 'success',
          text: `Device "${device.name}" (${device.device_id}) approved. Consumer appliance operations are now permitted when supply is enabled.`,
        });
      } else if (type === 'reject') {
        await rejectIndustryDevice(device.id);
        setActionBanner({
          type: 'success',
          text: `Device "${device.name}" (${device.device_id}) marked as rejected and blocked from operating.`,
        });
      } else if (type === 'stop') {
        const cmd = await stopIndustryDevice(device.id);
        setActionBanner({
          type: 'success',
          text: `Device-level STOP command queued for "${device.name}" (${device.device_id}, status: ${cmd.status}). Supply state changes after ESP32 acknowledgement.`,
        });
      } else {
        const cmd = await restoreIndustryDevice(device.id);
        setActionBanner({
          type: 'success',
          text: `Device-level RESTORE command queued for "${device.name}" (${device.device_id}, status: ${cmd.status}). Supply state changes after ESP32 acknowledgement.`,
        });
      }

      setConfirmAction(null);
      await loadDashboard(true);
    } catch (error) {
      setActionBanner({
        type: 'error',
        text: extractApiErrors(error).join(' '),
      });
      setConfirmAction(null);
    } finally {
      setIsExecutingAction(false);
    }
  };

  if (isLoading) {
    return <LoadingState message="Loading Central Industry Dashboard..." />;
  }

  return (
    <div className="page-stack">
      <div className="page-actions-bar">
        <div>
          <p className="page-lead">
            Central authority view for{' '}
            <strong>{producers[0]?.name || user?.name || 'IEMS Industry'}</strong>{' '}
            ({user?.email || '—'}). Monitor all consumers, approve ESP32 devices,
            control device-level supply, and inspect live battery storage.
          </p>
        </div>
        <div className="btn-row">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => void loadDashboard(true)}
            disabled={isRefreshing}
          >
            {isRefreshing ? 'Refreshing...' : 'Refresh System'}
          </button>
          <Link to="/industry/assistant" className="btn btn-primary">
            Open Industry AI
          </Link>
        </div>
      </div>

      <ErrorBanner
        errors={errors}
        title="Some Industry Panel requests returned errors"
      />

      {actionBanner && (
        <div
          className={`alert ${
            actionBanner.type === 'success' ? 'alert-success' : 'alert-error'
          }`}
          role="status"
        >
          {actionBanner.text}
        </div>
      )}

      {/* System KPI Cards */}
      <section className="stats-grid" aria-label="System Overview">
        <article className="stat-card">
          <span className="stat-label">Registered Consumers</span>
          <strong className="stat-value">
            {overview?.total_consumers ?? consumers.length}
          </strong>
          <span className="stat-sub">
            <Link to="/industry/consumers" className="text-link">
              View all consumers
            </Link>
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">Total ESP32 Devices</span>
          <strong className="stat-value">
            {overview?.total_devices ?? devices.length}
          </strong>
          <span className="stat-sub">
            {overview?.online_devices ?? 0} online ·{' '}
            {overview?.offline_devices ?? 0} offline
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">Approval Status</span>
          <strong className="stat-value">
            {overview?.approved_devices ?? 0} Approved
          </strong>
          <span className="stat-sub">
            {overview?.pending_approval_devices ?? 0} pending ·{' '}
            {overview?.rejected_devices ?? 0} rejected
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">Supply Control</span>
          <strong className="stat-value">
            {overview?.supply_enabled_devices ?? 0} Enabled
          </strong>
          <span className="stat-sub">
            {overview?.supply_disabled_devices ?? 0} disabled by Industry
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">Storage Batteries</span>
          <strong className="stat-value">{batteries.length}</strong>
          <span className="stat-sub">
            {batteries.filter((b) => b.is_active).length} active battery bank
            {batteries.filter((b) => b.is_active).length === 1 ? '' : 's'}
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">Unapproved Devices</span>
          <strong className="stat-value">
            {overview?.unapproved_devices ?? 0}
          </strong>
          <span className="stat-sub">
            Devices cannot operate until Industry approval
          </span>
        </article>
      </section>

      {/* Complete Device Monitoring & Control */}
      <section className="panel-card" aria-label="All Registered Devices">
        <div className="panel-card-header">
          <div>
            <h2 className="panel-card-title">
              All Registered ESP32 Devices ({devices.length})
            </h2>
            <p className="panel-card-subtitle">
              Inspect every device with its associated consumer, approve or
              reject new devices, and issue device-level STOP/RESTORE commands.
              Individual appliance toggles remain strictly consumer-only.
            </p>
          </div>
        </div>

        {devices.length === 0 ? (
          <div className="empty-state compact">
            No consumer ESP32 devices have been registered in IEMS yet.
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Device</th>
                  <th>Associated Consumer</th>
                  <th>Connection</th>
                  <th>Approval &amp; Supply</th>
                  <th>Main Cumulative kWh</th>
                  <th>Live Telemetry</th>
                  <th>Last Sync / Command</th>
                  <th>Industry Actions</th>
                </tr>
              </thead>
              <tbody>
                {devices.map((device) => {
                  const cmd = device.latest_command;
                  const isPendingCmd = cmd?.status === 'pending';
                  const isRevoked = device.status === 'revoked';

                  return (
                    <tr key={device.id}>
                      <td>
                        <div className="cell-primary">
                          <Link
                            to={`/industry/devices/${device.id}`}
                            className="text-link"
                          >
                            {device.name}
                          </Link>
                        </div>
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
                        <div className="cell-secondary">
                          Seen: {formatDateTime(device.last_seen_at)}
                        </div>
                      </td>
                      <td>
                        <div className="stack-xs">
                          <StatusBadge
                            label={device.approval_status.toUpperCase()}
                            tone={approvalStatusTone(device.approval_status)}
                          />
                          <StatusBadge
                            label={device.supply_enabled ? 'SUPPLY ON' : 'SUPPLY OFF'}
                            tone={supplyStatusTone(device.supply_enabled)}
                          />
                          <StatusBadge
                            label={`PWR: ${device.power_status.toUpperCase()}`}
                            tone={powerStatusTone(device.power_status)}
                          />
                        </div>
                      </td>
                      <td>
                        <strong>
                          {device.main_live_state
                            ? formatMetric(device.main_live_state.energy, 'kWh', 3)
                            : '—'}
                        </strong>
                        <div className="cell-secondary">
                          Channels sum:{' '}
                          {device.total_channel_energy !== null
                            ? formatMetric(device.total_channel_energy, 'kWh', 3)
                            : '—'}
                        </div>
                      </td>
                      <td>
                        {device.main_live_state ? (
                          <div className="cell-secondary">
                            {formatMetric(device.main_live_state.voltage, 'V', 1)}{' '}
                            · {formatMetric(device.main_live_state.current, 'A', 2)}{' '}
                            · {formatMetric(device.main_live_state.power, 'W', 1)}
                            <br />
                            PF: {formatMetric(device.main_live_state.power_factor, '')}
                          </div>
                        ) : device.latest_reading ? (
                          <div className="cell-secondary">
                            {formatMetric(device.latest_reading.voltage, 'V', 1)}{' '}
                            · {formatMetric(device.latest_reading.current, 'A', 2)}{' '}
                            · {formatMetric(device.latest_reading.power, 'W', 1)}
                          </div>
                        ) : (
                          <span className="cell-secondary">No readings yet</span>
                        )}
                      </td>
                      <td>
                        <div className="stack-xs">
                          <span className="cell-secondary">
                            Sync:{' '}
                            {formatDateTime(
                              device.main_live_state?.updated_at ??
                                device.last_seen_at
                            )}
                          </span>
                          {cmd ? (
                            <span className="cell-secondary">
                              {cmd.command === 'off' ? 'STOP' : 'RESTORE'}:{' '}
                              <StatusBadge
                                label={cmd.status.toUpperCase()}
                                tone={commandStatusTone(cmd.status)}
                              />
                            </span>
                          ) : (
                            <span className="cell-secondary">No commands</span>
                          )}
                        </div>
                      </td>
                      <td>
                        <div className="btn-row">
                          <Link
                            to={`/industry/devices/${device.id}`}
                            className="btn btn-secondary btn-xs"
                          >
                            Details
                          </Link>

                          {!device.is_industry_approved && (
                            <button
                              type="button"
                              className="btn btn-primary btn-xs"
                              onClick={() =>
                                setConfirmAction({ device, type: 'approve' })
                              }
                            >
                              Approve
                            </button>
                          )}

                          {device.approval_status !== 'rejected' && (
                            <button
                              type="button"
                              className="btn btn-danger-outline btn-xs"
                              onClick={() =>
                                setConfirmAction({ device, type: 'reject' })
                              }
                            >
                              Reject
                            </button>
                          )}

                          {device.is_industry_approved && (
                            <>
                              <button
                                type="button"
                                className="btn btn-danger-outline btn-xs"
                                disabled={isPendingCmd || isRevoked}
                                onClick={() =>
                                  setConfirmAction({ device, type: 'stop' })
                                }
                              >
                                STOP Device
                              </button>
                              <button
                                type="button"
                                className="btn btn-primary btn-xs"
                                disabled={isPendingCmd || isRevoked}
                                onClick={() =>
                                  setConfirmAction({ device, type: 'restore' })
                                }
                              >
                                RESTORE
                              </button>
                            </>
                          )}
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

      {/* Battery Storage Section */}
      <section className="panel-card" aria-label="Battery Storage">
        <div className="panel-card-header">
          <div>
            <h2 className="panel-card-title">Live Battery Storage</h2>
            <p className="panel-card-subtitle">
              Real-time battery state of charge, stored energy, voltage, current,
              power, and status.
            </p>
          </div>
        </div>

        {batteries.length === 0 ? (
          <div className="empty-state compact">
            No batteries registered under the central Industry yet.
          </div>
        ) : (
          <div className="live-cards-grid">
            {batteries.map((battery) => {
              const reading = battery.latest_reading;
              const soc = reading
                ? Math.min(100, Math.max(0, reading.battery_percentage))
                : 0;

              return (
                <article key={battery.id} className="battery-card">
                  <div className="panel-card-header">
                    <div>
                      <h3 className="panel-card-title">{battery.name}</h3>
                      <p className="cell-mono">Battery #{battery.id}</p>
                    </div>
                    <div className="btn-row">
                      <StatusBadge
                        label={battery.is_active ? 'ACTIVE' : 'INACTIVE'}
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
                          Updated: {formatDateTime(reading.created_at)}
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

      <ConfirmDialog
        open={Boolean(confirmAction)}
        title={
          confirmAction
            ? `Confirm ${confirmAction.type.toUpperCase()} — ${confirmAction.device.device_id}`
            : ''
        }
        message={
          confirmAction
            ? confirmAction.type === 'approve'
              ? `Approve "${confirmAction.device.name}" (${confirmAction.device.device_id}) for consumer ${confirmAction.device.customer_email}?`
              : confirmAction.type === 'reject'
              ? `Reject "${confirmAction.device.name}" (${confirmAction.device.device_id})? Its connected appliances will be blocked from operating.`
              : confirmAction.type === 'stop'
              ? `Queue a device-level STOP command for "${confirmAction.device.name}" (${confirmAction.device.device_id})? Once acknowledged by the ESP32, supply will be disabled and consumer appliance controls blocked.`
              : `Queue a device-level RESTORE command for "${confirmAction.device.name}" (${confirmAction.device.device_id})?`
            : ''
        }
        confirmLabel={
          confirmAction ? `Confirm ${confirmAction.type.toUpperCase()}` : 'Confirm'
        }
        variant={
          confirmAction?.type === 'reject' || confirmAction?.type === 'stop'
            ? 'danger'
            : 'primary'
        }
        isConfirming={isExecutingAction}
        onConfirm={() => void handleConfirmAction()}
        onCancel={() => setConfirmAction(null)}
      />
    </div>
  );
}
