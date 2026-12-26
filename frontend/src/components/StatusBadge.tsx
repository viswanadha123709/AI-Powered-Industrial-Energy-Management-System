interface StatusBadgeProps {
  label: string;
  tone?: 'neutral' | 'success' | 'warning' | 'danger' | 'info';
}

export function StatusBadge({ label, tone = 'neutral' }: StatusBadgeProps) {
  return <span className={`badge badge-${tone}`}>{label}</span>;
}

export function deviceStatusTone(
  status: string
): 'success' | 'neutral' | 'danger' {
  if (status === 'online') return 'success';
  if (status === 'revoked') return 'danger';
  return 'neutral';
}

export function powerStatusTone(
  status: string
): 'success' | 'neutral' | 'warning' {
  if (status === 'on') return 'success';
  if (status === 'off') return 'neutral';
  return 'warning';
}

export function riskStatusTone(
  risk: string
): 'success' | 'warning' | 'danger' {
  const lower = (risk || 'normal').toLowerCase();
  if (
    lower.includes('critical') ||
    lower.includes('emergency') ||
    lower.includes('fault') ||
    lower.includes('high')
  ) {
    return 'danger';
  }
  if (lower.includes('warn') || lower.includes('elevated')) {
    return 'warning';
  }
  return 'success';
}

export function commandStatusTone(
  status: string
): 'info' | 'success' | 'danger' | 'warning' {
  if (status === 'completed') return 'success';
  if (status === 'failed') return 'danger';
  if (status === 'expired') return 'warning';
  return 'info';
}

export function approvalStatusTone(
  status: string
): 'success' | 'warning' | 'danger' {
  if (status === 'approved') return 'success';
  if (status === 'rejected') return 'danger';
  return 'warning';
}

export function supplyStatusTone(
  enabled: boolean
): 'success' | 'danger' {
  return enabled ? 'success' : 'danger';
}
