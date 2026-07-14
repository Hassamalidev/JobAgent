---
title: JobAgent Backend
emoji: 🤖
colorFrom: green
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
---

# JobAgent Backend

FastAPI backend for JobAgent — an autonomous job-application agent.
Runs the discovery agent, cover-letter drafting, email verification, and sending.

Main repository: https://github.com/Hassamalidev/JobAgent

This Space is deployed from the `backend/` folder of that repo. Users supply
their own Groq, Tavily, and Gmail keys in the frontend, so no secrets live here.
