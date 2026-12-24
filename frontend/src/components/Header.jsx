const NAV_ITEMS = [
  { id: 'upload', label: '01 UPLOAD', requiresData: false },
  { id: 'overview', label: '02 OVERVIEW', requiresData: true },
  { id: 'accounts', label: '03 ACCOUNTS', requiresData: true },
  { id: 'network', label: '04 NETWORK', requiresData: true },
  { id: 'quality', label: '05 QUALITY', requiresData: true },
]

export default function Header({ apiStatus, hasData, onNavigate }) {
  const statusLabel =
    apiStatus === 'online'
      ? 'API ONLINE'
      : apiStatus === 'offline'
        ? 'API OFFLINE'
        : 'CHECKING API'

  const statusDotClass =
    apiStatus === 'online'
      ? 'status-dot-online'
      : apiStatus === 'offline'
        ? 'status-dot-offline'
        : 'status-dot-checking'

  return (
    <header className="site-header">
      <div className="header-inner">
        <button
          type="button"
          className="brand brand-btn"
          onClick={() => onNavigate('hero')}
        >
          <span className="brand-mark" aria-hidden="true">
            <span className="brand-mark-inner" />
          </span>
          <span className="brand-name">AML SENTINEL</span>
        </button>

        <nav className="header-nav" aria-label="Primary">
          {NAV_ITEMS.map((item) => {
            const locked = item.requiresData && !hasData
            return (
              <button
                key={item.id}
                type="button"
                className={`nav-link nav-btn ${locked ? 'nav-btn-locked' : ''}`}
                disabled={locked}
                aria-disabled={locked}
                title={locked ? 'Upload a CSV to unlock' : undefined}
                onClick={() => {
                  if (!locked) onNavigate(item.id)
                }}
              >
                {item.label}
              </button>
            )
          })}
        </nav>

        <div className="api-status" aria-live="polite">
          <span className={`status-dot ${statusDotClass}`} aria-hidden="true" />
          <span>{statusLabel}</span>
        </div>
      </div>
    </header>
  )
}
