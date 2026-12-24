import { useRef, useState } from 'react'
import CornerMarks from './CornerMarks.jsx'

export default function UploadSection({
  loading,
  error,
  fileName,
  hasResult,
  onFileSelected,
  onTrySample,
  onClear,
}) {
  const inputRef = useRef(null)
  const [dragging, setDragging] = useState(false)

  function handleDrop(event) {
    event.preventDefault()
    setDragging(false)
    if (loading) return
    const dropped = event.dataTransfer?.files?.[0]
    if (dropped) {
      onFileSelected(dropped)
    }
  }

  function handleDragOver(event) {
    event.preventDefault()
    if (!loading) setDragging(true)
  }

  function handleDragLeave() {
    setDragging(false)
  }

  function handleChange(event) {
    const selected = event.target.files?.[0]
    if (selected) {
      onFileSelected(selected)
    }
    event.target.value = ''
  }

  return (
    <section id="upload" className="light-section reveal">
      <div className="section-container">
        <div className="section-header">
          <span className="section-num">01.</span>
          <div>
            <p className="section-eyebrow">UPLOAD</p>
            <h2 className="section-title">Submit transaction records</h2>
          </div>
        </div>

        <div
          className={`upload-box ${dragging ? 'upload-box-active' : ''} ${
            loading ? 'upload-box-loading' : ''
          }`}
          onDrop={handleDrop}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
        >
          <CornerMarks />
          <div className="upload-copy">
            <p className="upload-heading">
              {loading
                ? 'Analyzing transaction file...'
                : 'Drag and drop a CSV file here'}
            </p>
            <p className="upload-note">
              Required columns: transaction_id, sender_id, receiver_id, amount,
              timestamp, transaction_type, currency, status.
            </p>
            {loading && (
              <div className="loading-track" role="status" aria-label="Analyzing CSV">
                <div className="loading-bar" />
              </div>
            )}
          </div>

          <div className="upload-actions">
            <input
              ref={inputRef}
              type="file"
              accept=".csv,text/csv"
              className="sr-only"
              onChange={handleChange}
              disabled={loading}
            />
            <button
              type="button"
              className="btn-outline"
              onClick={() => inputRef.current?.click()}
              disabled={loading}
            >
              Choose CSV
            </button>
            <button
              type="button"
              className="btn-accent"
              onClick={onTrySample}
              disabled={loading}
            >
              Try sample data
              <span aria-hidden="true">→</span>
            </button>
          </div>
        </div>

        {error && (
          <div className="error-banner" role="alert">
            <span className="error-label">ERROR</span>
            <span>{error}</span>
          </div>
        )}

        {hasResult && !loading && (
          <div className="loaded-bar">
            <div className="loaded-meta">
              <span className="mono-label">ACTIVE FILE</span>
              <span className="loaded-filename">{fileName}</span>
            </div>
            <button type="button" className="link-btn" onClick={onClear}>
              Clear results
            </button>
          </div>
        )}
      </div>
    </section>
  )
}
