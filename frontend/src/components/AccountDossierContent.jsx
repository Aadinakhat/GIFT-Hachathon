import RiskBadge from './RiskBadge.jsx'

function formatKey(key) {
  return String(key).replace(/_/g, ' ')
}

function formatValue(value) {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (typeof value === 'number') return value.toLocaleString()
  if (typeof value === 'string') return value
  if (Array.isArray(value)) {
    return value.every((v) => typeof v !== 'object')
      ? value.join(', ')
      : `${value.length} items`
  }
  return Object.entries(value)
    .map(([k, v]) => `${formatKey(k)}: ${v}`)
    .join(' · ')
}

function getAlertHeadline(alert) {
  const ev = alert.evidence || {}
  const txs = Array.isArray(alert.transaction_ids) ? alert.transaction_ids : []
  const triggerTx = txs[0]

  if (alert.rule_name === 'RAPID_FUND_MOVEMENT' && ev.incoming_amount != null) {
    return `${triggerTx ? `Incoming ${triggerTx}: ` : ''}${Number(ev.incoming_amount).toLocaleString()} in → ${Number(ev.outgoing_amount).toLocaleString()} out (${ev.outgoing_ratio}× within ${ev.window_minutes}m)`
  }
  if (alert.rule_name === 'HIGH_TRANSACTION_FREQUENCY' && ev.transaction_count != null) {
    return `${ev.transaction_count} outgoing transfers within ${ev.window_minutes}m`
  }
  if (alert.rule_name === 'STRUCTURING_INDICATOR' && ev.transaction_count != null) {
    return `${ev.transaction_count} transfers near ${Number(ev.configured_threshold).toLocaleString()} threshold (${ev.window_hours}h window)`
  }
  if (alert.rule_name === 'DORMANT_TO_ACTIVE' && ev.inactivity_days != null) {
    return `${ev.subsequent_transaction_count} transfers after ${ev.inactivity_days} days inactive`
  }
  if (alert.rule_name === 'circular_flow' && ev.cycle_length != null) {
    return `${ev.cycle_length}-account loop in ${ev.fastest_loop_hours}h (${ev.currency || '—'})`
  }
  if (alert.rule_name === 'pass_through' && Array.isArray(ev.events)) {
    return `${ev.events.length} fast forward events via ${ev.intermediary_account} (${ev.currency || '—'})`
  }
  return null
}

function EvidenceBlock({ evidence }) {
  if (!evidence || Object.keys(evidence).length === 0) return null

  const cyclePath = Array.isArray(evidence.cycle_path)
    ? evidence.cycle_path
    : null
  const transactions = Array.isArray(evidence.transactions)
    ? evidence.transactions
    : null
  const events = Array.isArray(evidence.events) ? evidence.events : null

  const scalarEntries = Object.entries(evidence).filter(
    ([k]) => k !== 'cycle_path' && k !== 'transactions' && k !== 'events',
  )

  return (
    <div className="evidence-block">
      <p className="detail-label">EVIDENCE</p>
      {cyclePath && (
        <div className="cycle-path-box">{cyclePath.join(' → ')}</div>
      )}
      {scalarEntries.length > 0 && (
        <dl className="evidence-grid">
          {scalarEntries.map(([k, v]) => (
            <div key={k} className="evidence-item">
              <dt>{formatKey(k)}</dt>
              <dd>{formatValue(v)}</dd>
            </div>
          ))}
        </dl>
      )}
      {transactions && (
        <div className="mini-tx-list">
          {transactions.map((tx) => (
            <div key={tx.transaction_id} className="mini-tx-row">
              <span className="mono-id">{tx.transaction_id}</span>
              <span>
                {tx.sender_id} → {tx.receiver_id}
              </span>
              <span className="mono-value">{tx.amount.toLocaleString()}</span>
            </div>
          ))}
        </div>
      )}
      {events && (
        <div className="mini-tx-list">
          {events.map((ev, idx) => (
            <div key={idx} className="event-box">
              <div className="mini-tx-row">
                <span className="mono-label">IN</span>
                <span>
                  {ev.received.sender_id} → {ev.received.receiver_id}
                </span>
                <span className="mono-value">
                  {ev.received.amount.toLocaleString()}
                </span>
              </div>
              {ev.forwarded.map((fw) => (
                <div key={fw.transaction_id} className="mini-tx-row">
                  <span className="mono-label">OUT</span>
                  <span>
                    {fw.sender_id} → {fw.receiver_id}
                  </span>
                  <span className="mono-value">{fw.amount.toLocaleString()}</span>
                </div>
              ))}
              <div className="event-ratio">
                forward ratio: {ev.forward_ratio}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export default function AccountDossierContent({
  selected,
  alertMap,
  compact = false,
}) {
  const linkedAlerts = selected.alert_ids
    .map((id, idx) => ({ id, idx, alert: alertMap.get(id) || null }))

  // Count repeated rule names so repeated alerts are clearly indexed & explained.
  const ruleCounts = {}
  const ruleSeen = {}
  for (const item of linkedAlerts) {
    if (item.alert?.rule_name) {
      const name = item.alert.rule_name
      ruleCounts[name] = (ruleCounts[name] || 0) + 1
    }
  }

  // Detect overlapping outgoing transaction IDs among RAPID_FUND_MOVEMENT alerts.
  const rapidAlerts = linkedAlerts
    .map((i) => i.alert)
    .filter((a) => a && a.rule_name === 'RAPID_FUND_MOVEMENT')
  const hasOverlappingRapid = (() => {
    if (rapidAlerts.length < 2) return false
    const seenOut = new Set()
    for (const alert of rapidAlerts) {
      for (const txId of (alert.transaction_ids || []).slice(1)) {
        if (seenOut.has(txId)) return true
        seenOut.add(txId)
      }
    }
    return false
  })()

  return (
    <div className={compact ? 'dossier-compact-wrap' : ''}>
      <div className="drawer-metrics">
        <div className="drawer-metric">
          <span className="mono-label">RISK SCORE</span>
          <span className="drawer-metric-val">
            {selected.risk_score}
            <small>/100</small>
          </span>
        </div>
        <div className="drawer-metric">
          <span className="mono-label">RISK LEVEL</span>
          <div className="drawer-badge-wrap">
            <RiskBadge level={selected.risk_level} />
          </div>
        </div>
        <div className="drawer-metric">
          <span className="mono-label">ALERTS</span>
          <span className="drawer-metric-val">{selected.alert_count}</span>
        </div>
      </div>

      <div className={compact ? 'drawer-body drawer-body-compact' : 'drawer-body'}>
        <p className="drawer-section-label">
          LINKED ALERTS ({selected.alert_ids.length})
        </p>

        {hasOverlappingRapid && (
          <div className="overlap-note">
            {rapidAlerts.length} Rapid Fund Movement alerts triggered — one for
            each separate incoming transfer. They share overlapping outgoing
            transfers within the 30-minute window.
          </div>
        )}

        {linkedAlerts.map(({ id, idx, alert }) => {
          if (!alert) {
            return (
              <div key={id} className="alert-card">
                <span className="mono-id">{id}</span>
                <p className="alert-reason">
                  {selected.reasons[idx] || 'Alert details unavailable.'}
                </p>
              </div>
            )
          }

          const ruleName = alert.rule_name
          const totalForRule = ruleCounts[ruleName] || 1
          ruleSeen[ruleName] = (ruleSeen[ruleName] || 0) + 1
          const instanceNum = ruleSeen[ruleName]
          const headline = getAlertHeadline(alert)

          return (
            <div key={id} className="alert-card">
              <div className="alert-card-top">
                <div className="alert-card-ids">
                  <span className="mono-id">{alert.alert_id}</span>
                  <span className="source-tag">
                    {String(alert.source || '').toUpperCase()}
                  </span>
                  {totalForRule > 1 && (
                    <span className="instance-tag">
                      {instanceNum} OF {totalForRule}
                    </span>
                  )}
                </div>
                <RiskBadge level={alert.severity} />
              </div>

              <h4 className="alert-rule-name">
                {String(ruleName).replace(/_/g, ' ')}
              </h4>

              {headline && <p className="alert-headline">{headline}</p>}

              <p className="alert-reason">{alert.reason}</p>

              <div className="detail-block">
                <p className="detail-label">TRANSACTION IDS</p>
                <div className="id-chip-row">
                  {alert.transaction_ids.map((txId, txIdx) => (
                    <span
                      key={txId}
                      className={`mono-chip ${
                        ruleName === 'RAPID_FUND_MOVEMENT' && txIdx === 0
                          ? 'mono-chip-trigger'
                          : ''
                      }`}
                      title={
                        ruleName === 'RAPID_FUND_MOVEMENT' && txIdx === 0
                          ? 'Incoming trigger transaction'
                          : undefined
                      }
                    >
                      {txId}
                      {ruleName === 'RAPID_FUND_MOVEMENT' && txIdx === 0
                        ? ' (IN)'
                        : ''}
                    </span>
                  ))}
                </div>
              </div>

              <div className="detail-block">
                <p className="detail-label">INVOLVED ACCOUNTS</p>
                <div className="id-chip-row">
                  {alert.involved_accounts.map((acc) => (
                    <span key={acc} className="mono-chip">
                      {acc}
                    </span>
                  ))}
                </div>
              </div>

              <EvidenceBlock evidence={alert.evidence} />
            </div>
          )
        })}
      </div>
    </div>
  )
}
