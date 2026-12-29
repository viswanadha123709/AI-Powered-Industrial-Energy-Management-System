import { useCallback, useEffect, useMemo, useState } from 'react';
import { EnergyChart } from '../components/EnergyChart';
import { ErrorBanner, LoadingState } from '../components/PageStateBanner';
import { StatusBadge, deviceStatusTone } from '../components/StatusBadge';
import { extractApiErrors } from '../services/api';
import {
  fetchAppliances,
  fetchChannels,
  fetchDeviceLiveStates,
  fetchDevices,
  fetchLiveStates,
} from '../services/consumerService';
import type {
  Appliance,
  ChannelLiveState,
  Device,
  DeviceChannel,
  DeviceLiveState,
} from '../types/consumer';
import { formatDateTime, formatMetric } from '../utils/formatters';

export function EnergyAnalytics() {
  const [devices, setDevices] = useState<Device[]>([]);
  const [channels, setChannels] = useState<DeviceChannel[]>([]);
  const [appliances, setAppliances] = useState<Appliance[]>([]);
  const [deviceLiveStates, setDeviceLiveStates] = useState<DeviceLiveState[]>([]);
  const [channelLiveStates, setChannelLiveStates] = useState<ChannelLiveState[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [errors, setErrors] = useState<string[]>([]);

  const loadAnalytics = useCallback(async () => {
    setIsLoading(true);
    const results = await Promise.allSettled([
      fetchDevices(),
      fetchChannels(),
      fetchAppliances(),
      fetchDeviceLiveStates(),
      fetchLiveStates(),
    ]);

    const labels = [
      'Devices',
      'Channels',
      'Appliances',
      'Main Device Meters',
      'Appliance Channel Meters',
    ];
    const nextErrors: string[] = [];

    if (results[0].status === 'fulfilled') setDevices(results[0].value);
    if (results[1].status === 'fulfilled') setChannels(results[1].value);
    if (results[2].status === 'fulfilled') setAppliances(results[2].value);
    if (results[3].status === 'fulfilled') setDeviceLiveStates(results[3].value);
    if (results[4].status === 'fulfilled') setChannelLiveStates(results[4].value);

    results.forEach((res, idx) => {
      if (res.status === 'rejected') {
        nextErrors.push(`${labels[idx]}: ${extractApiErrors(res.reason)[0]}`);
      }
    });

    setErrors(nextErrors);
    setIsLoading(false);
  }, []);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  const deviceById = useMemo(
    () => new Map(devices.map((d) => [d.id, d])),
    [devices]
  );
  const channelById = useMemo(
    () => new Map(channels.map((c) => [c.id, c])),
    [channels]
  );
  const applianceByChannelId = useMemo(
    () => new Map(appliances.map((a) => [a.channel, a])),
    [appliances]
  );

  const mainCumulativeTotal = useMemo(() => {
    const vals = deviceLiveStates
      .map((s) => s.energy)
      .filter((v): v is number => v !== null && v !== undefined);
    if (vals.length === 0) return null;
    return vals.reduce((sum, v) => sum + v, 0);
  }, [deviceLiveStates]);

  const applianceCumulativeTotal = useMemo(() => {
    const vals = channelLiveStates
      .map((s) => s.energy)
      .filter((v): v is number => v !== null && v !== undefined);
    if (vals.length === 0) return null;
    return vals.reduce((sum, v) => sum + v, 0);
  }, [channelLiveStates]);

  const unmonitoredDifference = useMemo(() => {
    if (mainCumulativeTotal === null || applianceCumulativeTotal === null) {
      return null;
    }
    return mainCumulativeTotal - applianceCumulativeTotal;
  }, [mainCumulativeTotal, applianceCumulativeTotal]);

  const mainDeviceChartData = useMemo(
    () =>
      deviceLiveStates
        .filter((s) => s.energy !== null && s.energy !== undefined)
        .map((state) => {
          const dev = deviceById.get(state.device);
          return {
            label: dev ? dev.device_id : `Dev #${state.device}`,
            value: state.energy ?? 0,
          };
        }),
    [deviceLiveStates, deviceById]
  );

  const applianceChartData = useMemo(
    () =>
      channelLiveStates
        .filter((s) => s.energy !== null && s.energy !== undefined)
        .map((state) => {
          const app = applianceByChannelId.get(state.channel);
          const ch = channelById.get(state.channel);
          return {
            label: app?.name || ch?.channel_id || `Ch #${state.channel}`,
            value: state.energy ?? 0,
          };
        }),
    [channelLiveStates, applianceByChannelId, channelById]
  );

  if (isLoading) {
    return <LoadingState message="Loading cumulative energy monitoring..." />;
  }

  return (
    <div className="page-stack">
      <div className="page-actions-bar">
        <p className="page-lead">
          Main-device versus individual-appliance cumulative energy monitoring.
          All values below are hardware-measured cumulative kWh registers (not
          daily or monthly totals).
        </p>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => void loadAnalytics()}
        >
          Refresh Meters
        </button>
      </div>

      <ErrorBanner errors={errors} title="Unable to load meter states" />

      {/* Two-Level Cumulative Summary Cards */}
      <section className="stats-grid analytics-stats" aria-label="Cumulative energy summary">
        <article className="stat-card">
          <span className="stat-label">Main Device Meters (Cumulative kWh)</span>
          <strong className="stat-value">
            {mainCumulativeTotal !== null
              ? formatMetric(mainCumulativeTotal, 'kWh', 3)
              : 'No Data'}
          </strong>
          <span className="stat-sub">
            Independent main connection cumulative energy across{' '}
            {deviceLiveStates.length} device meter
            {deviceLiveStates.length === 1 ? '' : 's'}
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">
            Monitored Appliances (Cumulative kWh)
          </span>
          <strong className="stat-value">
            {applianceCumulativeTotal !== null
              ? formatMetric(applianceCumulativeTotal, 'kWh', 3)
              : 'No Data'}
          </strong>
          <span className="stat-sub">
            Sum of {channelLiveStates.length} individual channel cumulative
            meter{channelLiveStates.length === 1 ? '' : 's'}
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">Main vs. Appliance Difference</span>
          <strong className="stat-value">
            {unmonitoredDifference !== null
              ? formatMetric(unmonitoredDifference, 'kWh', 3)
              : 'Not Available'}
          </strong>
          <span className="stat-sub">
            Main meter may include other unmonitored loads or independent meter
            generations
          </span>
        </article>
      </section>

      {/* Two-Level Cumulative Bar Charts */}
      <div className="charts-grid">
        <EnergyChart
          title="Main Device Meters (Cumulative kWh)"
          subtitle="Independent hardware main-connection energy per ESP32 device"
          unit="Cumulative kWh"
          data={mainDeviceChartData}
          emptyMessage="No main-device cumulative energy readings received yet."
        />

        <EnergyChart
          title="Individual Appliances / Channels (Cumulative kWh)"
          subtitle="Independent sub-meter cumulative energy per monitored channel"
          unit="Cumulative kWh"
          data={applianceChartData}
          emptyMessage="No individual appliance cumulative energy readings received yet."
        />
      </div>

      {/* Main Devices & Individual Appliances Tables */}
      <div className="two-col-layout equal">
        <section className="panel-card" aria-label="Main device cumulative meters">
          <div className="panel-card-header">
            <div>
              <h2 className="panel-card-title">
                Main Device Meters (Cumulative kWh)
              </h2>
              <p className="panel-card-subtitle">
                Synchronized from DeviceLiveState
              </p>
            </div>
          </div>

          {deviceLiveStates.length === 0 ? (
            <div className="empty-state compact">
              No main device cumulative energy readings synchronized yet.
            </div>
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Device</th>
                    <th>Cumulative kWh</th>
                    <th>Generation</th>
                    <th>Last Sync</th>
                  </tr>
                </thead>
                <tbody>
                  {deviceLiveStates.map((state) => {
                    const dev = deviceById.get(state.device);
                    return (
                      <tr key={state.id}>
                        <td>
                          <div className="cell-primary">
                            {dev?.name || `Device #${state.device}`}
                          </div>
                          <div className="btn-row">
                            <span className="cell-mono">
                              {dev?.device_id || state.device}
                            </span>
                            {dev && (
                              <StatusBadge
                                label={dev.status.toUpperCase()}
                                tone={deviceStatusTone(dev.status)}
                              />
                            )}
                          </div>
                        </td>
                        <td>
                          <strong>{formatMetric(state.energy, 'kWh', 3)}</strong>
                        </td>
                        <td>
                          <span className="cell-mono">
                            {state.meter_generation}
                          </span>
                        </td>
                        <td>{formatDateTime(state.updated_at)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section
          className="panel-card"
          aria-label="Individual appliance cumulative meters"
        >
          <div className="panel-card-header">
            <div>
              <h2 className="panel-card-title">
                Individual Appliance Meters (Cumulative kWh)
              </h2>
              <p className="panel-card-subtitle">
                Synchronized from ChannelLiveState
              </p>
            </div>
          </div>

          {channelLiveStates.length === 0 ? (
            <div className="empty-state compact">
              No individual appliance cumulative readings synchronized yet.
            </div>
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Appliance / Channel</th>
                    <th>Cumulative kWh</th>
                    <th>Generation</th>
                    <th>Last Sync</th>
                  </tr>
                </thead>
                <tbody>
                  {channelLiveStates.map((state) => {
                    const ch = channelById.get(state.channel);
                    const app = applianceByChannelId.get(state.channel);
                    const dev = ch ? deviceById.get(ch.device) : undefined;
                    return (
                      <tr key={state.id}>
                        <td>
                          <div className="cell-primary">
                            {app?.name || ch?.name || `Channel #${state.channel}`}
                          </div>
                          <div className="cell-mono">
                            {dev?.device_id || '—'} · {ch?.channel_id || state.channel}
                          </div>
                        </td>
                        <td>
                          <strong>{formatMetric(state.energy, 'kWh', 3)}</strong>
                        </td>
                        <td>
                          <span className="cell-mono">
                            {state.meter_generation || 'generation_1'}
                          </span>
                        </td>
                        <td>{formatDateTime(state.updated_at)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
