import axios from "axios"

// In production, set VITE_API_URL to your deployed backend URL (Render gives you
// one like https://jobagent-backend.onrender.com). Falls back to localhost for dev.
const RAW_API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"
export const API = /^https?:\/\//.test(RAW_API) ? RAW_API : `https://${RAW_API}`

export const client = axios.create({ baseURL: API })

export function apiError(err, fallback) {
  return err.response?.data?.detail || err.message || fallback
}

export async function verifyEmail(email, website = "") {
  try {
    const res = await client.post("/verify-email", { email, website })
    return res.data // { status, note }
  } catch {
    return { status: "unknown", note: "Couldn't verify right now." }
  }
}
