function statusClass(status) {
  return status === "sent" ? "status-sent" : "status-failed"
}

function statusLabel(status) {
  const s = String(status || "")
  if (s === "sent") return "Sent"
  if (s === "failed_no_email") return "No email"
  if (s.startsWith("failed")) return "Failed"
  // Fallback: strip underscores and capitalise.
  const clean = s.replace(/_/g, " ").trim()
  return clean ? clean.charAt(0).toUpperCase() + clean.slice(1) : "Unknown"
}

export default function History({ history, onNew }) {
  const flatCount = history.reduce((n, b) => n + b.results.length, 0)

  return (
    <section className="card">
      <div className="card-header spaced">
        <div>
          <p className="eyebrow">Application history</p>
          <h2>Everything you've sent this session</h2>
        </div>
        <button onClick={onNew} className="button button-primary">New search</button>
      </div>

      {history.length === 0 ? (
        <div className="history-empty">
          <p>No applications yet.</p>
          <span>Find companies and send letters to get started.</span>
        </div>
      ) : (
        <div className="history-list">
          {history.map((batch, bi) => (
            <div key={bi} className="history-batch">
              <div className="batch-head">
                <span className="batch-title">{batch.job_title}</span>
                <span className="batch-meta">{batch.timestamp} · {batch.results.length} sent</span>
              </div>
              {batch.results.map((entry, i) => (
                <article key={i} className="history-entry">
                  <div className="history-entry-top">
                    <div>
                      <p className="entry-title">{entry.name}</p>
                      <p className="entry-detail">To: <strong>{entry.email || "unknown"}</strong></p>
                    </div>
                    <span className={`history-pill ${statusClass(entry.status)}`}>
                      {statusLabel(entry.status)}
                    </span>
                  </div>
                  {entry.cover_letter && (
                    <details className="history-details">
                      <summary>View cover letter</summary>
                      <pre>{entry.cover_letter}</pre>
                    </details>
                  )}
                </article>
              ))}
            </div>
          ))}
        </div>
      )}

      {flatCount > 0 && <p className="history-foot">{flatCount} letters sent in total.</p>}
    </section>
  )
}
