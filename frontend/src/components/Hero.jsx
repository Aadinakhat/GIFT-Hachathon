import ContourMap from './ContourMap.jsx'

export default function Hero({ hasData, onStart, onInspectNetwork }) {
  return (
    <section id="hero" className="hero-section">
      <ContourMap />
      <div className="hero-content">
        <p className="hero-eyebrow">TRANSACTION MONITORING PROTOTYPE</p>
        <h1 className="hero-title">Every transfer leaves a trail.</h1>
        <p className="hero-subtitle">
          Upload transaction data to surface suspicious patterns, connected
          accounts and explainable risk scores.
        </p>
        <div className="hero-actions">
          <button type="button" className="btn-accent" onClick={onStart}>
            Start analysis
            <span aria-hidden="true">→</span>
          </button>
          <div className="hero-secondary-wrap">
            <button
              type="button"
              className={`hero-link hero-link-btn ${!hasData ? 'hero-link-locked' : ''}`}
              disabled={!hasData}
              aria-disabled={!hasData}
              title={!hasData ? 'Upload a CSV to unlock' : undefined}
              onClick={() => {
                if (hasData) onInspectNetwork()
              }}
            >
              Inspect network view
            </button>
            {!hasData && (
              <span className="lock-hint">Upload a CSV to unlock</span>
            )}
          </div>
        </div>
      </div>

      <div className="hero-meta-bar">
        <div className="hero-meta-item">
          <span className="meta-label">PIPELINE</span>
          <span className="meta-value">INGEST → RULES → GRAPH → RISK</span>
        </div>
        <div className="hero-meta-item">
          <span className="meta-label">MODE</span>
          <span className="meta-value">SYNTHETIC DATA REVIEW</span>
        </div>
        <div className="hero-meta-item">
          <span className="meta-label">API</span>
          <span className="meta-value">POST /ANALYZE</span>
        </div>
      </div>
    </section>
  )
}
