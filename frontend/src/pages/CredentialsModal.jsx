import { useState } from "react"

const EMPTY = {
  groq_api_key: "",
  tavily_api_key: "",
  gmail_address: "",
  gmail_app_password: "",
}

export default function CredentialsModal({ initial, onSave, onClose }) {
  const [form, setForm] = useState({ ...EMPTY, ...(initial || {}) })
  const [error, setError] = useState("")

  const change = (e) => setForm({ ...form, [e.target.name]: e.target.value })

  const save = () => {
    const required = ["groq_api_key", "tavily_api_key", "gmail_address", "gmail_app_password"]
    if (required.some(k => !form[k].trim())) {
      setError("Please fill in all four fields.")
      return
    }
    onSave(form)
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal" onClick={e => e.stopPropagation()}>
        <div className="modal-header">
          <div>
            <p className="eyebrow">Credentials</p>
            <h2>Connect your keys</h2>
          </div>
          <button className="modal-close" onClick={onClose} aria-label="Close">×</button>
        </div>

        <p className="lead">
          Entered once and saved in this browser only. Used to search, write, and send. Never sent anywhere else.
        </p>

        <div className="section">
          <div className="section-title">
            <h3>API keys</h3>
            <p>The agent uses these to find companies and write letters.</p>
          </div>
          <div className="field-grid">
            <label className="field-group">
              <span>Groq API key</span>
              <input
                name="groq_api_key"
                value={form.groq_api_key}
                onChange={change}
                placeholder="Groq key (starts with gsk)"
                type="password"
                className="text-input"
              />
              <small className="field-hint">Writes the letters · console.groq.com</small>
            </label>
            <label className="field-group">
              <span>Tavily API key</span>
              <input
                name="tavily_api_key"
                value={form.tavily_api_key}
                onChange={change}
                placeholder="Tavily key (starts with tvly)"
                type="password"
                className="text-input"
              />
              <small className="field-hint">Finds the companies · tavily.com</small>
            </label>
          </div>
        </div>

        <div className="section">
          <div className="section-title">
            <h3>Gmail</h3>
            <p>Used to send the applications from your address.</p>
          </div>
          <div className="field-grid">
            <label className="field-group">
              <span>Gmail address</span>
              <input
                name="gmail_address"
                value={form.gmail_address}
                onChange={change}
                placeholder="you@gmail.com"
                className="text-input"
              />
            </label>
            <label className="field-group">
              <span>Gmail app password</span>
              <input
                name="gmail_app_password"
                value={form.gmail_app_password}
                onChange={change}
                placeholder="xxxx xxxx xxxx xxxx"
                type="password"
                className="text-input"
              />
              <small className="field-hint">A 16-char app password, not your login</small>
            </label>
          </div>
        </div>

        {error && <p className="form-error">{error}</p>}

        <div className="button-row">
          <button className="button button-primary" onClick={save}>Save credentials</button>
          <button className="button button-tertiary" onClick={onClose}>Cancel</button>
        </div>
      </div>
    </div>
  )
}
