export function formatCurrency(value, compact = false) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '$0';
  const num = Number(value);
  if (compact && Math.abs(num) >= 1_000_000) {
    return `$${(num / 1_000_000).toFixed(2)}M`;
  }
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: Math.abs(num) >= 1000 ? 0 : 2,
  }).format(num);
}

export function formatPct(value, showPlus = false) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '0.00%';
  const num = Number(value);
  const prefix = showPlus && num > 0 ? '+' : '';
  return `${prefix}${num.toFixed(2)}%`;
}

export function formatTimestamp(ts) {
  if (!ts) return '—';
  try {
    return new Date(ts).toLocaleString();
  } catch {
    return String(ts);
  }
}

export const RISK_BADGE_STYLES = {
  conservative: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
  moderate: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  aggressive: 'bg-violet-500/15 text-violet-300 border-violet-500/30',
};
