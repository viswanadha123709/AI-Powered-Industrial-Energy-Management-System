import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { ErrorBanner, LoadingState } from '../components/PageStateBanner';
import {
  StatusBadge,
  approvalStatusTone,
  commandStatusTone,
  deviceStatusTone,
  powerStatusTone,
  riskStatusTone,
  supplyStatusTone,
} from '../components/StatusBadge';
import { extractApiErrors } from '../services/api';
import {
  approveIndustryDevice,
  fetchIndustryDeviceDetail,
  rejectIndustryDevice,
  restoreIndustryDevice,
  stopIndustryDevice,
} from '../services/industryService';
import type { IndustryDeviceDetail } from '../types/industry';
import { formatDateTime, formatMetric } from '../utils/formatters';

type PendingAction = 'approve' | 'reject' | 'stop' | 'restore' | null;

export function IndustryDeviceDetail() {
  const { id } = useParams<{ id: string }>();

  const [device, setDevice] = useState<IndustryDeviceDetail | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [errors, setErrors] = useState<string[]>([]);
  const [banner, setBanner] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);
  const [confirmAction, setConfirmAction] = useState<PendingAction>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const loadDetail = useCallback(
    async (silent = false) => {
      if (!id) return;
      if (!silent) setIsLoading(true);
      try {
        const data = await fetchIndustryDeviceDetail(id);
        setDevice(data);
        setErrors([]);
      } catch (error) {
        setErrors(extractApiErrors(error));
      } finally {
        setIsLoading(false);
      }
    },
    [id]
  );

  useEffect(() => {
    void loadDetail(false);
  }, [loadDetail]);

  const hasPendingCmd = device?.latest_command?.status === 'pending';

  useEffect(() => {
    if (!hasPendingCmd) return;
    const timer = window.setInterval(() => {
      void loadDetail(true);
    }, 3000);
    return () => window.clearInterval(timer);
  }, [hasPendingCmd, loadDetail]);

  const handleConfirm = async () => {
    if (!device || !confirmAction) return;
    setIsSubmitting(true);
    setBanner(null);

    try {
      if (confirmAction === 'approve') {
        const updated = await approveIndustryDevice(device.id);
        setDevice(updated);
        setBanner({
          type: 'success',
          text: `Device "${updated.device_id}" approved.`,
        });
      } else if (confirmAction === 'reject') {
        const updated = await rejectIndustryDevice(device.id);
        setDevice(updated);
        setBanner({
          type: 'success',
          text: `Device "${updated.device_id}" rejected.`,
        });
      } else if (confirmAction === 'stop') {
        const cmd = await stopIndustryDevice(device.id);
        setBanner({
          type: 'success',
          text: `Device-level STOP command queued (status: ${cmd.status}). Confirmed supply state updates after ESP32 acknowledgement.`,
        });
        await loadDetail(true);
      } else {
        const cmd = await restoreIndustryDevice(device.id);
        setBanner({
          type: 'success',
          text: `Device-level RESTORE command queued (status: ${cmd.status}). Confirmed supply state updates after ESP32 acknowledgement.`,
        });
        await loadDetail(true);
      }
      setConfirmAction(null);
    } catch (error) {
      setBanner({ type: 'error', text: extractApiErrors(error).join(' ') });
      setConfirmAction(null);
    } finally {
      setIsSubmitting(false);
    }
  };

  if (isLoading) {
    return <LoadingState message="Loading device details..." />;
  }

  if (!device) {
    return (
      <div className="page-stack">
        <Link to="/industry/dashboard" className="btn btn-secondary btn-sm">
          ← Back to Dashboard
        </Link>
        <ErrorBanner errors={errors.length ? errors : ['Device not found.']} />
      </div>
    );
  }

  const isRevoked = device.status === 'revoked';

  return (
    <div className="page-stack">
      <div className="page-actions-bar">
        <div className="btn-row">
          <Link to="/industry/dashboard" className="btn btn-secondary btn-sm">
            ← All Devices
          </Link>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => void loadDetail(true)}
          >
            Refresh
          </button>
        </div>
        <div className="btn-row">
          {!device.is_industry_approved && (
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => setConfirmAction('approve')}
            >
              Approve Device
            </button>
          )}
          {device.approval_status !== 'rejected' && (
            <button
              type="button"
              className="btn btn-danger-outline btn-sm"
              onClick={() => setConfirmAction('reject')}
            >
              Reject Device
            </button>
          )}
          {device.is_industry_approved && (
            <>
              <button
                type="button"
                className="btn btn-danger-outline btn-sm"
                disabled={Boolean(hasPendingCmd) || isRevoked}
                onClick={() => setConfirmAction('stop')}
              >
                STOP Entire Device
              </button>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={Boolean(hasPendingCmd) || isRevoked}
                onClick={() => setConfirmAction('restore')}
              >
                RESTORE Device Supply
              </button>
            </>
          )}
        </div>
      </div>

      <ErrorBanner errors={errors} />

      {banner && (
        <div
          className={`alert ${
            banner.type === 'success' ? 'alert-success' : 'alert-error'
          }`}
          role="status"
        >
          {banner.text}
        </div>
      )}

      {/* Main area + Associated Consumer Side Panel */}
      <div className="device-detail-layout">
        {/* MAIN AREA */}
        <div className="page-stack">
          <section className="panel-card" aria-label="Device status and live readings">
            <div className="panel-card-header">
              <div>
                <h2 className="panel-card-title">
                  {device.name} <span className="cell-mono">({device.device_id})</span>
                </h2>
                <p className="panel-card-subtitle">
                  Last communication: {formatDateTime(device.last_seen_at)}
                </p>
              </div>
              <div className="btn-row">
                <StatusBadge
                  label={device.status.toUpperCase()}
                  tone={deviceStatusTone(device.status)}
                />
                <StatusBadge
                  label={device.approval_status.toUpperCase()}
                  tone={approvalStatusTone(device.approval_status)}
                />
                <StatusBadge
                  label={device.supply_enabled ? 'SUPPLY ENABLED' : 'SUPPLY DISABLED'}
                  tone={supplyStatusTone(device.supply_enabled)}
                />
                <StatusBadge
                  label={`POWER: ${device.power_status.toUpperCase()}`}
                  tone={powerStatusTone(device.power_status)}
                />
              </div>
            </div>

            {device.device_live_state ? (
              <div className="telemetry-grid">
                <div className="telemetry-tile">
                  <span className="telemetry-label">Main Cumulative Energy</span>
                  <strong className="telemetry-value">
                    {formatMetric(device.device_live_state.energy, 'kWh', 3)}
                  </strong>
                </div>
                <div className="telemetry-tile">
                  <span className="telemetry-label">Main Voltage</span>
                  <strong className="telemetry-value">
                    {formatMetric(device.device_live_state.voltage, 'V')}
                  </strong>
                </div>
                <div className="telemetry-tile">
                  <span className="telemetry-label">Main Current</span>
                  <strong className="telemetry-value">
                    {formatMetric(device.device_live_state.current, 'A')}
                  </strong>
                </div>
                <div className="telemetry-tile">
                  <span className="telemetry-label">Main Power</span>
                  <strong className="telemetry-value">
                    {formatMetric(device.device_live_state.power, 'W')}
                  </strong>
                </div>
                <div className="telemetry-tile">
                  <span className="telemetry-label">Power Factor</span>
                  <strong className="telemetry-value">
                    {formatMetric(device.device_live_state.power_factor, '')}
                  </strong>
                </div>
                <div className="telemetry-tile">
                  <span className="telemetry-label">Meter Generation</span>
                  <strong className="telemetry-value">
                    {device.device_live_state.meter_generation}
                  </strong>
                </div>
                <div className="telemetry-tile">
                  <span className="telemetry-label">Channels Cumulative Sum</span>
                  <strong className="telemetry-value">
                    {device.total_channel_energy !== null
                      ? formatMetric(device.total_channel_energy, 'kWh', 3)
                      : '—'}
                  </strong>
                </div>
                <div className="telemetry-tile">
                  <span className="telemetry-label">Last Synchronization</span>
                  <strong className="telemetry-value">
                    {formatDateTime(device.device_live_state.updated_at)}
                  </strong>
                </div>
              </div>
            ) : (
              <div className="empty-state compact">
                No main-connection energy readings received for this device yet.
              </div>
            )}
          </section>

          <section className="panel-card" aria-label="Channels and connected appliances">
            <div className="panel-card-header">
              <div>
                <h2 className="panel-card-title">
                  Channels &amp; Connected Appliances (Read-Only Monitoring)
                </h2>
                <p className="panel-card-subtitle">
                  Industry monitors connected appliances here; individual
                  appliance switching belongs only to the Consumer.
                </p>
              </div>
            </div>

            {device.channels.length === 0 ? (
              <div className="empty-state compact">
                No channels registered on this device yet.
              </div>
            ) : (
              <div className="table-responsive">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Channel</th>
                      <th>Connected Appliance</th>
                      <th>Appliance Power</th>
                      <th>Cumulative kWh</th>
                      <th>Live Readings</th>
                      <th>Risk</th>
                    </tr>
                  </thead>
                  <tbody>
                    {device.channels.map((ch) => (
                      <tr key={ch.id}>
                        <td>
                          <div className="cell-primary">
                            {ch.name} (#{ch.channel_number})
                          </div>
                          <div className="cell-mono">
                            {ch.channel_id} · {ch.is_active ? 'Active' : 'Inactive'}
                          </div>
                        </td>
                        <td>
                          {ch.appliance ? (
                            <>
                              <div className="cell-primary">
                                {ch.appliance.name}
                              </div>
                              <div className="cell-secondary">
                                {ch.appliance.appliance_type} ·{' '}
                                {formatMetric(ch.appliance.rated_power, 'W', 0)}
                              </div>
                            </>
                          ) : (
                            <span className="cell-secondary">Unassigned</span>
                          )}
                        </td>
                        <td>
                          {ch.appliance ? (
                            <StatusBadge
                              label={ch.appliance.power_status.toUpperCase()}
                              tone={powerStatusTone(ch.appliance.power_status)}
                            />
                          ) : (
                            '—'
                          )}
                        </td>
                        <td>
                          <strong>
                            {ch.live_state
                              ? formatMetric(ch.live_state.energy, 'kWh', 3)
                              : '—'}
                          </strong>
                          <div className="cell-secondary">
                            {ch.live_state?.meter_generation || ''}
                          </div>
                        </td>
                        <td>
                          {ch.live_state ? (
                            <div className="cell-secondary">
                              {formatMetric(ch.live_state.voltage, 'V', 1)} ·{' '}
                              {formatMetric(ch.live_state.current, 'A', 2)} ·{' '}
                              {formatMetric(ch.live_state.power, 'W', 1)}
                              <br />
                              Temp: {formatMetric(ch.live_state.temperature, '°C', 1)}
                            </div>
                          ) : (
                            <span className="cell-secondary">No data</span>
                          )}
                        </td>
                        <td>
                          {ch.live_state ? (
                            <StatusBadge
                              label={ch.live_state.risk_status.toUpperCase()}
                              tone={riskStatusTone(ch.live_state.risk_status)}
                            />
                          ) : (
                            '—'
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="panel-card" aria-label="Device-level supply commands">
            <div className="panel-card-header">
              <div>
                <h2 className="panel-card-title">Device-Level Supply Command Log</h2>
                <p className="panel-card-subtitle">
                  Recent STOP / RESTORE commands and ESP32 acknowledgement status.
                </p>
              </div>
            </div>

            {device.recent_commands.length === 0 ? (
              <div className="empty-state compact">
                No device-level supply commands issued for this device yet.
              </div>
            ) : (
              <div className="table-responsive">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Command</th>
                      <th>Status</th>
                      <th>ESP32 Response</th>
                      <th>Requested</th>
                      <th>Completed</th>
                    </tr>
                  </thead>
                  <tbody>
                    {device.recent_commands.map((cmd) => (
                      <tr key={cmd.command_id}>
                        <td>
                          <strong>
                            {cmd.command === 'off' ? 'STOP DEVICE' : 'RESTORE DEVICE'}
                          </strong>
                        </td>
                        <td>
                          <StatusBadge
                            label={cmd.status.toUpperCase()}
                            tone={commandStatusTone(cmd.status)}
                          />
                        </td>
                        <td>{cmd.response_message || 'Awaiting ESP32'}</td>
                        <td>{formatDateTime(cmd.created_at)}</td>
                        <td>{formatDateTime(cmd.completed_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>

        {/* SIDE PANEL: Associated Consumer & Device Authorization */}
        <aside className="page-stack" aria-label="Associated consumer information">
          <section className="panel-card">
            <div className="panel-card-header">
              <div>
                <h2 className="panel-card-title">Associated Consumer</h2>
                <p className="panel-card-subtitle">
                  Registered owner of this ESP32 controller.
                </p>
              </div>
            </div>
            <div className="side-info-list">
              <div className="side-info-item">
                <span className="meta-label">Consumer Name</span>
                <strong>{device.consumer.name}</strong>
              </div>
              <div className="side-info-item">
                <span className="meta-label">Email</span>
                <span>{device.consumer.email}</span>
              </div>
              <div className="side-info-item">
                <span className="meta-label">Account ID / Age</span>
                <span>
                  #{device.consumer.id} · Age {device.consumer.age}
                </span>
              </div>
              <div className="side-info-item">
                <span className="meta-label">Main Device Meter (Cumulative)</span>
                <strong>
                  {device.consumer.main_device_energy_kwh !== null
                    ? formatMetric(device.consumer.main_device_energy_kwh, 'kWh', 3)
                    : '—'}
                </strong>
              </div>
              <div className="side-info-item">
                <span className="meta-label">Monitored Channels (Cumulative)</span>
                <strong>
                  {device.consumer.channel_energy_kwh !== null
                    ? formatMetric(device.consumer.channel_energy_kwh, 'kWh', 3)
                    : '—'}
                </strong>
              </div>
            </div>
          </section>

          <section className="panel-card">
            <div className="panel-card-header">
              <div>
                <h2 className="panel-card-title">Device Authorization</h2>
                <p className="panel-card-subtitle">
                  Approval &amp; supply permissions enforced in backend.
                </p>
              </div>
            </div>
            <div className="side-info-list">
              <div className="side-info-item">
                <span className="meta-label">Device ID</span>
                <span className="cell-mono">{device.device_id}</span>
              </div>
              <div className="side-info-item">
                <span className="meta-label">Approval Status</span>
                <StatusBadge
                  label={device.approval_status.toUpperCase()}
                  tone={approvalStatusTone(device.approval_status)}
                />
              </div>
              <div className="side-info-item">
                <span className="meta-label">Approved At</span>
                <span>{formatDateTime(device.approved_at)}</span>
              </div>
              <div className="side-info-item">
                <span className="meta-label">Supply Enabled</span>
                <StatusBadge
                  label={device.supply_enabled ? 'YES (ENABLED)' : 'NO (STOPPED)'}
                  tone={supplyStatusTone(device.supply_enabled)}
                />
              </div>
              <div className="side-info-item">
                <span className="meta-label">Registered On</span>
                <span>{formatDateTime(device.created_at)}</span>
              </div>
            </div>
          </section>
        </aside>
      </div>

      <ConfirmDialog
        open={Boolean(confirmAction)}
        title={`Confirm ${confirmAction?.toUpperCase() || ''} — ${device.device_id}`}
        message={
          confirmAction === 'approve'
            ? `Approve "${device.name}" (${device.device_id}) so ${device.consumer.name} can operate connected appliances?`
            : confirmAction === 'reject'
            ? `Reject "${device.name}" (${device.device_id})?`
            : confirmAction === 'stop'
            ? `Queue a device-level STOP command for "${device.name}"?`
            : `Queue a device-level RESTORE command for "${device.name}"?`
        }
        confirmLabel={`Confirm ${confirmAction?.toUpperCase() || ''}`}
        variant={
          confirmAction === 'reject' || confirmAction === 'stop'
            ? 'danger'
            : 'primary'
        }
        isConfirming={isSubmitting}
        onConfirm={() => void handleConfirm()}
        onCancel={() => setConfirmAction(null)}
      />
    </div>
  );
}
