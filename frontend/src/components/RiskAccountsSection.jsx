import { useEffect, useMemo, useState } from 'react'
import { createPortal } from 'react-dom'
import AccountDossierContent from './AccountDossierContent.jsx'
import CornerMarks from './CornerMarks.jsx'
import RiskBadge from './RiskBadge.jsx'

const FILTER_LEVELS = ['ALL', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW']

export default function RiskAccountsSection({
  data,
  selectedAccountId,
  onSelectAccount,
}) {
  const [search, setSearch] = useState('')
  const [levelFilter, setLevelFilter] = useState('ALL')

  const accountRisks = data?.account_risks || []
  const alertMap = useMemo(() => {
    const map = new Map()
    for (const a of [...(data?.rule_alerts || []), ...(data?.graph_alerts || [])]) {
      map.set(a.alert_id, a)
    }
    return map
  }, [data])

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    return accountRisks.filter((item) => {
      if (
        levelFilter !== 'ALL' &&
        String(item.risk_level).toUpperCase() !== levelFilter
      ) {
        return false
      }
      if (!q) return true
      return (
        item.account_id.toLowerCase().includes(q) ||
        item.alert_ids.some((id) => id.toLowerCase().includes(q)) ||
        item.reasons.some((r) => r.toLowerCase().includes(q))
      )
    })
  }, [accountRisks, search, levelFilter])

  const selected = useMemo(
    () => accountRisks.find((r) => r.account_id === selectedAccountId) || null,
    [accountRisks, selectedAccountId],
  )

  useEffect(() => {
    if (!selected) return
    function onKeyDown(event) {
      if (event.key === 'Escape') onSelectAccount(null)
    }
    window.addEventListener('keydown', onKeyDown)
    return () => {
      window.removeEventListener('keydown', onKeyDown)
    }
  }, [selected, onSelectAccount])

  return (
    <section id="accounts" className="light-section section-bordered reveal">
      <div className="section-container">
        <div className="section-header">
          <span className="section-num">03.</span>
          <div>
            <p className="section-eyebrow">RISK ACCOUNTS</p>
            <h2 className="section-title">Accounts ranked for review</h2>
          </div>
        </div>

        {!data ? (
          <div className="empty-state">
            Upload a CSV in section 01 to inspect flagged accounts.
          </div>
        ) : accountRisks.length === 0 ? (
          <div className="empty-state">
            Zero accounts were flagged in this dataset.
          </div>
        ) : (
          <>
            <div className="toolbar">
              <div className="search-wrap">
                <label htmlFor="account-search" className="sr-only">
                  Search accounts or alert IDs
                </label>
                <input
                  id="account-search"
                  type="search"
                  className="search-input"
                  placeholder="Search account ID, alert ID, or reason..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </div>
              <div
                className="filter-group"
                role="group"
                aria-label="Filter by risk level"
              >
                {FILTER_LEVELS.map((level) => (
                  <button
                    key={level}
                    type="button"
                    className={`filter-pill ${
                      levelFilter === level ? 'filter-pill-active' : ''
                    }`}
                    onClick={() => setLevelFilter(level)}
                  >
                    {level}
                  </button>
                ))}
              </div>
            </div>

            <div className="table-wrap">
              <CornerMarks />
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ACCOUNT ID</th>
                    <th>SCORE</th>
                    <th>RISK LEVEL</th>
                    <th>ALERTS</th>
                    <th>ALERT IDS</th>
                    <th aria-label="Open details" />
                  </tr>
                </thead>
                <tbody>
                  {filtered.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="table-empty-cell">
                        No accounts match your current search and filter.
                      </td>
                    </tr>
                  ) : (
                    filtered.map((item) => {
                      const isActive = item.account_id === selectedAccountId
                      return (
                        <tr
                          key={item.account_id}
                          className={`clickable-row ${
                            isActive ? 'row-selected' : ''
                          }`}
                          onClick={() => onSelectAccount(item.account_id)}
                        >
                          <td className="mono-strong">{item.account_id}</td>
                          <td>
                            <div className="score-cell">
                              <span className="score-num">
                                {item.risk_score}
                              </span>
                              <div className="score-track">
                                <div
                                  className={`score-fill bar-${String(
                                    item.risk_level,
                                  ).toLowerCase()}`}
                                  style={{
                                    width: `${Math.min(100, item.risk_score)}%`,
                                  }}
                                />
                              </div>
                            </div>
                          </td>
                          <td>
                            <RiskBadge level={item.risk_level} />
                          </td>
                          <td className="mono-value">{item.alert_count}</td>
                          <td>
                            <div className="id-chip-row">
                              {item.alert_ids.map((id) => (
                                <span key={id} className="mono-chip">
                                  {id}
                                </span>
                              ))}
                            </div>
                          </td>
                          <td className="arrow-cell">→</td>
                        </tr>
                      )
                    })
                  )}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>

      {selected &&
        createPortal(
          <aside
            className="drawer-floating"
            role="dialog"
            aria-modal="false"
            aria-labelledby="drawer-account-title"
          >
            <div className="drawer-header">
              <div>
                <p className="mono-label">ACCOUNT DOSSIER</p>
                <h3 id="drawer-account-title" className="drawer-title">
                  {selected.account_id}
                </h3>
              </div>
              <button
                type="button"
                className="close-btn"
                onClick={() => onSelectAccount(null)}
                aria-label="Close side panel"
              >
                ×
              </button>
            </div>
            <AccountDossierContent selected={selected} alertMap={alertMap} />
          </aside>,
          document.body,
        )}
    </section>
  )
}
