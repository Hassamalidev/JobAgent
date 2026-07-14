import { useState } from "react"
import { verifyEmail } from "../api"

const LABEL = {
  ok: "Looks deliverable",
  risky: "Check this",
  invalid: "Won't deliver",
  empty: "No email",
  unknown: "Unverified",
  checking: "Checking…",
}

export default function EmailField({
  value,
  website = "",
  status,
  note,
  onChange,
  onStatus,
  placeholder = "add an email address",
  compact = true,
}) {
  const [checking, setChecking] = useState(false)

  const runVerify = async () => {
    if (!value || !value.trim()) {
      onStatus?.({ status: "empty", note: "No email address yet." })
      return
    }
    setChecking(true)
    const res = await verifyEmail(value, website)
    setChecking(false)
    onStatus?.(res)
  }

  const shown = checking ? "checking" : (status || "unknown")

  return (
    <div className="emailfield">
      <div className="emailfield-row">
        <input
          className={`text-input ${compact ? "compact" : ""} email-input status-${shown}`}
          value={value}
          onChange={e => onChange(e.target.value)}
          onBlur={runVerify}
          placeholder={placeholder}
          type="email"
          spellCheck={false}
        />
        <span
          className={`email-badge badge-${shown}`}
          title={note || ""}
        >
          <span className="badge-dot" />
          {LABEL[shown] || "Unverified"}
        </span>
      </div>
      {note && shown !== "ok" && shown !== "checking" && (
        <p className="email-note">{note}</p>
      )}
    </div>
  )
}
