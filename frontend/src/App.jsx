import { useState } from "react"
import InputForm from "./pages/InputForm"
import CompanySelect from "./pages/CompanySelect"
import ReviewPanel from "./pages/ReviewPanel"
import History from "./pages/History"
import CredentialsModal from "./pages/CredentialsModal"

const CRED_KEYS = ["groq_api_key", "tavily_api_key", "gmail_address", "gmail_app_password"]
const STORAGE_KEY = "jobagent.credentials"

function loadCreds() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    return raw ? JSON.parse(raw) : {}
  } catch {
    return {}
  }
}

export default function App() {
  const [page, setPage] = useState("form")
  const [meta, setMeta] = useState(null)          // job fields + creds, set on discover
  const [companies, setCompanies] = useState([])  // discovered
  const [agentTrace, setAgentTrace] = useState([]) // what the agent did
  const [drafts, setDrafts] = useState([])        // generated letters
  const [history, setHistory] = useState([])

  const [creds, setCreds] = useState(loadCreds)
  const [showCreds, setShowCreds] = useState(false)

  const credsComplete = CRED_KEYS.every(k => (creds[k] || "").trim())

  const saveCreds = (c) => {
    setCreds(c)
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(c)) } catch { /* ignore */ }
    setShowCreds(false)
  }

  const handleDiscovered = (list, jobMeta, trace) => {
    setMeta({ ...jobMeta, ...creds })
    setCompanies(list)
    setAgentTrace(trace || [])
    setPage("select")
  }

  const handleDrafted = (list) => {
    setDrafts(list)
    setPage("review")
  }

  const handleDone = (batch) => {
    setHistory(prev => [batch, ...prev])
    setPage("history")
  }

  const startOver = () => setPage("form")

  return (
    <div className="app-shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">Job Agent</p>
          <h1>Find companies. Write letters. Send with a look.</h1>
          <p className="hero-copy">Describe who you want to work for, let the agent surface matches, then review and send tailored cover letters, all in one place.</p>
        </div>
        <div className="nav-actions">
          <button
            className={page !== "history" ? "tab-button active" : "tab-button"}
            onClick={() => setPage("form")}
          >
            New search
          </button>
          <button
            className={page === "history" ? "tab-button active" : "tab-button"}
            onClick={() => setPage("history")}
          >
            History
          </button>
          <button
            className="tab-button cred-tab"
            onClick={() => setShowCreds(true)}
            title={credsComplete ? "Credentials saved" : "Add your credentials"}
          >
            <span className={`cred-status ${credsComplete ? "ok" : "missing"}`} />
            Credentials
          </button>
        </div>
      </header>

      {page !== "form" && page !== "history" && (
        <Stepper page={page} />
      )}

      <main className="page-content">
        {page === "form" && (
          <InputForm
            initial={meta}
            credsComplete={credsComplete}
            onOpenCredentials={() => setShowCreds(true)}
            creds={creds}
            onDiscovered={handleDiscovered}
          />
        )}
        {page === "select" && (
          <CompanySelect
            companies={companies}
            trace={agentTrace}
            meta={meta}
            onDrafted={handleDrafted}
            onBack={startOver}
          />
        )}
        {page === "review" && (
          <ReviewPanel
            drafts={drafts}
            meta={meta}
            onDone={handleDone}
            onBack={() => setPage("select")}
          />
        )}
        {page === "history" && <History history={history} onNew={startOver} />}
      </main>

      {showCreds && (
        <CredentialsModal
          initial={creds}
          onSave={saveCreds}
          onClose={() => setShowCreds(false)}
        />
      )}
    </div>
  )
}

function Stepper({ page }) {
  const steps = [
    { key: "form", label: "Describe" },
    { key: "select", label: "Choose" },
    { key: "review", label: "Review & send" },
  ]
  const activeIndex = steps.findIndex(s => s.key === page)

  return (
    <div className="stepper">
      {steps.map((s, i) => (
        <div
          key={s.key}
          className={
            "step " +
            (i < activeIndex ? "done" : i === activeIndex ? "active" : "todo")
          }
        >
          <span className="step-dot">{i + 1}</span>
          <span className="step-label">{s.label}</span>
        </div>
      ))}
    </div>
  )
}
