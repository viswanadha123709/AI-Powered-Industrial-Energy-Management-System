import { useState } from 'react';

export interface EnergyChartPoint {
  label: string;
  value: number;
  sublabel?: string;
}

interface EnergyChartProps {
  title: string;
  subtitle?: string;
  unit?: string;
  data: EnergyChartPoint[];
  emptyMessage?: string;
}

export function EnergyChart({
  title,
  subtitle,
  unit = 'kWh',
  data,
  emptyMessage = 'No energy data available yet.',
}: EnergyChartProps) {
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);

  const maxValue = data.reduce((max, item) => Math.max(max, item.value), 0);
  const chartHeight = 220;
  const chartWidth = Math.max(520, data.length * 56);
  const padTop = 24;
  const padBottom = 42;
  const padLeft = 48;
  const padRight = 16;
  const plotHeight = chartHeight - padTop - padBottom;
  const plotWidth = chartWidth - padLeft - padRight;
  const safeMax = maxValue > 0 ? maxValue * 1.15 : 1;

  const gridTicks = [0, 0.25, 0.5, 0.75, 1];

  return (
    <div className="panel-card">
      <div className="panel-card-header">
        <div>
          <h3 className="panel-card-title">{title}</h3>
          {subtitle && <p className="panel-card-subtitle">{subtitle}</p>}
        </div>
        {hoveredIndex !== null && data[hoveredIndex] && (
          <div className="chart-readout">
            <span>{data[hoveredIndex].label}:</span>{' '}
            <strong>
              {data[hoveredIndex].value.toFixed(2)} {unit}
            </strong>
          </div>
        )}
      </div>

      {data.length === 0 ? (
        <div className="empty-state compact">{emptyMessage}</div>
      ) : (
        <div className="chart-scroll">
          <svg
            viewBox={`0 0 ${chartWidth} ${chartHeight}`}
            className="energy-chart-svg"
            role="img"
            aria-label={title}
          >
            {gridTicks.map((ratio) => {
              const y = padTop + plotHeight * (1 - ratio);
              const tickVal = (safeMax * ratio).toFixed(safeMax >= 10 ? 1 : 2);
              return (
                <g key={ratio}>
                  <line
                    x1={padLeft}
                    y1={y}
                    x2={chartWidth - padRight}
                    y2={y}
                    stroke="#e2e8f0"
                    strokeDasharray={ratio === 0 ? undefined : '4 4'}
                  />
                  <text
                    x={padLeft - 8}
                    y={y + 4}
                    textAnchor="end"
                    fontSize="11"
                    fill="#64748b"
                  >
                    {tickVal}
                  </text>
                </g>
              );
            })}

            {data.map((point, index) => {
              const slotWidth = plotWidth / data.length;
              const barWidth = Math.min(34, Math.max(14, slotWidth * 0.56));
              const barX = padLeft + index * slotWidth + (slotWidth - barWidth) / 2;
              const barHeight = Math.max(
                2,
                (Math.max(0, point.value) / safeMax) * plotHeight
              );
              const barY = padTop + plotHeight - barHeight;
              const isHovered = hoveredIndex === index;

              return (
                <g
                  key={`${point.label}-${index}`}
                  onMouseEnter={() => setHoveredIndex(index)}
                  onMouseLeave={() => setHoveredIndex(null)}
                  style={{ cursor: 'pointer' }}
                >
                  <rect
                    x={barX}
                    y={barY}
                    width={barWidth}
                    height={barHeight}
                    rx="4"
                    fill={isHovered ? '#1d4ed8' : '#2563eb'}
                  />
                  {isHovered && (
                    <text
                      x={barX + barWidth / 2}
                      y={Math.max(14, barY - 6)}
                      textAnchor="middle"
                      fontSize="11"
                      fontWeight="600"
                      fill="#0f172a"
                    >
                      {point.value.toFixed(2)}
                    </text>
                  )}
                  <text
                    x={barX + barWidth / 2}
                    y={chartHeight - 16}
                    textAnchor="middle"
                    fontSize="11"
                    fill="#475569"
                  >
                    {point.label}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      )}
    </div>
  );
}
