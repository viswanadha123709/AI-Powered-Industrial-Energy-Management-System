import { useCallback, useEffect, useMemo, useState } from 'react';
import { EnergyChart } from '../components/EnergyChart';
import { ErrorBanner, LoadingState } from '../components/PageStateBanner';
import { extractApiErrors } from '../services/api';
import {
  fetchDailyEnergySummaries,
  fetchMonthlyEnergySummaries,
} from '../services/consumerService';
import type {
  DailyEnergySummary,
  MonthlyEnergySummary,
} from '../types/consumer';
import {
  formatDate,
  formatDateTime,
  formatMetric,
  formatMonthYear,
} from '../utils/formatters';

function compareValues(current: number, previous: number): string {
  const diff = current - previous;
  const sign = diff >= 0 ? '+' : '';
  if (previous === 0) {
    return `${sign}${diff.toFixed(2)} kWh vs previous`;
  }
  const pct = (diff / previous) * 100;
  return `${sign}${diff.toFixed(2)} kWh (${sign}${pct.toFixed(1)}%) vs previous`;
}

export function EnergyAnalytics() {
  const [dailySummaries, setDailySummaries] = useState<DailyEnergySummary[]>([]);
  const [monthlySummaries, setMonthlySummaries] = useState<
    MonthlyEnergySummary[]
  >([]);
  const [isLoading, setIsLoading] = useState(true);
  const [errors, setErrors] = useState<string[]>([]);

  const loadAnalytics = useCallback(async () => {
    setIsLoading(true);
    const results = await Promise.allSettled([
      fetchDailyEnergySummaries(),
      fetchMonthlyEnergySummaries(),
    ]);

    const nextErrors: string[] = [];
    if (results[0].status === 'fulfilled') {
      setDailySummaries(results[0].value);
    } else {
      nextErrors.push(`Daily Energy: ${extractApiErrors(results[0].reason)[0]}`);
    }

    if (results[1].status === 'fulfilled') {
      setMonthlySummaries(results[1].value);
    } else {
      nextErrors.push(
        `Monthly Energy: ${extractApiErrors(results[1].reason)[0]}`
      );
    }

    setErrors(nextErrors);
    setIsLoading(false);
  }, []);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  const sortedDailyAsc = useMemo(
    () =>
      [...dailySummaries].sort((a, b) => a.date.localeCompare(b.date)),
    [dailySummaries]
  );

  const sortedDailyDesc = useMemo(
    () => [...sortedDailyAsc].reverse(),
    [sortedDailyAsc]
  );

  const sortedMonthlyAsc = useMemo(
    () =>
      [...monthlySummaries].sort((a, b) =>
        a.year !== b.year ? a.year - b.year : a.month - b.month
      ),
    [monthlySummaries]
  );

  const sortedMonthlyDesc = useMemo(
    () => [...sortedMonthlyAsc].reverse(),
    [sortedMonthlyAsc]
  );

  const dailyChartData = useMemo(
    () =>
      sortedDailyAsc.slice(-14).map((entry) => ({
        label: entry.date.slice(5),
        value: entry.total_energy,
      })),
    [sortedDailyAsc]
  );

  const monthlyChartData = useMemo(
    () =>
      sortedMonthlyAsc.slice(-12).map((entry) => ({
        label: formatMonthYear(entry.month, entry.year),
        value: entry.total_energy,
      })),
    [sortedMonthlyAsc]
  );

  const latestDay = sortedDailyDesc[0] ?? null;
  const previousDay = sortedDailyDesc[1] ?? null;
  const latestMonth = sortedMonthlyDesc[0] ?? null;
  const previousMonth = sortedMonthlyDesc[1] ?? null;

  if (isLoading) {
    return <LoadingState message="Loading energy analytics..." />;
  }

  return (
    <div className="page-stack">
      <div className="page-actions-bar">
        <p className="page-lead">
          Daily and monthly electricity consumption summaries returned from your
          account records.
        </p>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => void loadAnalytics()}
        >
          Refresh Analytics
        </button>
      </div>

      <ErrorBanner errors={errors} title="Unable to load some analytics endpoints" />

      {/* Comparison & Bill Cards */}
      <section className="stats-grid analytics-stats" aria-label="Energy comparisons">
        <article className="stat-card">
          <span className="stat-label">Latest Recorded Day</span>
          <strong className="stat-value">
            {latestDay ? formatMetric(latestDay.total_energy, 'kWh') : 'No Data'}
          </strong>
          <span className="stat-sub">
            {latestDay
              ? previousDay
                ? `${formatDate(latestDay.date)} · ${compareValues(
                    latestDay.total_energy,
                    previousDay.total_energy
                  )}`
                : `Recorded on ${formatDate(latestDay.date)}`
              : 'No daily energy data available yet'}
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">Latest Recorded Month</span>
          <strong className="stat-value">
            {latestMonth
              ? formatMetric(latestMonth.total_energy, 'kWh')
              : 'No Data'}
          </strong>
          <span className="stat-sub">
            {latestMonth
              ? previousMonth
                ? `${formatMonthYear(
                    latestMonth.month,
                    latestMonth.year
                  )} · ${compareValues(
                    latestMonth.total_energy,
                    previousMonth.total_energy
                  )}`
                : `${formatMonthYear(latestMonth.month, latestMonth.year)}`
              : 'No monthly energy data available yet'}
          </span>
        </article>

        <article className="stat-card">
          <span className="stat-label">Estimated Electricity Bill</span>
          <strong className="stat-value">Not Available</strong>
          <span className="stat-sub">
            Backend tariff / bill estimation API is not yet implemented
          </span>
        </article>
      </section>

      {/* Charts */}
      <div className="charts-grid">
        <EnergyChart
          title="Daily Energy Consumption"
          subtitle="Last 14 recorded days (kWh)"
          unit="kWh"
          data={dailyChartData}
          emptyMessage="No energy data available yet."
        />

        <EnergyChart
          title="Monthly Energy Consumption"
          subtitle="Last 12 recorded months (kWh)"
          unit="kWh"
          data={monthlyChartData}
          emptyMessage="No energy data available yet."
        />
      </div>

      {/* Historical Tables */}
      <div className="two-col-layout equal">
        <section className="panel-card" aria-label="Daily energy history">
          <div className="panel-card-header">
            <div>
              <h2 className="panel-card-title">Daily Consumption History</h2>
              <p className="panel-card-subtitle">
                Records from DailyEnergySummary
              </p>
            </div>
          </div>

          {sortedDailyDesc.length === 0 ? (
            <div className="empty-state compact">
              No daily energy data available yet.
            </div>
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Total Energy</th>
                    <th>Last Updated</th>
                  </tr>
                </thead>
                <tbody>
                  {sortedDailyDesc.map((row) => (
                    <tr key={row.id}>
                      <td>{formatDate(row.date)}</td>
                      <td>
                        <strong>{formatMetric(row.total_energy, 'kWh')}</strong>
                      </td>
                      <td>{formatDateTime(row.updated_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="panel-card" aria-label="Monthly energy history">
          <div className="panel-card-header">
            <div>
              <h2 className="panel-card-title">Monthly Consumption History</h2>
              <p className="panel-card-subtitle">
                Records from MonthlyEnergySummary
              </p>
            </div>
          </div>

          {sortedMonthlyDesc.length === 0 ? (
            <div className="empty-state compact">
              No monthly energy data available yet.
            </div>
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Month / Year</th>
                    <th>Total Energy</th>
                    <th>Last Updated</th>
                  </tr>
                </thead>
                <tbody>
                  {sortedMonthlyDesc.map((row) => (
                    <tr key={row.id}>
                      <td>{formatMonthYear(row.month, row.year)}</td>
                      <td>
                        <strong>{formatMetric(row.total_energy, 'kWh')}</strong>
                      </td>
                      <td>{formatDateTime(row.updated_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
