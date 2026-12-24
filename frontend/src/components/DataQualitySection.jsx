import CornerMarks from './CornerMarks.jsx'

export default function DataQualitySection({ data }) {
  const validation = data?.validation || null
  const rejectedRecords = validation?.rejected_records || []

  return (
    <section id="quality" className="light-section section-bordered reveal">
      <div className="section-container">
        <div className="section-header">
          <span className="section-num">05.</span>
          <div>
            <p className="section-eyebrow">DATA QUALITY</p>
            <h2 className="section-title">Rejected rows and reasons</h2>
          </div>
        </div>

        {!data ? (
          <div className="empty-state">
            Validation results appear here after uploading a CSV.
          </div>
        ) : (
          <>
            <div className="quality-strip">
              <div className="quality-stat">
                <span className="mono-label">ROWS READ</span>
                <span className="quality-val">{validation.total_rows}</span>
              </div>
              <div className="quality-stat">
                <span className="mono-label">ACCEPTED</span>
                <span className="quality-val">{validation.valid_rows}</span>
              </div>
              <div className="quality-stat">
                <span className="mono-label">REJECTED</span>
                <span className="quality-val">{validation.rejected_rows}</span>
              </div>
            </div>

            {rejectedRecords.length === 0 ? (
              <div className="empty-state">
                All rows passed validation checks. Zero rejected records.
              </div>
            ) : (
              <div className="table-wrap">
                <CornerMarks />
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>ROW #</th>
                      <th>TRANSACTION ID</th>
                      <th>REASON</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rejectedRecords.map((rec, index) => (
                      <tr key={`${rec.row_number}-${rec.transaction_id || index}`}>
                        <td className="mono-value">{rec.row_number}</td>
                        <td className="mono-strong">
                          {rec.transaction_id || '—'}
                        </td>
                        <td>{rec.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}
      </div>
    </section>
  )
}
