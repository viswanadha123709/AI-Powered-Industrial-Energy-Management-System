import { useCallback, useEffect, useMemo, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { ErrorBanner, LoadingState } from '../components/PageStateBanner';
import { StatusBadge } from '../components/StatusBadge';
import { extractApiErrors } from '../services/api';
import {
  fetchAlerts,
  fetchAppliances,
  fetchChannels,
  fetchDevices,
  fetchFaults,
  markAlertRead,
} from '../services/consumerService';
import type {
  AlertItem,
  Appliance,
  Device,
  DeviceChannel,
  FaultEvent,
} from '../types/consumer';
import { formatDateTime, formatMetric } from '../utils/formatters';

interface OutletContextValue {
  refreshUnreadCount?: () => Promise<void>;
}

function getConditionInfo(fault?: FaultEvent): {
  label: string;
  tone: 'success' | 'warning' | 'danger';
} {
  if (!fault) {
    return { label: 'WARNING', tone: 'warning' };
  }
  if (fault.status === 'resolved' || fault.status === 'false_alarm') {
    return { label: 'NORMAL', tone: 'success' };
  }
  if (
    fault.measured_value !== null &&
    fault.threshold_value !== null &&
    fault.measured_value >= fault.threshold_value
  ) {
    return { label: 'CRITICAL', tone: 'danger' };
  }
  return { label: 'WARNING', tone: 'warning' };
}

export function AlertsAndFaults() {
  const outletContext = useOutletContext<OutletContextValue | null>();

  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [faults, setFaults] = useState<FaultEvent[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const [channels, setChannels] = useState<DeviceChannel[]>([]);
  const [appliances, setAppliances] = useState<Appliance[]>([]);

  const [filterMode, setFilterMode] = useState<'all' | 'unread'>('all');
  const [isLoading, setIsLoading] = useState(true);
  const [errors, setErrors] = useState<string[]>([]);
  const [markingId, setMarkingId] = useState<number | null>(null);
  const [confirmMarkAllOpen, setConfirmMarkAllOpen] = useState(false);
  const [isMarkingAll, setIsMarkingAll] = useState(false);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    const results = await Promise.allSettled([
      fetchAlerts(),
      fetchFaults(),
      fetchDevices(),
      fetchChannels(),
      fetchAppliances(),
    ]);
    const labels = ['Alerts', 'Faults', 'Devices', 'Channels', 'Appliances'];
    const nextErrors: string[] = [];

    if (results[0].status === 'fulfilled') setAlerts(results[0].value);
    if (results[1].status === 'fulfilled') setFaults(results[1].value);
    if (results[2].status === 'fulfilled') setDevices(results[2].value);
    if (results[3].status === 'fulfilled') setChannels(results[3].value);
    if (results[4].status === 'fulfilled') setAppliances(results[4].value);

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

  const faultById = useMemo(
    () => new Map(faults.map((f) => [f.id, f])),
    [faults]
  );
  const channelById = useMemo(
    () => new Map(channels.map((c) => [c.id, c])),
    [channels]
  );
  const deviceById = useMemo(
    () => new Map(devices.map((d) => [d.id, d])),
    [devices]
  );
  const applianceByChannelId = useMemo(
    () => new Map(appliances.map((a) => [a.channel, a])),
    [appliances]
  );

  const sortedAlerts = useMemo(
    () =>
      [...alerts].sort(
        (a, b) =>
          new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
      ),
    [alerts]
  );

  const visibleAlerts = useMemo(() => {
    if (filterMode === 'unread') {
      return sortedAlerts.filter((a) => !a.is_read);
    }
    return sortedAlerts;
  }, [sortedAlerts, filterMode]);

  const unreadAlerts = useMemo(
    () => alerts.filter((a) => !a.is_read),
    [alerts]
  );

  const sortedFaults = useMemo(
    () =>
      [...faults].sort(
        (a, b) =>
          new Date(b.detected_at).getTime() - new Date(a.detected_at).getTime()
      ),
    [faults]
  );

  const handleMarkRead = async (alert: AlertItem) => {
    setMarkingId(alert.id);
    try {
      const updated = await markAlertRead(alert.id, true);
      setAlerts((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item))
      );
      if (outletContext?.refreshUnreadCount) {
        await outletContext.refreshUnreadCount();
      }
    } catch (error) {
      setErrors(extractApiErrors(error));
    } finally {
      setMarkingId(null);
    }
  };

  const handleMarkAllRead = async () => {
    if (unreadAlerts.length === 0) {
      setConfirmMarkAllOpen(false);
      return;
    }

    setIsMarkingAll(true);
    try {
      const updatedList = await Promise.all(
        unreadAlerts.map((alert) => markAlertRead(alert.id, true))
      );
      const updatedById = new Map(updatedList.map((u) => [u.id, u]));
      setAlerts((prev) => prev.map((a) => updatedById.get(a.id) ?? a));

      if (outletContext?.refreshUnreadCount) {
        await outletContext.refreshUnreadCount();
      }
      setConfirmMarkAllOpen(false);
    } catch (error) {
      setErrors(extractApiErrors(error));
      setConfirmMarkAllOpen(false);
    } finally {
      setIsMarkingAll(false);
    }
  };

  if (isLoading) {
    return <LoadingState message="Loading alerts and fault events..." />;
  }

  return (
    <div className="page-stack">
      <div className="page-actions-bar">
        <p className="page-lead">
          Review fault events, measured vs. threshold values, and alert read
          statuses.
        </p>

        <div className="btn-row">
          <div className="segmented-control" role="group" aria-label="Alert filter">
            <button
              type="button"
              className={`seg-btn ${filterMode === 'all' ? 'active' : ''}`}
              onClick={() => setFilterMode('all')}
            >
              All ({alerts.length})
            </button>
            <button
              type="button"
              className={`seg-btn ${filterMode === 'unread' ? 'active' : ''}`}
              onClick={() => setFilterMode('unread')}
            >
              Unread ({unreadAlerts.length})
            </button>
          </div>

          {unreadAlerts.length > 0 && (
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => setConfirmMarkAllOpen(true)}
            >
              Mark All Read
            </button>
          )}

          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => void loadData()}
          >
            Refresh
          </button>
        </div>
      </div>

      <ErrorBanner errors={errors} title="Unable to load some alert/fault data" />

      {/* Customer Alerts Table */}
      <section className="panel-card" aria-label="Customer alerts">
        <div className="panel-card-header">
          <div>
            <h2 className="panel-card-title">Customer Alerts</h2>
            <p className="panel-card-subtitle">
              Notifications generated from detected fault events.
            </p>
          </div>
        </div>

        {visibleAlerts.length === 0 ? (
          <div className="empty-state compact">
            {filterMode === 'unread'
              ? 'No unread alerts.'
              : 'No alerts recorded yet.'}
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Condition</th>
                  <th>Fault Type &amp; Description</th>
                  <th>Affected Appliance</th>
                  <th>Measured vs Threshold</th>
                  <th>Detected At</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {visibleAlerts.map((alert) => {
                  const fault = faultById.get(alert.fault);
                  const channel =
                    fault?.channel !== null && fault?.channel !== undefined
                      ? channelById.get(fault.channel)
                      : undefined;
                  const device = channel
                    ? deviceById.get(channel.device)
                    : undefined;
                  const appliance = channel
                    ? applianceByChannelId.get(channel.id)
                    : undefined;
                  const condition = getConditionInfo(fault);

                  return (
                    <tr
                      key={alert.id}
                      className={alert.is_read ? '' : 'row-unread'}
                    >
                      <td>
                        <StatusBadge
                          label={condition.label}
                          tone={condition.tone}
                        />
                      </td>
                      <td>
                        <div className="cell-primary">
                          {fault?.fault_type || `Fault #${alert.fault}`}
                        </div>
                        <div className="cell-secondary">
                          {fault?.description || alert.message}
                        </div>
                      </td>
                      <td>
                        <div className="cell-primary">
                          {appliance?.name || channel?.name || 'Unlinked Channel'}
                        </div>
                        <div className="cell-mono">
                          {device?.device_id || '—'}
                          {channel ? ` / ${channel.channel_id}` : ''}
                        </div>
                      </td>
                      <td>
                        <div className="cell-primary">
                          Measured: {formatMetric(fault?.measured_value)}
                        </div>
                        <div className="cell-secondary">
                          Threshold: {formatMetric(fault?.threshold_value)}
                        </div>
                      </td>
                      <td>
                        {formatDateTime(fault?.detected_at || alert.created_at)}
                      </td>
                      <td>
                        <StatusBadge
                          label={alert.is_read ? 'READ' : 'UNREAD'}
                          tone={alert.is_read ? 'neutral' : 'info'}
                        />
                      </td>
                      <td>
                        {alert.is_read ? (
                          <span className="cell-secondary">Acknowledged</span>
                        ) : (
                          <button
                            type="button"
                            className="btn btn-secondary btn-xs"
                            disabled={markingId === alert.id}
                            onClick={() => void handleMarkRead(alert)}
                          >
                            {markingId === alert.id
                              ? 'Updating...'
                              : 'Mark as Read'}
                          </button>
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

      {/* Fault Events Table */}
      <section className="panel-card" aria-label="Fault events history">
        <div className="panel-card-header">
          <div>
            <h2 className="panel-card-title">
              Fault Events Log ({sortedFaults.length})
            </h2>
            <p className="panel-card-subtitle">
              All fault records reported by the backend FaultEvent endpoint.
            </p>
          </div>
        </div>

        {sortedFaults.length === 0 ? (
          <div className="empty-state compact">
            No fault events detected yet.
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Condition</th>
                  <th>Fault Type</th>
                  <th>Description</th>
                  <th>Affected Appliance</th>
                  <th>Measured</th>
                  <th>Threshold</th>
                  <th>Fault Status</th>
                  <th>Detected At</th>
                </tr>
              </thead>
              <tbody>
                {sortedFaults.map((fault) => {
                  const channel =
                    fault.channel !== null
                      ? channelById.get(fault.channel)
                      : undefined;
                  const appliance = channel
                    ? applianceByChannelId.get(channel.id)
                    : undefined;
                  const condition = getConditionInfo(fault);

                  return (
                    <tr key={fault.id}>
                      <td>
                        <StatusBadge
                          label={condition.label}
                          tone={condition.tone}
                        />
                      </td>
                      <td className="cell-primary">{fault.fault_type}</td>
                      <td className="cell-secondary">{fault.description}</td>
                      <td>
                        {appliance?.name || channel?.name || 'Unassigned'}
                      </td>
                      <td>{formatMetric(fault.measured_value)}</td>
                      <td>{formatMetric(fault.threshold_value)}</td>
                      <td>
                        <StatusBadge
                          label={fault.status.replace('_', ' ').toUpperCase()}
                          tone={
                            fault.status === 'open'
                              ? 'danger'
                              : fault.status === 'resolved'
                                ? 'success'
                                : 'neutral'
                          }
                        />
                      </td>
                      <td>{formatDateTime(fault.detected_at)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <ConfirmDialog
        open={confirmMarkAllOpen}
        title="Mark All Alerts as Read"
        message={`Mark all ${unreadAlerts.length} unread alert(s) as read?`}
        confirmLabel="Mark All Read"
        isConfirming={isMarkingAll}
        onConfirm={() => void handleMarkAllRead()}
        onCancel={() => setConfirmMarkAllOpen(false)}
      />
    </div>
  );
}
