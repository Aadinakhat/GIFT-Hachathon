import CornerMarks from './CornerMarks.jsx'
import RiskBadge from './RiskBadge.jsx'

const RISK_ORDER = [
  { level: 'CRITICAL', barClass: 'bar-critical' },
  { level: 'HIGH', barClass: 'bar-high' },
  { level: 'MEDIUM', barClass: 'bar-medium' },
  { level: 'LOW', barClass: 'bar-low' },
]

function formatRuleName(name) {
  return String(name || '')
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase())
}

export default function OverviewSection({ data, onInspectAlert }) {
  const summary = data?.summary || null
  const ruleAlerts = data?.rule_alerts || []
  const graphAlerts = data?.graph_alerts || []
  const accountRisks = data?.account_risks || []
  const allAlerts = [...ruleAlerts, ...graphAlerts]

  const countsByLevel = RISK_ORDER.reduce((acc, item) => {
    acc[item.level] = 0
    return acc
  }, {})
  for (const row of accountRisks) {
    const key = String(row.risk_level || '').toUpperCase()
    if (key in countsByLevel) countsByLevel[key] += 1
  }
  const maxBar = Math.max(1, ...Object.values(countsByLevel))

  const kpis = summary
    ? [
        {
          label: 'TOTAL TRANSACTIONS',
          value: summary.total_transactions,
          sub: 'ROWS IN UPLOADED CSV',
        },
        {
          label: 'VALID TRANSACTIONS',
          value: summary.valid_transactions,
          sub: 'PASSED SCHEMA CHECKS',
        },
        {
          label: 'REJECTED ROWS',
          value: summary.rejected_transactions,
          sub: 'SEE 05. DATA QUALITY',
        },
        {
          label: 'TOTAL ALERTS',
          value: summary.total_alerts,
          sub: `${ruleAlerts.length} RULE / ${graphAlerts.length} GRAPH`,
        },
      ]
    : [
        { label: 'TOTAL TRANSACTIONS', value: '—', sub: 'AWAITING CSV' },
        { label: 'VALID TRANSACTIONS', value: '—', sub: 'AWAITING CSV' },
        { label: 'REJECTED ROWS', value: '—', sub: 'AWAITING CSV' },
        { label: 'TOTAL ALERTS', value: '—', sub: 'AWAITING CSV' },
      ]

  return (
    <section id="overview" className="light-section section-bordered reveal">
      <div className="section-container">
        <div className="section-header">
          <span className="section-num">02.</span>
          <div>
            <p className="section-eyebrow">OVERVIEW</p>
            <h2 className="section-title">Run summary and risk spread</h2>
          </div>
        </div>

        <div className="kpi-grid">
          {kpis.map((kpi) => (
            <div key={kpi.label} className="kpi-cell">
              <CornerMarks />
              <span className="kpi-label">{kpi.label}</span>
              <span className="kpi-value">{kpi.value}</span>
              <span className="kpi-sub">{kpi.sub}</span>
            </div>
          ))}
        </div>

        {!data ? (
          <div className="empty-state">
            Run an analysis in section 01 to load counts and risk distribution.
          </div>
        ) : (
          <div className="overview-lower">
            <div className="chart-panel">
              <CornerMarks />
              <div className="panel-top">
                <h3 className="panel-title">Accounts by risk level</h3>
                <span className="mono-label">
                  {accountRisks.length} FLAGGED
                </span>
              </div>

              {accountRisks.length === 0 ? (
                <p className="empty-inline">
                  No accounts were flagged in this dataset.
                </p>
              ) : (
                <div className="bar-list">
                  {RISK_ORDER.map(({ level, barClass }) => {
                    const count = countsByLevel[level]
                    const widthPct = (count / maxBar) * 100
                    return (
                      <div key={level} className="bar-row">
                        <div className="bar-meta">
                          <RiskBadge level={level} />
                          <span className="bar-count">{count}</span>
                        </div>
                        <div className="bar-track">
                          <div
                            className={`bar-fill ${barClass}`}
                            style={{ width: `${widthPct}%` }}
                          />
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}
            </div>

            <div className="alerts-list-panel">
              <div className="panel-top panel-top-bordered">
                <h3 className="panel-title">Triggered alerts</h3>
                <span className="mono-label">{allAlerts.length} TOTAL</span>
              </div>

              {allAlerts.length === 0 ? (
                <p className="empty-inline">
                  No suspicious rule or graph alerts triggered for this file.
                </p>
              ) : (
                <ul className="editorial-list">
                  {allAlerts.map((alert) => (
                    <li key={alert.alert_id}>
                      <button
                        type="button"
                        className="editorial-row"
                        onClick={() => onInspectAlert(alert)}
                      >
                        <div className="row-left">
                          <span className="mono-id">{alert.alert_id}</span>
                          <span className="row-name">
                            {formatRuleName(alert.rule_name)}
                          </span>
                          <span className="source-tag">
                            {String(alert.source || '').toUpperCase()}
                          </span>
                        </div>
                        <div className="row-right">
                          <RiskBadge level={alert.severity} />
                          <span className="row-meta">
                            {alert.involved_accounts.length} ACC
                          </span>
                          <span className="row-arrow" aria-hidden="true">
                            →
                          </span>
                        </div>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        )}
      </div>
    </section>
  )
}
