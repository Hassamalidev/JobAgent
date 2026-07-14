import { useState } from "react"
import { client, apiError } from "../api"

export default function InputForm({ initial, creds, credsComplete, onOpenCredentials, onDiscovered }) {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  const [form, setForm] = useState(initial || {
    job_title: "",
    company_query: "",
    candidate_experience: "",
  })

  const handleChange = (e) => {
    setForm({ ...form, [e.target.name]: e.target.value })
  }

  const handleSubmit = async () => {
    setError("")
    const required = ["job_title", "company_query", "candidate_experience"]
    for (const key of required) {
      if (!form[key].trim()) {
        setError("Please fill in all fields.")
        return
      }
    }
    if (!credsComplete) {
      setError("Add your API keys and Gmail first. Open Credentials.")
      onOpenCredentials()
      return
    }

    setLoading(true)
    try {
      const res = await client.post("/discover-companies", {
        job_title: form.job_title,
        company_query: form.company_query,
        groq_api_key: creds.groq_api_key,
        tavily_api_key: creds.tavily_api_key,
      })
      onDiscovered(res.data.companies, form, res.data.agent_trace || [])
    } catch (err) {
      setError(apiError(err, "Something went wrong. Is the backend running?"))
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="card">
      <div className="card-header">
        <div>
          <p className="eyebrow">New search</p>
          <h2>Describe the role and the kind of companies you want</h2>
        </div>
        <p className="lead">The agent finds matching companies from your description, so you can pick who to write to.</p>
      </div>

      {!credsComplete && (
        <div className="cred-callout">
          <div>
            <strong>Add your credentials first</strong>
            <p>Your Groq &amp; Tavily keys and Gmail are needed before searching. You only enter them once.</p>
          </div>
          <button className="button button-secondary button-sm" onClick={onOpenCredentials}>
            Open credentials
          </button>
        </div>
      )}

      <div className="section">
        <label className="field-group">
          <span>Job title</span>
          <input
            name="job_title"
            value={form.job_title}
            onChange={handleChange}
            placeholder="Machine Learning Engineer"
            className="text-input"
          />
        </label>
        <label className="field-group">
          <span>Target companies</span>
          <textarea
            name="company_query"
            value={form.company_query}
            onChange={handleChange}
            rows={3}
            placeholder="e.g. Companies in Islamabad that pivoted to ML or app development"
            className="textarea-input"
          />
          <small className="field-hint">Describe them in plain language: location, industry, size, focus. The agent will list matches.</small>
        </label>
        <label className="field-group">
          <span>Your experience</span>
          <textarea
            name="candidate_experience"
            value={form.candidate_experience}
            onChange={handleChange}
            rows={5}
            placeholder="Describe your background, skills, and relevant experience..."
            className="textarea-input"
          />
        </label>
      </div>

      {error && <p className="form-error">{error}</p>}

      <button onClick={handleSubmit} disabled={loading} className="button button-primary button-full">
        {loading ? "Finding companies..." : "Find matching companies"}
      </button>

      {loading && (
        <div className="status-strip">
          <span>Agent is searching the web</span>
          <span>Deciding which companies fit</span>
          <span>Finding &amp; verifying contacts</span>
        </div>
      )}
      {loading && (
        <p className="field-hint" style={{ textAlign: "center" }}>
          The agent works autonomously and may run several searches, so this can take up to a minute.
        </p>
      )}
    </section>
  )
}
