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
  fetchDailyEnergySummaries,
  fetchDevices,
  fetchLiveStates,
  fetchMonthlyEnergySummaries,
} from '../services/consumerService';
import type {
  Appliance,
  ChannelLiveState,
  CommandAction,
  DailyEnergySummary,
  Device,
  DeviceChannel,
  DeviceCommand,
  MonthlyEnergySummary,
} from '../types/consumer';
import {
  formatDateTime,
  formatMetric,
  getLocalIsoDate,
} from '../utils/formatters';

interface PendingToggleTarget {
  appliance: Appliance;
  action: CommandAction;
}

export function CustomerDashboard() {
  const [devices, setDevices] = useState<Device[]>([]);
  const [channels, setChannels] = useState<DeviceChannel[]>([]);
  const [appliances, setAppliances] = useState<Appliance[]>([]);
  const [liveStates, setLiveStates] = useState<ChannelLiveState[]>([]);
  const [commands, setCommands] = useState<DeviceCommand[]>([]);
  const [dailyEnergy, setDailyEnergy] = useState<DailyEnergySummary[]>([]);
  const [monthlyEnergy, setMonthlyEnergy] = useState<MonthlyEnergySummary[]>([]);

  const [selectedLiveChannelId, setSelectedLiveChannelId] = useState<number | ''>('');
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
      fetchLiveStates(),
      fetchCommands(),
      fetchDailyEnergySummaries(),
      fetchMonthlyEnergySummaries(),
    ]);

    const nextErrors: string[] = [];
    const labels = [
      'Devices',
      'Channels',
      'Appliances',
      'Live States',
      'Commands',
      'Daily Energy',
      'Monthly Energy',
    ];

    const [
      devicesRes,
      channelsRes,
      appliancesRes,
      liveRes,
      commandsRes,
      dailyRes,
      monthlyRes,
    ] = results;

    if (devicesRes.status === 'fulfilled') setDevices(devicesRes.value);
    if (channelsRes.status === 'fulfilled') setChannels(channelsRes.value);
    if (appliancesRes.status === 'fulfilled') setAppliances(appliancesRes.value);
    if (liveRes.status === 'fulfilled') {
      setLiveStates(liveRes.value);
      setSelectedLiveChannelId((prev) =>
        prev === '' && liveRes.value.length > 0 ? liveRes.value[0].channel : prev
      );
    }
    if (commandsRes.status === 'fulfilled') setCommands(commandsRes.value);
    if (dailyRes.status === 'fulfilled') setDailyEnergy(dailyRes.value);
    if (monthlyRes.status === 'fulfilled') setMonthlyEnergy(monthlyRes.value);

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

  // Poll backend while any device command is pending ESP32 acknowledgement.
  const hasPendingCommands = useMemo(
    () => commands.some((cmd) => cmd.status === 'pending'),
    [commands]
  );

  useEffect(() => {
    if (!hasPendingCommands) {
      return;
    }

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

  const currentTotalPower = useMemo(() => {
    const values = liveStates
      .map((s) => s.power)
      .filter((v): v is number => v !== null && v !== undefined);
    if (values.length === 0) return null;
    return values.reduce((sum, v) => sum + v, 0);
  }, [liveStates]);

  const todayEnergyKwh = useMemo(() => {
    const todayIso = getLocalIsoDate();
    const match = dailyEnergy.find((entry) => entry.date === todayIso);
    return match ? match.total_energy : null;
  }, [dailyEnergy]);

  const thisMonthEnergyKwh = useMemo(() => {
    const now = new Date();
    const month = now.getMonth() + 1;
    const year = now.getFullYear();
    const match = monthlyEnergy.find(
      (entry) => entry.month === month && entry.year === year
    );
    return match ? match.total_energy : null;
  }, [monthlyEnergy]);

  const activeLiveState = useMemo(() => {
    if (liveStates.length === 0) return null;
    if (selectedLiveChannelId === '') return liveStates[0];
    return (
      liveStates.find((s) => s.channel === selectedLiveChannelId) ||
      liveStates[0]
    );
  }, [liveStates, selectedLiveChannelId]);

  const activeLiveChannel = activeLiveState
    ? channelById.get(activeLiveState.channel)
    : undefined;
  const activeLiveDevice = activeLiveChannel
    ? deviceById.get(activeLiveChannel.device)
    : undefined;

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
            Monitor connected ESP32 hardware, live sensor telemetry, and
            appliance control status.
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
          <strong className="stat-value">{onlineDevicesCount}</strong>
          <span className="stat-sub">
            {devices.length} total registered ESP32 device
            {devices.length === 1 ? '' : 's'}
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
          <span className="stat-label">Current Power</span>
          <strong className="stat-value">
            {currentTotalPower !== null ? formatMetric(currentTotalPower, 'W') : '—'}
          </strong>
          <span className="stat-sub">
            {liveStates.length > 0
              ? `Summed from ${liveStates.length} live channel${
                  liveStates.length === 1 ? '' : 's'
                }`
              : 'No live readings received yet'}
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">Today&apos;s Energy</span>
          <strong className="stat-value">
            {todayEnergyKwh !== null ? formatMetric(todayEnergyKwh, 'kWh') : '—'}
          </strong>
          <span className="stat-sub">
            {todayEnergyKwh !== null
              ? 'From DailyEnergySummary'
              : 'No energy data recorded today'}
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">This Month&apos;s Energy</span>
          <strong className="stat-value">
            {thisMonthEnergyKwh !== null
              ? formatMetric(thisMonthEnergyKwh, 'kWh')
              : '—'}
          </strong>
          <span className="stat-sub">
            {thisMonthEnergyKwh !== null
              ? 'From MonthlyEnergySummary'
              : 'No monthly summary recorded yet'}
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">Estimated Electricity Bill</span>
          <strong className="stat-value">Not Available</strong>
          <span className="stat-sub">
            Tariff / bill estimation API not yet implemented
          </span>
        </article>
      </section>

      {/* Live Monitoring Summary */}
      <section className="panel-card" aria-label="Live sensor telemetry">
        <div className="panel-card-header">
          <div>
            <h2 className="panel-card-title">Live Monitoring</h2>
            <p className="panel-card-subtitle">
              Latest sensor telemetry reported by ESP32 channels.
            </p>
          </div>
          <div className="btn-row">
            {liveStates.length > 0 && (
              <select
                className="form-select"
                aria-label="Select channel for live telemetry"
                value={activeLiveState?.channel ?? ''}
                onChange={(e) => setSelectedLiveChannelId(Number(e.target.value))}
              >
                {liveStates.map((state) => {
                  const ch = channelById.get(state.channel);
                  return (
                    <option key={state.channel} value={state.channel}>
                      {ch ? `${ch.name} (${ch.channel_id})` : `Channel #${state.channel}`}
                    </option>
                  );
                })}
              </select>
            )}
            <Link to="/customer/live" className="btn btn-secondary btn-sm">
              Full Live View
            </Link>
          </div>
        </div>

        {!activeLiveState ? (
          <div className="empty-state compact">
            No live sensor readings available yet. Connect an ESP32 device and
            post readings to see live telemetry.
          </div>
        ) : (
          <>
            <div className="live-meta-strip">
              <div className="live-meta-item">
                <span className="meta-label">Device</span>
                <span className="meta-inline">
                  {activeLiveDevice
                    ? `${activeLiveDevice.name} (${activeLiveDevice.device_id})`
                    : 'Unknown Device'}
                  {activeLiveDevice && (
                    <StatusBadge
                      label={activeLiveDevice.status.toUpperCase()}
                      tone={deviceStatusTone(activeLiveDevice.status)}
                    />
                  )}
                </span>
              </div>
              <div className="live-meta-item">
                <span className="meta-label">Risk Status</span>
                <StatusBadge
                  label={activeLiveState.risk_status.toUpperCase()}
                  tone={riskStatusTone(activeLiveState.risk_status)}
                />
              </div>
              <div className="live-meta-item">
                <span className="meta-label">Last Updated</span>
                <span>{formatDateTime(activeLiveState.updated_at)}</span>
              </div>
            </div>

            <div className="telemetry-grid">
              <div className="telemetry-tile">
                <span className="telemetry-label">Voltage</span>
                <strong className="telemetry-value">
                  {formatMetric(activeLiveState.voltage, 'V')}
                </strong>
              </div>
              <div className="telemetry-tile">
                <span className="telemetry-label">Current</span>
                <strong className="telemetry-value">
                  {formatMetric(activeLiveState.current, 'A')}
                </strong>
              </div>
              <div className="telemetry-tile">
                <span className="telemetry-label">Power</span>
                <strong className="telemetry-value">
                  {formatMetric(activeLiveState.power, 'W')}
                </strong>
              </div>
              <div className="telemetry-tile">
                <span className="telemetry-label">Temperature</span>
                <strong className="telemetry-value">
                  {formatMetric(activeLiveState.temperature, '°C', 1)}
                </strong>
              </div>
              <div className="telemetry-tile">
                <span className="telemetry-label">Energy</span>
                <strong className="telemetry-value">
                  {formatMetric(activeLiveState.energy, 'kWh', 3)}
                </strong>
              </div>
              <div className="telemetry-tile">
                <span className="telemetry-label">Frequency</span>
                <strong className="telemetry-value">
                  {formatMetric(activeLiveState.frequency, 'Hz')}
                </strong>
              </div>
              <div className="telemetry-tile">
                <span className="telemetry-label">Power Factor</span>
                <strong className="telemetry-value">
                  {formatMetric(activeLiveState.power_factor, '')}
                </strong>
              </div>
            </div>
          </>
        )}
      </section>

      {/* Appliance Monitoring */}
      <section className="panel-card" aria-label="Appliance monitoring">
        <div className="panel-card-header">
          <div>
            <h2 className="panel-card-title">Appliance Monitoring &amp; Control</h2>
            <p className="panel-card-subtitle">
              Commands wait for ESP32 acknowledgement before power status changes.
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
                  <th>Channel</th>
                  <th>Rated Power</th>
                  <th>Power Status</th>
                  <th>Latest Readings</th>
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
                          {appliance.appliance_type} ·{' '}
                          {appliance.is_controllable ? 'Controllable' : 'Monitor Only'}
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
                        <div className="cell-primary">
                          {channel?.name || `Channel #${appliance.channel}`}
                        </div>
                        <div className="cell-mono">{channel?.channel_id || '—'}</div>
                      </td>
                      <td>{formatMetric(appliance.rated_power, 'W', 0)}</td>
                      <td>
                        <div className="stack-xs">
                          <StatusBadge
                            label={appliance.power_status.toUpperCase()}
                            tone={powerStatusTone(appliance.power_status)}
                          />
                          {latestCmd && (
                            <span className="cell-secondary">
                              Last cmd ({latestCmd.command.toUpperCase()}):{' '}
                              <StatusBadge
                                label={latestCmd.status.toUpperCase()}
                                tone={commandStatusTone(latestCmd.status)}
                              />
                            </span>
                          )}
                        </div>
                      </td>
                      <td>
                        {live ? (
                          <div className="cell-secondary">
                            {formatMetric(live.power, 'W', 1)} ·{' '}
                            {formatMetric(live.voltage, 'V', 1)} ·{' '}
                            {formatMetric(live.current, 'A', 2)}
                            <br />
                            Temp: {formatMetric(live.temperature, '°C', 1)}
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
