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
  riskStatusTone,
  supplyStatusTone,
} from '../components/StatusBadge';
import { extractApiErrors } from '../services/api';
import {
  createDeviceCommand,
  fetchAppliances,
  fetchChannels,
  fetchCommands,
  fetchDeviceLiveStates,
  fetchDevices,
  fetchLiveStates,
} from '../services/consumerService';
import type {
  Appliance,
  ChannelLiveState,
  CommandAction,
  Device,
  DeviceChannel,
  DeviceCommand,
  DeviceLiveState,
} from '../types/consumer';
import { formatDateTime, formatMetric } from '../utils/formatters';

interface PendingToggleTarget {
  appliance: Appliance;
  action: CommandAction;
}

export function CustomerDashboard() {
  const [devices, setDevices] = useState<Device[]>([]);
  const [channels, setChannels] = useState<DeviceChannel[]>([]);
  const [appliances, setAppliances] = useState<Appliance[]>([]);
  const [deviceLiveStates, setDeviceLiveStates] = useState<DeviceLiveState[]>([]);
  const [liveStates, setLiveStates] = useState<ChannelLiveState[]>([]);
  const [commands, setCommands] = useState<DeviceCommand[]>([]);

  const [selectedMainDeviceId, setSelectedMainDeviceId] = useState<number | ''>('');
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  const [commandBanner, setCommandBanner] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);

  const [confirmTarget, setConfirmTarget] = useState<PendingToggleTarget | null>(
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
      fetchDevices(),
      fetchChannels(),
      fetchAppliances(),
      fetchDeviceLiveStates(),
      fetchLiveStates(),
      fetchCommands(),
    ]);

    const nextErrors: string[] = [];
    const labels = [
      'Devices',
      'Channels',
      'Appliances',
      'Main Connection Meters',
      'Channel Live States',
      'Commands',
    ];

    const [
      devicesRes,
      channelsRes,
      appliancesRes,
      deviceLiveRes,
      liveRes,
      commandsRes,
    ] = results;

    if (devicesRes.status === 'fulfilled') {
      setDevices(devicesRes.value);
      setSelectedMainDeviceId((prev) =>
        prev === '' && devicesRes.value.length > 0 ? devicesRes.value[0].id : prev
      );
    }
    if (channelsRes.status === 'fulfilled') setChannels(channelsRes.value);
    if (appliancesRes.status === 'fulfilled') setAppliances(appliancesRes.value);
    if (deviceLiveRes.status === 'fulfilled') setDeviceLiveStates(deviceLiveRes.value);
    if (liveRes.status === 'fulfilled') setLiveStates(liveRes.value);
    if (commandsRes.status === 'fulfilled') setCommands(commandsRes.value);

    results.forEach((res, idx) => {
      if (res.status === 'rejected') {
        const msgs = extractApiErrors(res.reason);
        nextErrors.push(`${labels[idx]}: ${msgs[0]}`);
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
    () => commands.some((cmd) => cmd.status === 'pending'),
    [commands]
  );

  useEffect(() => {
    if (!hasPendingCommands) return;
    const timer = window.setInterval(async () => {
      try {
        const [freshCommands, freshAppliances, freshDevices] = await Promise.all([
          fetchCommands(),
          fetchAppliances(),
          fetchDevices(),
        ]);
        setCommands(freshCommands);
        setAppliances(freshAppliances);
        setDevices(freshDevices);
      } catch {
        // Ignore transient polling errors; user can refresh manually.
      }
    }, 3000);

    return () => window.clearInterval(timer);
  }, [hasPendingCommands]);

  const deviceById = useMemo(
    () => new Map(devices.map((d) => [d.id, d])),
    [devices]
  );
  const channelById = useMemo(
    () => new Map(channels.map((c) => [c.id, c])),
    [channels]
  );
  const deviceLiveByDeviceId = useMemo(
    () => new Map(deviceLiveStates.map((s) => [s.device, s])),
    [deviceLiveStates]
  );
  const liveByChannelId = useMemo(
    () => new Map(liveStates.map((s) => [s.channel, s])),
    [liveStates]
  );

  const latestCommandByChannel = useMemo(() => {
    const sorted = [...commands].sort(
      (a, b) =>
        new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
    );
    const map = new Map<number, DeviceCommand>();
    sorted.forEach((cmd) => {
      if (!map.has(cmd.channel)) {
        map.set(cmd.channel, cmd);
      }
    });
    return map;
  }, [commands]);

  const onlineDevicesCount = useMemo(
    () => devices.filter((d) => d.status === 'online').length,
    [devices]
  );

  // Main connection cumulative energy summed strictly from DeviceLiveState (never channel sums).
  const totalMainCumulativeEnergy = useMemo(() => {
    const values = deviceLiveStates
      .map((s) => s.energy)
      .filter((v): v is number => v !== null && v !== undefined);
    if (values.length === 0) return null;
    return values.reduce((sum, v) => sum + v, 0);
  }, [deviceLiveStates]);

  const totalMainPower = useMemo(() => {
    const values = deviceLiveStates
      .map((s) => s.power)
      .filter((v): v is number => v !== null && v !== undefined);
    if (values.length === 0) return null;
    return values.reduce((sum, v) => sum + v, 0);
  }, [deviceLiveStates]);

  const totalApplianceCumulativeEnergy = useMemo(() => {
    const values = liveStates
      .map((s) => s.energy)
      .filter((v): v is number => v !== null && v !== undefined);
    if (values.length === 0) return null;
    return values.reduce((sum, v) => sum + v, 0);
  }, [liveStates]);

  const selectedDevice = useMemo(() => {
    if (devices.length === 0) return null;
    if (selectedMainDeviceId === '') return devices[0];
    return devices.find((d) => d.id === selectedMainDeviceId) || devices[0];
  }, [devices, selectedMainDeviceId]);

  const selectedMainLiveState = selectedDevice
    ? deviceLiveByDeviceId.get(selectedDevice.id) ?? null
    : null;

  const handleConfirmCommand = async () => {
    if (!confirmTarget) return;
    setIsSendingCommand(true);
    setCommandBanner(null);

    try {
      const created = await createDeviceCommand({
        channel: confirmTarget.appliance.channel,
        command: confirmTarget.action,
      });

      setCommands((prev) => [created, ...prev]);
      setCommandBanner({
        type: 'success',
        text: `Command ${created.command.toUpperCase()} queued for "${confirmTarget.appliance.name}" (status: ${created.status}). Waiting for ESP32 acknowledgement before updating power state.`,
      });
      setConfirmTarget(null);
    } catch (error) {
      const msgs = extractApiErrors(error);
      setCommandBanner({
        type: 'error',
        text: msgs.join(' '),
      });
      setConfirmTarget(null);
    } finally {
      setIsSendingCommand(false);
    }
  };

  if (isLoading) {
    return <LoadingState message="Loading consumer dashboard..." />;
  }

  return (
    <div className="page-stack">
      <div className="page-actions-bar">
        <div>
          <p className="page-lead">
            Two-level live energy monitoring: main home/device connection
            meters and individual appliance meters maintained by your ESP32
            hardware.
          </p>
        </div>
        <div className="btn-row">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => void loadDashboard(true)}
            disabled={isRefreshing}
          >
            {isRefreshing ? 'Refreshing...' : 'Refresh Data'}
          </button>
          <Link to="/customer/devices" className="btn btn-primary">
            Manage Devices
          </Link>
        </div>
      </div>

      <ErrorBanner
        errors={errors}
        title="Some dashboard endpoints returned errors"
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

      {/* Overview Cards */}
      <section className="stats-grid" aria-label="Energy overview">
        <article className="stat-card">
          <span className="stat-label">Connected Devices</span>
          <strong className="stat-value">
            {onlineDevicesCount} / {devices.length}
          </strong>
          <span className="stat-sub">
            Online ESP32 controllers
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">Connected Appliances</span>
          <strong className="stat-value">{appliances.length}</strong>
          <span className="stat-sub">
            Across {channels.filter((c) => c.is_active).length} active channel
            {channels.filter((c) => c.is_active).length === 1 ? '' : 's'}
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">Main Home Cumulative Energy</span>
          <strong className="stat-value">
            {totalMainCumulativeEnergy !== null
              ? formatMetric(totalMainCumulativeEnergy, 'kWh', 3)
              : '—'}
          </strong>
          <span className="stat-sub">
            Hardware main-meter cumulative kWh
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">Main Connection Power</span>
          <strong className="stat-value">
            {totalMainPower !== null ? formatMetric(totalMainPower, 'W') : '—'}
          </strong>
          <span className="stat-sub">
            Live main meter load
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">Monitored Appliances Cumulative</span>
          <strong className="stat-value">
            {totalApplianceCumulativeEnergy !== null
              ? formatMetric(totalApplianceCumulativeEnergy, 'kWh', 3)
              : '—'}
          </strong>
          <span className="stat-sub">
            Independent sub-meter cumulative kWh
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">Cumulative Comparison</span>
          <strong className="stat-value">Two-Level Sync</strong>
          <span className="stat-sub">
            <Link to="/customer/analytics" className="text-link">
              View Main vs. Appliance Meters
            </Link>
          </span>
        </article>
      </section>

      {/* Main Home / Device Connection Section */}
      <section className="panel-card" aria-label="Main Home Connection">
        <div className="panel-card-header">
          <div>
            <h2 className="panel-card-title">Main Home / Device Connection</h2>
            <p className="panel-card-subtitle">
              Cumulative energy and electrical parameters from your main meter
              (independent of appliance sub-meters).
            </p>
          </div>
          <div className="btn-row">
            {devices.length > 0 && (
              <select
                className="form-select"
                aria-label="Select main device"
                value={selectedDevice?.id ?? ''}
                onChange={(e) => setSelectedMainDeviceId(Number(e.target.value))}
              >
                {devices.map((dev) => (
                  <option key={dev.id} value={dev.id}>
                    {dev.name} ({dev.device_id})
                  </option>
                ))}
              </select>
            )}
            <Link to="/customer/live" className="btn btn-secondary btn-sm">
              Full Live View
            </Link>
          </div>
        </div>

        {!selectedDevice ? (
          <div className="empty-state compact">
            No ESP32 devices registered yet. Register a device to monitor your
            main connection.
          </div>
        ) : (
          <>
            <div className="live-meta-strip">
              <div className="live-meta-item">
                <span className="meta-label">Device</span>
                <span className="meta-inline">
                  {selectedDevice.name} ({selectedDevice.device_id})
                  <StatusBadge
                    label={selectedDevice.status.toUpperCase()}
                    tone={deviceStatusTone(selectedDevice.status)}
                  />
                </span>
              </div>
              <div className="live-meta-item">
                <span className="meta-label">Industry Approval &amp; Supply</span>
                <span className="meta-inline">
                  <StatusBadge
                    label={(selectedDevice.approval_status || 'pending').toUpperCase()}
                    tone={approvalStatusTone(selectedDevice.approval_status || 'pending')}
                  />
                  <StatusBadge
                    label={
                      selectedDevice.supply_enabled === false
                        ? 'SUPPLY DISABLED'
                        : 'SUPPLY ENABLED'
                    }
                    tone={supplyStatusTone(selectedDevice.supply_enabled !== false)}
                  />
                </span>
              </div>
              <div className="live-meta-item">
                <span className="meta-label">Last Synchronization</span>
                <span>
                  {formatDateTime(
                    selectedMainLiveState?.updated_at ??
                      selectedDevice.last_seen_at
                  )}
                </span>
              </div>
            </div>

            {!selectedMainLiveState ? (
              <div className="empty-state compact">
                No main-connection readings synchronized yet for{' '}
                <strong>{selectedDevice.device_id}</strong>.
              </div>
            ) : (
              <div className="telemetry-grid">
                <div className="telemetry-tile">
                  <span className="telemetry-label">Total Cumulative Energy</span>
                  <strong className="telemetry-value">
                    {formatMetric(selectedMainLiveState.energy, 'kWh', 3)}
                  </strong>
                </div>
                <div className="telemetry-tile">
                  <span className="telemetry-label">Voltage</span>
                  <strong className="telemetry-value">
                    {formatMetric(selectedMainLiveState.voltage, 'V')}
                  </strong>
                </div>
                <div className="telemetry-tile">
                  <span className="telemetry-label">Current</span>
                  <strong className="telemetry-value">
                    {formatMetric(selectedMainLiveState.current, 'A')}
                  </strong>
                </div>
                <div className="telemetry-tile">
                  <span className="telemetry-label">Power</span>
                  <strong className="telemetry-value">
                    {formatMetric(selectedMainLiveState.power, 'W')}
                  </strong>
                </div>
                <div className="telemetry-tile">
                  <span className="telemetry-label">Power Factor</span>
                  <strong className="telemetry-value">
                    {formatMetric(selectedMainLiveState.power_factor, '')}
                  </strong>
                </div>
                <div className="telemetry-tile">
                  <span className="telemetry-label">Meter Generation</span>
                  <strong className="telemetry-value">
                    {selectedMainLiveState.meter_generation}
                  </strong>
                </div>
                <div className="telemetry-tile">
                  <span className="telemetry-label">Last Reading Time</span>
                  <strong className="telemetry-value">
                    {formatDateTime(selectedMainLiveState.last_reading_at)}
                  </strong>
                </div>
                <div className="telemetry-tile">
                  <span className="telemetry-label">Last Synced</span>
                  <strong className="telemetry-value">
                    {formatDateTime(selectedMainLiveState.updated_at)}
                  </strong>
                </div>
              </div>
            )}
          </>
        )}
      </section>

      {/* Individual Appliance Monitoring */}
      <section className="panel-card" aria-label="Appliance monitoring">
        <div className="panel-card-header">
          <div>
            <h2 className="panel-card-title">
              Individual Appliances &amp; Cumulative Energy
            </h2>
            <p className="panel-card-subtitle">
              Cumulative energy (kWh) per appliance channel. Commands wait for
              ESP32 acknowledgement before power status changes.
            </p>
          </div>
          <Link to="/customer/appliances" className="btn btn-secondary btn-sm">
            Manage Appliances
          </Link>
        </div>

        {appliances.length === 0 ? (
          <div className="empty-state">
            <p>No appliances registered yet.</p>
            <Link to="/customer/appliances" className="btn btn-primary btn-sm">
              Assign an Appliance
            </Link>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Appliance</th>
                  <th>ESP32 Device</th>
                  <th>Power Status</th>
                  <th>Cumulative Energy</th>
                  <th>Live Electrical Readings</th>
                  <th>Risk</th>
                  <th>Control</th>
                </tr>
              </thead>
              <tbody>
                {appliances.map((appliance) => {
                  const channel = channelById.get(appliance.channel);
                  const device = channel ? deviceById.get(channel.device) : undefined;
                  const live = liveByChannelId.get(appliance.channel);
                  const latestCmd = latestCommandByChannel.get(appliance.channel);
                  const hasPendingCmd = latestCmd?.status === 'pending';
                  const isApproved = device ? device.is_industry_approved !== false : true;
                  const isSupplyEnabled = device ? device.supply_enabled !== false : true;
                  const blockedReason = !device
                    ? 'Device unavailable'
                    : !isApproved
                    ? device.approval_status === 'rejected'
                      ? 'Rejected by Industry'
                      : 'Pending Industry approval'
                    : !isSupplyEnabled
                    ? 'Supply disabled by Industry'
                    : device.status === 'revoked'
                    ? 'Device revoked'
                    : null;

                  return (
                    <tr key={appliance.id}>
                      <td>
                        <div className="cell-primary">{appliance.name}</div>
                        <div className="cell-secondary">
                          {appliance.appliance_type} · {channel?.channel_id || '—'}
                        </div>
                      </td>
                      <td>
                        <div className="cell-primary">
                          {device?.name || 'Unknown'}
                        </div>
                        <div className="cell-mono">{device?.device_id || '—'}</div>
                        {device && (
                          <div className="btn-row">
                            <StatusBadge
                              label={(device.approval_status || 'pending').toUpperCase()}
                              tone={approvalStatusTone(device.approval_status || 'pending')}
                            />
                            <StatusBadge
                              label={isSupplyEnabled ? 'SUPPLY ON' : 'SUPPLY OFF'}
                              tone={supplyStatusTone(isSupplyEnabled)}
                            />
                          </div>
                        )}
                      </td>
                      <td>
                        <div className="stack-xs">
                          <StatusBadge
                            label={appliance.power_status.toUpperCase()}
                            tone={powerStatusTone(appliance.power_status)}
                          />
                          {latestCmd && (
                            <span className="cell-secondary">
                              Cmd ({latestCmd.command.toUpperCase()}):{' '}
                              <StatusBadge
                                label={latestCmd.status.toUpperCase()}
                                tone={commandStatusTone(latestCmd.status)}
                              />
                            </span>
                          )}
                        </div>
                      </td>
                      <td>
                        <strong>
                          {live ? formatMetric(live.energy, 'kWh', 3) : '—'}
                        </strong>
                        <div className="cell-secondary">
                          {live?.meter_generation || 'Cumulative meter'}
                        </div>
                      </td>
                      <td>
                        {live ? (
                          <div className="cell-secondary">
                            {formatMetric(live.voltage, 'V', 1)} ·{' '}
                            {formatMetric(live.current, 'A', 2)} ·{' '}
                            {formatMetric(live.power, 'W', 1)}
                            <br />
                            Temp: {formatMetric(live.temperature, '°C', 1)} · PF:{' '}
                            {formatMetric(live.power_factor, '')}
                          </div>
                        ) : (
                          <span className="cell-secondary">No readings yet</span>
                        )}
                      </td>
                      <td>
                        <StatusBadge
                          label={(live?.risk_status || 'normal').toUpperCase()}
                          tone={riskStatusTone(live?.risk_status || 'normal')}
                        />
                      </td>
                      <td>
                        {appliance.is_controllable ? (
                          <div className="stack-xs">
                            <div className="btn-row">
                              <button
                                type="button"
                                className="btn btn-primary btn-xs"
                                disabled={hasPendingCmd || Boolean(blockedReason)}
                                onClick={() =>
                                  setConfirmTarget({ appliance, action: 'on' })
                                }
                              >
                                Turn ON
                              </button>
                              <button
                                type="button"
                                className="btn btn-secondary btn-xs"
                                disabled={hasPendingCmd || Boolean(blockedReason)}
                                onClick={() =>
                                  setConfirmTarget({ appliance, action: 'off' })
                                }
                              >
                                Turn OFF
                              </button>
                            </div>
                            {blockedReason && (
                              <span className="cell-secondary">
                                {blockedReason}
                              </span>
                            )}
                          </div>
                        ) : (
                          <span className="cell-secondary">Not controllable</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <ConfirmDialog
        open={Boolean(confirmTarget)}
        title={`Confirm ${confirmTarget?.action.toUpperCase()} Command`}
        message={
          confirmTarget
            ? `Send a ${confirmTarget.action.toUpperCase()} command to "${confirmTarget.appliance.name}"? The status will remain unchanged until your ESP32 device acknowledges execution.`
            : ''
        }
        confirmLabel={`Send ${confirmTarget?.action.toUpperCase() || ''}`}
        variant={confirmTarget?.action === 'off' ? 'danger' : 'primary'}
        isConfirming={isSendingCommand}
        onConfirm={() => void handleConfirmCommand()}
        onCancel={() => setConfirmTarget(null)}
      />
    </div>
  );
}
