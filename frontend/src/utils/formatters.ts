const MONTH_NAMES = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
];

export function formatDateTime(value: string | null | undefined): string {
  if (!value) {
    return 'Never';
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

export function formatDate(value: string | null | undefined): string {
  if (!value) {
    return '—';
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return date.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

export function formatMonthYear(month: number, year: number): string {
  const label = MONTH_NAMES[month - 1] ?? `M${month}`;
  return `${label} ${year}`;
}

export function formatMetric(
  value: number | null | undefined,
  unit = '',
  decimals = 2
): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '—';
  }
  const formatted = Number.isInteger(value) ? String(value) : value.toFixed(decimals);
  return unit ? `${formatted} ${unit}` : formatted;
}

export function getLocalIsoDate(date = new Date()): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

export function normalizeRiskLevel(risk: string | null | undefined): 'normal' | 'warning' | 'critical' {
  const lower = (risk || 'normal').toLowerCase();
  if (lower.includes('critical') || lower.includes('emergency') || lower.includes('high') || lower.includes('fault')) {
    return 'critical';
  }
  if (lower.includes('warn') || lower.includes('elevated')) {
    return 'warning';
  }
  return 'normal';
}
