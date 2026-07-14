import { useState } from "react"
import { client, apiError } from "../api"
import EmailField from "./EmailField"

function AgentActivity({ trace }) {
  if (!trace || trace.length === 0) return null
  const searches = trace.filter(t => t.tool === "search_web").length
  const records = trace.filter(t => t.tool === "record_company").length

  const line = (t, i) => {
    if (t.tool === "search_web") return <li key={i}><b>Searched</b> · {t.input}</li>
    if (t.tool === "record_company") return <li key={i}><b>Found</b> · {t.input} <span className="trace-meta">{t.result}</span></li>
    if (t.tool === "verify_filter") return <li key={i}><b>Verified</b> · {t.input}</li>
    if (t.tool === "fallback") return <li key={i}><b>Note</b> · {t.input}</li>
    return <li key={i}>{t.tool} · {t.input}</li>
  }

  return (
    <details className="agent-activity">
      <summary>
        <span className="agent-dot" />
        Agent ran autonomously · {searches} search{searches === 1 ? "" : "es"}, {records} companies found
      </summary>
      <ol className="agent-trace">{trace.map(line)}</ol>
    </details>
  )
}

export default function CompanySelect({ companies, trace, meta, onDrafted, onBack }) {
  const [rows, setRows] = useState(
    companies.map((c, i) => ({
      ...c,
      id: i,
      selected: false,
    }))
  )
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")

  const toggle = (id) =>
    setRows(rows.map(r => (r.id === id ? { ...r, selected: !r.selected } : r)))

  const setEmail = (id, email) =>
    setRows(rows.map(r => (r.id === id ? { ...r, email, email_status: "unknown" } : r)))

  const setStatus = (id, { status, note }) =>
    setRows(rows.map(r => (r.id === id ? { ...r, email_status: status, email_note: note } : r)))

  const selectedRows = rows.filter(r => r.selected)

  const allSelected = rows.length > 0 && selectedRows.length === rows.length
  const toggleAll = () =>
    setRows(rows.map(r => ({ ...r, selected: !allSelected })))

  const handleDraft = async () => {
    setError("")
    if (selectedRows.length === 0) {
      setError("Select at least one company to write to.")
      return
    }
    setLoading(true)
    try {
      const res = await client.post("/draft-letters", {
        job_title: meta.job_title,
        candidate_experience: meta.candidate_experience,
        groq_api_key: meta.groq_api_key,
        tavily_api_key: meta.tavily_api_key,
        companies: selectedRows.map(r => ({
          name: r.name,
          email: r.email || "",
          website: r.website || "",
          description: r.description || "",
        })),
      })
      onDrafted(res.data.drafts)
    } catch (err) {
      setError(apiError(err, "Failed to draft letters."))
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="card">
      <div className="card-header spaced">
        <div>
          <p className="eyebrow">Step 2 · Choose recipients</p>
          <h2>Verified companies hiring for this role</h2>
        </div>
        <button onClick={onBack} className="button button-tertiary">← New search</button>
      </div>

      <AgentActivity trace={trace} />

      <div className="select-bar">
        <span>{rows.length} verified {rows.length === 1 ? "company" : "companies"} · deliverable email</span>
        <div className="select-bar-actions">
          <span className="select-count">{selectedRows.length} selected</span>
          <button className="linky" onClick={toggleAll}>
            {allSelected ? "Clear all" : "Select all"}
          </button>
        </div>
      </div>

      <div className="company-list">
        {rows.map(row => (
          <div
            key={row.id}
            className={row.selected ? "company-card selected" : "company-card"}
          >
            <button
              className="company-check"
              onClick={() => toggle(row.id)}
              aria-pressed={row.selected}
              aria-label={row.selected ? `Deselect ${row.name}` : `Select ${row.name}`}
            >
              {row.selected && (
                <svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true">
                  <path d="M3 8.5l3 3 7-7" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              )}
            </button>

            <div className="company-body" onClick={() => toggle(row.id)}>
              <div className="company-head">
                <h3>{row.name}</h3>
                {row.offering && (
                  row.vacancy_source ? (
                    <a
                      href={row.vacancy_source}
                      target="_blank"
                      rel="noreferrer"
                      className="hiring-pill"
                      onClick={e => e.stopPropagation()}
                      title="Open vacancy found"
                    >
                      Hiring
                    </a>
                  ) : (
                    <span className="hiring-pill" title="Open vacancy found">Hiring</span>
                  )
                )}
                {row.website && (
                  <a
                    href={row.website.startsWith("http") ? row.website : `https://${row.website}`}
                    target="_blank"
                    rel="noreferrer"
                    className="company-site"
                    onClick={e => e.stopPropagation()}
                  >
                    {row.website.replace(/^https?:\/\//, "")}
                  </a>
                )}
              </div>
              {row.description && <p className="company-desc">{row.description}</p>}
            </div>

            <div className="company-email" onClick={e => e.stopPropagation()}>
              <span>Send to</span>
              <EmailField
                value={row.email}
                website={row.website}
                status={row.email_status}
                note={row.email_note}
                onChange={v => setEmail(row.id, v)}
                onStatus={s => setStatus(row.id, s)}
              />
            </div>
          </div>
        ))}
      </div>

      {error && <p className="form-error">{error}</p>}

      <button
        onClick={handleDraft}
        disabled={loading}
        className="button button-primary button-full"
      >
        {loading
          ? "Writing cover letters..."
          : `Draft cover letters${selectedRows.length ? ` for ${selectedRows.length}` : ""}`}
      </button>

      {loading && (
        <div className="status-strip">
          <span>Researching each role</span>
          <span>Tailoring each letter</span>
        </div>
      )}
    </section>
  )
}
