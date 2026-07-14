from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List

from agent.nodes import (
    draft_for_companies,
    regenerate_letter,
)
from agent.agent_core import run_discovery_agent
from tools.email_sender import send_email
from tools.verify import verify_email

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ----------------------------- models --------------------------------

class DiscoverRequest(BaseModel):
    job_title: str
    company_query: str
    groq_api_key: str
    tavily_api_key: str = ""


class CompanyIn(BaseModel):
    name: str
    email: str = ""
    website: str = ""
    description: str = ""


class DraftRequest(BaseModel):
    job_title: str
    candidate_experience: str
    groq_api_key: str
    tavily_api_key: str = ""
    companies: List[CompanyIn]


class RegenerateRequest(BaseModel):
    job_title: str
    candidate_experience: str
    groq_api_key: str
    name: str
    extracted_info: str
    previous_letter: str
    feedback: str


class VerifyRequest(BaseModel):
    email: str
    website: str = ""


class SendItem(BaseModel):
    name: str
    email: str
    cover_letter: str


class SendRequest(BaseModel):
    gmail_address: str
    gmail_app_password: str
    job_title: str
    items: List[SendItem]


# ----------------------------- routes --------------------------------

@app.get("/")
def root():
    return {"status": "Job Agent API is running"}


@app.post("/discover-companies")
def discover(req: DiscoverRequest):
    if not req.company_query.strip():
        raise HTTPException(status_code=400, detail="Describe the companies you want to target.")
    try:
        companies, trace = run_discovery_agent(
            query=req.company_query,
            groq_api_key=req.groq_api_key,
            job_title=req.job_title,
            tavily_api_key=req.tavily_api_key,
        )
        if not companies:
            raise HTTPException(
                status_code=422,
                detail="No companies with a verified (deliverable) contact email were found. "
                       "Try a broader or different description.",
            )
        return {"companies": companies, "agent_trace": trace}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/draft-letters")
def draft(req: DraftRequest):
    if not req.companies:
        raise HTTPException(status_code=400, detail="Select at least one company.")
    try:
        drafts = draft_for_companies(
            job_title=req.job_title,
            candidate_experience=req.candidate_experience,
            companies=[c.model_dump() for c in req.companies],
            groq_api_key=req.groq_api_key,
            tavily_api_key=req.tavily_api_key,
        )
        return {"drafts": drafts}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/regenerate")
def regenerate(req: RegenerateRequest):
    try:
        letter = regenerate_letter(
            job_title=req.job_title,
            candidate_experience=req.candidate_experience,
            extracted_info=req.extracted_info,
            previous_letter=req.previous_letter,
            feedback=req.feedback,
            groq_api_key=req.groq_api_key,
        )
        return {"cover_letter": letter}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/verify-email")
def verify(req: VerifyRequest):
    return verify_email(req.email, req.website)


@app.post("/send-emails")
def send_emails(req: SendRequest):
    if not req.items:
        raise HTTPException(status_code=400, detail="Nothing to send.")

    results = []
    for item in req.items:
        if not item.email.strip():
            results.append({"name": item.name, "email": item.email, "status": "failed_no_email"})
            continue
        try:
            ok = send_email(
                to=item.email,
                subject=f"Application for {req.job_title} at {item.name}",
                body=item.cover_letter,
                gmail_address=req.gmail_address,
                gmail_app_password=req.gmail_app_password,
            )
            results.append({
                "name": item.name,
                "email": item.email,
                "status": "sent" if ok else "failed",
            })
        except Exception as e:
            results.append({
                "name": item.name,
                "email": item.email,
                "status": f"failed: {e}",
            })

    return {"results": results}
