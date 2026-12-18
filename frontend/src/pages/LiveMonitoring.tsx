import { useCallback, useEffect, useMemo, useState } from 'react';
import { ErrorBanner, LoadingState } from '../components/PageStateBanner';
import {
  StatusBadge,
  deviceStatusTone,
  powerStatusTone,
  riskStatusTone,
} from '../components/StatusBadge';
import { extractApiErrors } from '../services/api';
import {
  fetchAppliances,
  fetchChannels,
  fetchDevices,
  fetchLiveStates,
  fetchSensorReadings,
} from '../services/consumerService';
import type {
  Appliance,
  ChannelLiveState,
  Device,
  DeviceChannel,
  SensorReading,
} from '../types/consumer';
import { formatDateTime, formatMetric } from '../utils/formatters';

export function LiveMonitoring() {
  const [devices, setDevices] = useState<Device[]>([]);
  const [channels, setChannels] = useState<DeviceChannel[]>([]);
  const [appliances, setAppliances] = useState<Appliance[]>([]);
  const [liveStates, setLiveStates] = useState<ChannelLiveState[]>([]);
  const [readings, setReadings] = useState<SensorReading[]>([]);

  const [selectedDeviceFilter, setSelectedDeviceFilter] = useState<string>('all');
  const [pollIntervalMs, setPollIntervalMs] = useState<number>(10000);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);

  const loadData = useCallback(async (silent = false) => {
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
      fetchSensorReadings(),
    ]);

    const labels = [
      'Devices',
      'Channels',
      'Appliances',
      'Live States',
      'Sensor Readings',
    ];
    const nextErrors: string[] = [];

    if (results[0].status === 'fulfilled') setDevices(results[0].value);
    if (results[1].status === 'fulfilled') setChannels(results[1].value);
    if (results[2].status === 'fulfilled') setAppliances(results[2].value);
    if (results[3].status === 'fulfilled') setLiveStates(results[3].value);
    if (results[4].status === 'fulfilled') setReadings(results[4].value);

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
    void loadData(false);
  }, [loadData]);

  useEffect(() => {
    if (pollIntervalMs <= 0) {
      return;
    }
    const timer = window.setInterval(() => {
      void loadData(true);
    }, pollIntervalMs);

    return () => window.clearInterval(timer);
  }, [pollIntervalMs, loadData]);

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

  const filteredLiveStates = useMemo(() => {
    if (selectedDeviceFilter === 'all') {
      return liveStates;
    }
    const targetDeviceId = Number(selectedDeviceFilter);
    return liveStates.filter((state) => {
      const ch = channelById.get(state.channel);
      return ch?.device === targetDeviceId;
    });
  }, [liveStates, selectedDeviceFilter, channelById]);

  const recentReadings = useMemo(() => {
    const filtered =
      selectedDeviceFilter === 'all'
        ? readings
        : readings.filter((r) => {
            const ch = channelById.get(r.channel);
            return ch?.device === Number(selectedDeviceFilter);
          });

    return [...filtered]
      .sort(
        (a, b) =>
          new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()
      )
      .slice(0, 25);
  }, [readings, selectedDeviceFilter, channelById]);

  if (isLoading) {
    return <LoadingState message="Loading live telemetry..." />;
  }

  return (
    <div className="page-stack">
      <div className="page-actions-bar">
        <p className="page-lead">
          Real-time channel states and recent sensor readings from your ESP32
          hardware.
        </p>

        <div className="btn-row">
          <select
            className="form-select"
            aria-label="Filter by device"
            value={selectedDeviceFilter}
            onChange={(e) => setSelectedDeviceFilter(e.target.value)}
          >
            <option value="all">All Devices</option>
            {devices.map((device) => (
              <option key={device.id} value={String(device.id)}>
                {device.name} ({device.device_id})
              </option>
            ))}
          </select>

          <select
            className="form-select"
            aria-label="Auto refresh interval"
            value={String(pollIntervalMs)}
            onChange={(e) => setPollIntervalMs(Number(e.target.value))}
          >
            <option value="5000">Auto-refresh: 5s</option>
            <option value="10000">Auto-refresh: 10s</option>
            <option value="0">Auto-refresh: Off</option>
          </select>

          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => void loadData(true)}
            disabled={isRefreshing}
          >
            {isRefreshing ? 'Refreshing...' : 'Refresh'}
          </button>
        </div>
      </div>

      <ErrorBanner errors={errors} title="Unable to fetch some telemetry data" />

      {filteredLiveStates.length === 0 ? (
        <div className="panel-card">
          <div className="empty-state">
            No live channel states available yet. Ensure an ESP32 device is
            registered, has active channels, and has posted readings to{' '}
            <code>/api/consumer/hardware/readings/</code>.
          </div>
        </div>
      ) : (
        <div className="live-cards-grid">
          {filteredLiveStates.map((state) => {
            const channel = channelById.get(state.channel);
            const device = channel ? deviceById.get(channel.device) : undefined;
            const appliance = applianceByChannelId.get(state.channel);

            return (
              <article key={state.id} className="panel-card">
                <div className="panel-card-header">
                  <div>
                    <h2 className="panel-card-title">
                      {appliance?.name || channel?.name || `Channel #${state.channel}`}
                    </h2>
                    <p className="panel-card-subtitle">
                      {device
                        ? `${device.name} (${device.device_id})`
                        : 'Unknown Device'}{' '}
                      · Channel {channel?.channel_id || state.channel}
                    </p>
                  </div>
                  <div className="btn-row">
                    {device && (
                      <StatusBadge
                        label={device.status.toUpperCase()}
                        tone={deviceStatusTone(device.status)}
                      />
                    )}
                    <StatusBadge
                      label={state.risk_status.toUpperCase()}
                      tone={riskStatusTone(state.risk_status)}
                    />
                  </div>
                </div>

                <div className="telemetry-grid compact">
                  <div className="telemetry-tile">
                    <span className="telemetry-label">Voltage</span>
                    <strong className="telemetry-value">
                      {formatMetric(state.voltage, 'V')}
                    </strong>
                  </div>
                  <div className="telemetry-tile">
                    <span className="telemetry-label">Current</span>
                    <strong className="telemetry-value">
                      {formatMetric(state.current, 'A')}
                    </strong>
                  </div>
                  <div className="telemetry-tile">
                    <span className="telemetry-label">Power</span>
                    <strong className="telemetry-value">
                      {formatMetric(state.power, 'W')}
                    </strong>
                  </div>
                  <div className="telemetry-tile">
                    <span className="telemetry-label">Temp</span>
                    <strong className="telemetry-value">
                      {formatMetric(state.temperature, '°C', 1)}
                    </strong>
                  </div>
                  <div className="telemetry-tile">
                    <span className="telemetry-label">Energy</span>
                    <strong className="telemetry-value">
                      {formatMetric(state.energy, 'kWh', 3)}
                    </strong>
                  </div>
                  <div className="telemetry-tile">
                    <span className="telemetry-label">Frequency</span>
                    <strong className="telemetry-value">
                      {formatMetric(state.frequency, 'Hz')}
                    </strong>
                  </div>
                  <div className="telemetry-tile">
                    <span className="telemetry-label">Power Factor</span>
                    <strong className="telemetry-value">
                      {formatMetric(state.power_factor, '')}
                    </strong>
                  </div>
                  <div className="telemetry-tile">
                    <span className="telemetry-label">Appliance State</span>
                    <div>
                      <StatusBadge
                        label={(appliance?.power_status || 'unknown').toUpperCase()}
                        tone={powerStatusTone(appliance?.power_status || 'unknown')}
                      />
                    </div>
                  </div>
                </div>

                <div className="card-footer-meta">
                  <span>Updated: {formatDateTime(state.updated_at)}</span>
                  <span>
                    Device Last Seen:{' '}
                    {formatDateTime(device?.last_seen_at)}
                  </span>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* Recent Sensor Readings Log */}
      <section className="panel-card" aria-label="Recent sensor readings">
        <div className="panel-card-header">
          <div>
            <h2 className="panel-card-title">Recent Sensor Readings</h2>
            <p className="panel-card-subtitle">
              Latest 25 historical sensor records returned by the backend.
            </p>
          </div>
        </div>

        {recentReadings.length === 0 ? (
          <div className="empty-state compact">
            No sensor readings logged yet.
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Timestamp</th>
                  <th>Channel</th>
                  <th>Voltage</th>
                  <th>Current</th>
                  <th>Power</th>
                  <th>Energy</th>
                  <th>Temp</th>
                  <th>Freq</th>
                  <th>PF</th>
                </tr>
              </thead>
              <tbody>
                {recentReadings.map((row) => {
                  const ch = channelById.get(row.channel);
                  return (
                    <tr key={row.id}>
                      <td>{formatDateTime(row.timestamp)}</td>
                      <td>
                        <div className="cell-primary">
                          {ch?.name || `Channel #${row.channel}`}
                        </div>
                        <div className="cell-mono">{ch?.channel_id || '—'}</div>
                      </td>
                      <td>{formatMetric(row.voltage, 'V')}</td>
                      <td>{formatMetric(row.current, 'A')}</td>
                      <td>{formatMetric(row.power, 'W')}</td>
                      <td>{formatMetric(row.energy, 'kWh', 3)}</td>
                      <td>{formatMetric(row.temperature, '°C', 1)}</td>
                      <td>{formatMetric(row.frequency, 'Hz')}</td>
                      <td>{formatMetric(row.power_factor, '')}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
