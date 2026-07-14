import { useState } from "react"
import { client, apiError } from "../api"
import EmailField from "./EmailField"

export default function ReviewPanel({ drafts, meta, onDone, onBack }) {
  const [cards, setCards] = useState(
    drafts.map((d, i) => ({
      ...d,
      id: i,
      include: Boolean(d.email),
      feedback: "",
      feedbackOpen: false,
      regenerating: false,
      error: "",
    }))
  )
  const [sending, setSending] = useState(false)
  const [sendError, setSendError] = useState("")

  const patch = (id, changes) =>
    setCards(cs => cs.map(c => (c.id === id ? { ...c, ...changes } : c)))

  const includedCount = cards.filter(c => c.include).length

  const regenerate = async (card) => {
    if (!card.feedback.trim()) {
      patch(card.id, { error: "Add a note so the agent knows what to change." })
      return
    }
    patch(card.id, { regenerating: true, error: "" })
    try {
      const res = await client.post("/regenerate", {
        job_title: meta.job_title,
        candidate_experience: meta.candidate_experience,
        groq_api_key: meta.groq_api_key,
        name: card.name,
        extracted_info: card.extracted_info,
        previous_letter: card.cover_letter,
        feedback: card.feedback,
      })
      patch(card.id, {
        cover_letter: res.data.cover_letter,
        feedback: "",
        feedbackOpen: false,
        regenerating: false,
      })
    } catch (err) {
      patch(card.id, { regenerating: false, error: apiError(err, "Failed to regenerate.") })
    }
  }

  const handleSend = async () => {
    setSendError("")
    const toSend = cards.filter(c => c.include)
    if (toSend.length === 0) {
      setSendError("Include at least one letter to send.")
      return
    }
    const missing = toSend.find(c => !c.email.trim())
    if (missing) {
      setSendError(`Add an email for ${missing.name}, or uncheck it.`)
      return
    }
    const bad = toSend.find(c => c.email_status === "invalid")
    if (bad) {
      setSendError(`${bad.name}'s address won't deliver. Fix it or uncheck it before sending.`)
      return
    }

    setSending(true)
    try {
      const res = await client.post("/send-emails", {
        gmail_address: meta.gmail_address,
        gmail_app_password: meta.gmail_app_password,
        job_title: meta.job_title,
        items: toSend.map(c => ({
          name: c.name,
          email: c.email,
          cover_letter: c.cover_letter,
        })),
      })
      onDone({
        job_title: meta.job_title,
        timestamp: new Date().toLocaleString(),
        results: res.data.results.map(r => {
          const card = toSend.find(c => c.name === r.name)
          return { ...r, cover_letter: card ? card.cover_letter : "" }
        }),
      })
    } catch (err) {
      setSendError(apiError(err, "Failed to send emails."))
    } finally {
      setSending(false)
    }
  }

  return (
    <section className="card">
      <div className="card-header spaced">
        <div>
          <p className="eyebrow">Step 3 · Review &amp; send</p>
          <h2>Check each letter before it goes out</h2>
        </div>
        <button onClick={onBack} className="button button-tertiary">← Back</button>
      </div>

      <p className="lead">
        {cards.length} letter{cards.length === 1 ? "" : "s"} drafted. Edit the recipient, regenerate with feedback,
        or uncheck any you're not ready to send.
      </p>

      <div className="draft-list">
        {cards.map(card => (
          <article key={card.id} className={card.include ? "draft-card" : "draft-card muted"}>
            <div className="draft-top">
              <label className="draft-include">
                <input
                  type="checkbox"
                  checked={card.include}
                  onChange={e => patch(card.id, { include: e.target.checked })}
                />
                <span className="draft-name">{card.name}</span>
              </label>
              <button
                className="button button-secondary button-sm"
                onClick={() => navigator.clipboard.writeText(card.cover_letter)}
              >
                Copy
              </button>
            </div>

            <div className="draft-email">
              <span>To</span>
              <EmailField
                value={card.email}
                website={card.website}
                status={card.email_status}
                note={card.email_note}
                onChange={v => patch(card.id, { email: v, email_status: "unknown" })}
                onStatus={s => patch(card.id, { email_status: s.status, email_note: s.note })}
              />
            </div>

            {card.extracted_info && (
              <details className="detail-card">
                <summary>Role details the agent found</summary>
                <pre>{card.extracted_info}</pre>
              </details>
            )}

            <pre className="letter-preview">{card.cover_letter}</pre>

            {card.error && <p className="form-error">{card.error}</p>}

            {card.feedbackOpen ? (
              <div className="feedback-box">
                <textarea
                  className="textarea-input"
                  rows={3}
                  value={card.feedback}
                  onChange={e => patch(card.id, { feedback: e.target.value })}
                  placeholder="e.g. Make it shorter and mention my computer-vision work."
                />
                <div className="button-row">
                  <button
                    className="button button-primary button-sm"
                    disabled={card.regenerating}
                    onClick={() => regenerate(card)}
                  >
                    {card.regenerating ? "Regenerating..." : "Regenerate"}
                  </button>
                  <button
                    className="button button-tertiary button-sm"
                    onClick={() => patch(card.id, { feedbackOpen: false, error: "" })}
                  >
                    Cancel
                  </button>
                </div>
              </div>
            ) : (
              <button
                className="button button-secondary button-sm draft-regen"
                onClick={() => patch(card.id, { feedbackOpen: true })}
              >
                Regenerate with feedback
              </button>
            )}
          </article>
        ))}
      </div>

      {sendError && <p className="form-error">{sendError}</p>}

      <button
        onClick={handleSend}
        disabled={sending}
        className="button button-primary button-full"
      >
        {sending
          ? "Sending..."
          : `Send ${includedCount} email${includedCount === 1 ? "" : "s"}`}
      </button>
    </section>
  )
}
