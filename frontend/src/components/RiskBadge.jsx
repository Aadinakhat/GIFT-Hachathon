const LEVEL_CLASS = {
  CRITICAL: 'badge-critical',
  HIGH: 'badge-high',
  MEDIUM: 'badge-medium',
  LOW: 'badge-low',
}

export default function RiskBadge({ level }) {
  const normalized = String(level || 'LOW').toUpperCase()
  const cls = LEVEL_CLASS[normalized] || 'badge-low'
  return <span className={`risk-badge ${cls}`}>{normalized}</span>
}
