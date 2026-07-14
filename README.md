# Job Agent

An autonomous job-application assistant. Describe the kind of companies you want,
and an AI agent finds real companies that are **hiring** for your role and have a
**verified** contact email, drafts a tailored cover letter for each, and sends it
after you review it.

- **Backend** — FastAPI + a LangChain/Groq tool-calling agent (`backend/`)
- **Frontend** — React + Vite (`frontend/`)
- **Keys** — each user supplies their own Groq, Tavily, and Gmail credentials in the UI

---

## Run locally

The `backend/venv` folder is a **conda env** (its `python.exe` is at the root, not
in `Scripts/`). Use it directly, or make your own venv and `pip install -r backend/requirements.txt`.

**Backend** (from `backend/`):
```bash
./venv/python.exe -u -m uvicorn main:app --host 127.0.0.1 --port 8000
```

**Frontend** (from `frontend/`):
```bash
npm install
npm run dev
```

Open http://127.0.0.1:5173, click **Credentials**, add your keys, and search.

---

## Deploy for free (Render)

Both the backend and frontend run on Render's free tier.

### 1. Push to GitHub
```bash
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/<you>/<repo>.git
git push -u origin main
```
> `.gitignore` already excludes `backend/.env`, `node_modules`, and the conda env,
> so **no secrets or bulk files are pushed**.

### 2. Deploy on Render — the easy way (Blueprint)
1. Go to [render.com](https://render.com) → sign in with GitHub.
2. **New ▸ Blueprint**, pick this repo. Render reads `render.yaml` and creates
   both services (`jobagent-backend` + `jobagent-frontend`).
3. Click **Apply**. Wait for both to build (a few minutes).
4. Open the frontend URL Render gives you and use the app.

### 2b. Or the manual way (if you prefer clicking)
**Backend** — New ▸ Web Service ▸ this repo:
- Root Directory: `backend`
- Runtime: Python 3
- Build: `pip install -r requirements.txt`
- Start: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Plan: Free → **Create**. Copy its URL (e.g. `https://jobagent-backend.onrender.com`).

**Frontend** — New ▸ Static Site ▸ this repo:
- Root Directory: `frontend`
- Build: `npm install && npm run build`
- Publish Directory: `dist`
- Environment variable: `VITE_API_URL` = the backend URL you copied → **Create**.

### Notes
- The free backend **sleeps after ~15 min idle**; the first request after that
  takes ~50s to wake up. Later requests are normal speed.
- Users still enter their own keys in the app — you don't put any secrets on Render.
- Agent searches take 30–60s (several web searches + verification), which is why
  the backend is a normal web service, not a serverless function.
