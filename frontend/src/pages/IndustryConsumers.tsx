import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ErrorBanner, LoadingState } from '../components/PageStateBanner';
import {
  StatusBadge,
  approvalStatusTone,
  deviceStatusTone,
  supplyStatusTone,
} from '../components/StatusBadge';
import { extractApiErrors } from '../services/api';
import { fetchIndustryConsumers } from '../services/industryService';
import type { IndustryConsumerSummary } from '../types/industry';
import { formatDateTime, formatMetric } from '../utils/formatters';

export function IndustryConsumers() {
  const [consumers, setConsumers] = useState<IndustryConsumerSummary[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [errors, setErrors] = useState<string[]>([]);

  const loadConsumers = useCallback(async () => {
    setIsLoading(true);
    setErrors([]);
    try {
      const data = await fetchIndustryConsumers();
      setConsumers(data);
    } catch (error) {
      setErrors(extractApiErrors(error));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadConsumers();
  }, [loadConsumers]);

  if (isLoading) {
    return <LoadingState message="Loading registered consumers..." />;
  }

  return (
    <div className="page-stack">
      <div className="page-actions-bar">
        <p className="page-lead">
          All consumers registered under the single central IEMS Industry, along
          with their devices and energy consumption.
        </p>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => void loadConsumers()}
        >
          Refresh Consumers
        </button>
      </div>

      <ErrorBanner errors={errors} />

      <section className="panel-card" aria-label="Registered Consumers">
        <div className="panel-card-header">
          <div>
            <h2 className="panel-card-title">
              Registered Consumers ({consumers.length})
            </h2>
            <p className="panel-card-subtitle">
              Click any device below to open its full device &amp; consumer
              monitoring layout.
            </p>
          </div>
        </div>

        {consumers.length === 0 ? (
          <div className="empty-state compact">
            No consumers have registered yet.
          </div>
        ) : (
          <div className="table-responsive">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Consumer</th>
                  <th>Devices</th>
                  <th>Cumulative Energy (kWh)</th>
                  <th>Registered Devices</th>
                  <th>Joined</th>
                </tr>
              </thead>
              <tbody>
                {consumers.map((consumer) => (
                  <tr key={consumer.id}>
                    <td>
                      <div className="cell-primary">{consumer.name}</div>
                      <div className="cell-secondary">{consumer.email}</div>
                      <div className="cell-secondary">Age: {consumer.age}</div>
                    </td>
                    <td>
                      <div className="cell-primary">
                        {consumer.device_count} total
                      </div>
                      <div className="cell-secondary">
                        {consumer.online_device_count} online ·{' '}
                        {consumer.approved_device_count} approved
                      </div>
                    </td>
                    <td>
                      <div className="cell-primary">
                        Main Meter:{' '}
                        {consumer.main_device_energy_kwh !== null
                          ? formatMetric(consumer.main_device_energy_kwh, 'kWh', 3)
                          : '—'}
                      </div>
                      <div className="cell-secondary">
                        Channels:{' '}
                        {consumer.channel_energy_kwh !== null
                          ? formatMetric(consumer.channel_energy_kwh, 'kWh', 3)
                          : '—'}
                      </div>
                    </td>
                    <td>
                      {consumer.devices.length === 0 ? (
                        <span className="cell-secondary">No devices</span>
                      ) : (
                        <div className="stack-xs">
                          {consumer.devices.map((dev) => (
                            <div key={dev.id} className="consumer-device-row">
                              <Link
                                to={`/industry/devices/${dev.id}`}
                                className="text-link"
                              >
                                {dev.name} ({dev.device_id})
                              </Link>
                              <div className="btn-row">
                                <StatusBadge
                                  label={dev.status.toUpperCase()}
                                  tone={deviceStatusTone(dev.status)}
                                />
                                <StatusBadge
                                  label={dev.approval_status.toUpperCase()}
                                  tone={approvalStatusTone(dev.approval_status)}
                                />
                                <StatusBadge
                                  label={dev.supply_enabled ? 'ENABLED' : 'DISABLED'}
                                  tone={supplyStatusTone(dev.supply_enabled)}
                                />
                              </div>
                            </div>
                          ))}
                        </div>
                      )}
                    </td>
                    <td>{formatDateTime(consumer.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
