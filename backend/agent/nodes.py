try:
    from langchain_groq import ChatGroq
    from langchain_core.messages import HumanMessage
except Exception:
    ChatGroq = None
    # Minimal HumanMessage stand-in
    class HumanMessage:
        def __init__(self, content: str):
            self.content = content

from dotenv import load_dotenv
from concurrent.futures import ThreadPoolExecutor
import json
import re
import time

from tools.search import (
    search_job,
    format_search_results,
    search_hr_email,
    search_companies,
)
from tools.verify import verify_email
from agent.prompts import (
    COVER_LETTER_PROMPT,
    EXTRACT_PROMPT,
    REGENERATE_PROMPT,
    DISCOVER_COMPANIES_PROMPT,
)

load_dotenv()


# Dummy LLM used when provider libs are unavailable
class _DummyResponse:
    def __init__(self, content: str):
        self.content = content


class _DummyLLM:
    def __init__(self, *args, **kwargs):
        pass

    def invoke(self, messages):
        # Compose a simple echo-style response to allow the app to progress
        prompt_text = ""
        if messages and isinstance(messages, (list, tuple)):
            try:
                prompt_text = " ".join([m.content for m in messages if hasattr(m, "content")])
            except Exception:
                prompt_text = str(messages)

        # Return a short deterministic response depending on prompt
        if "Extract" in prompt_text or "Extracted Info" in prompt_text or "Extract" in prompt_text:
            return _DummyResponse("Role summary: Sample role.\n- Required skills: Python, communication\n- Nice-to-have: Docker\n- Responsibilities: Build features\n")
        if "Cover Letter:" in prompt_text or "cover letter" in prompt_text.lower():
            return _DummyResponse("Dear Hiring Manager,\n\nI am excited to apply...\n\nSincerely, Candidate")

        # Default fallback
        return _DummyResponse("[dummy response]")


def get_llm(groq_api_key: str):
    # If ChatGroq not available or no key provided, return a dummy LLM so flows can run locally
    if ChatGroq and groq_api_key:
        try:
            return ChatGroq(
                model="openai/gpt-oss-120b",
                api_key=groq_api_key,
                temperature=0.7
            )
        except Exception:
            return _DummyLLM()

    return _DummyLLM()


def make_initial_state(
    job_title: str,
    company: str,
    experience: str,
    groq_api_key: str,
    gmail_address: str,
    gmail_app_password: str
) -> dict:
    return {
        "job_title": job_title,
        "company": company,
        "candidate_experience": experience,
        "groq_api_key": groq_api_key,
        "gmail_address": gmail_address,
        "gmail_app_password": gmail_app_password,
        "recipient_email": "",
        "raw_search_data": "",
        "extracted_info": "",
        "cover_letter": "",
        "feedback": "",
        "action": "",
        "status": "running"
    }


def search_node(state: dict) -> dict:
    print("[search_node] Searching for job info...")
    results = search_job(state["job_title"], state["company"])
    formatted = format_search_results(results)
    state["raw_search_data"] = formatted

    print("[search_node] Searching for HR email...")
    email = search_hr_email(state["company"], state["job_title"])
    state["recipient_email"] = email
    print(f"[search_node] Email found: {email}")

    state["status"] = "searching"
    return state


def extract_node(state: dict) -> dict:
    print("[extract_node] Extracting structured info...")
    llm = get_llm(state["groq_api_key"])
    prompt = EXTRACT_PROMPT.format(raw_search_data=state["raw_search_data"])
    response = llm.invoke([HumanMessage(content=prompt)])
    state["extracted_info"] = response.content
    state["status"] = "extracting"
    return state


def write_node(state: dict) -> dict:
    print("[write_node] Writing cover letter...")
    llm = get_llm(state["groq_api_key"])

    if state.get("feedback") and state.get("cover_letter"):
        prompt = REGENERATE_PROMPT.format(
            previous_letter=state["cover_letter"],
            feedback=state["feedback"],
            job_info=state["extracted_info"],
            candidate_experience=state["candidate_experience"]
        )
    else:
        prompt = COVER_LETTER_PROMPT.format(
            job_info=state["extracted_info"],
            candidate_experience=state["candidate_experience"]
        )

    response = llm.invoke([HumanMessage(content=prompt)])
    state["cover_letter"] = response.content
    state["status"] = "awaiting_review"
    return state


def send_node(state: dict) -> dict:
    print("[send_node] Sending email...")
    from tools.email_sender import send_email

    if not state["recipient_email"]:
        print("[send_node] No email found.")
        state["status"] = "failed_no_email"
        return state

    success = send_email(
        to=state["recipient_email"],
        subject=f"Application for {state['job_title']} at {state['company']}",
        body=state["cover_letter"],
        gmail_address=state["gmail_address"],
        gmail_app_password=state["gmail_app_password"]
    )

    state["status"] = "sent" if success else "failed"
    return state


def human_review_node(state: dict) -> dict:
    # No-op checkpoint. The graph interrupts *before* this node so the API can
    # surface the cover letter for human review. When resumed, the caller has
    # already set `action` (approve/reject) via update_state, and this node
    # simply passes control to review_router.
    print(f"[human_review_node] action={state.get('action')!r}")
    return state


def review_router(state: dict) -> str:
    if state.get("action") == "approve":
        return "send"
    else:
        return "rewrite"


# ==================================================================
# Multi-company workflow helpers (stateless — used by the API layer)
# ==================================================================

def _call_llm(llm, prompt: str, retries: int = 6) -> str:
    """Invoke the LLM with retry/backoff on rate limits (Groq free tier is
    8000 TPM). Respects the 'try again in Xs' hint when present."""
    delay = 4.0
    for attempt in range(retries):
        try:
            return llm.invoke([HumanMessage(content=prompt)]).content
        except Exception as e:
            msg = str(e)
            is_rate = getattr(e, "status_code", None) == 429 or "429" in msg or "rate_limit" in msg.lower()
            if not is_rate or attempt == retries - 1:
                raise
            m = re.search(r"try again in ([\d.]+)s", msg)
            wait = (float(m.group(1)) + 1.0) if m else delay
            print(f"[llm] rate limited — waiting {wait:.1f}s (attempt {attempt + 1}/{retries})")
            time.sleep(wait)
            delay = min(delay * 2, 30.0)
    raise RuntimeError("LLM retries exhausted")


def _truncate(text: str, limit: int = 3500) -> str:
    """Cap text length to keep token usage under the free-tier TPM ceiling."""
    if text and len(text) > limit:
        return text[:limit] + "\n...[truncated]"
    return text


def _no_dashes(text: str) -> str:
    """Strip em/en dashes from generated text — they read as an 'AI tell'.
    ' — ' becomes ', ' and any bare long dash becomes a hyphen."""
    if not text:
        return text
    for sep in (" — ", " – ", " — ", " –"):
        text = text.replace(sep, ", ")
    return text.replace("—", "-").replace("–", "-")


def _parse_json_array(text: str) -> list:
    """Best-effort extraction of a JSON array from an LLM response."""
    if not text:
        return []
    # Strip markdown fences if the model added them anyway.
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    # Grab the outermost [...] span.
    start, end = text.find("["), text.rfind("]")
    if start != -1 and end != -1 and end > start:
        text = text[start:end + 1]
    try:
        data = json.loads(text)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def discover_companies(query: str, groq_api_key: str, job_title: str = "", tavily_api_key: str = "") -> list:
    """Search the web for companies matching `query`, have the LLM extract a
    structured list, then look up a contact email for each (in parallel)."""
    print(f"[discover] query={query!r}")
    raw = search_companies(query, api_key=tavily_api_key)

    llm = get_llm(groq_api_key)
    prompt = DISCOVER_COMPANIES_PROMPT.format(query=query, search_results=_truncate(raw, 4500))
    content = _call_llm(llm, prompt)
    companies = _parse_json_array(content)

    # Normalise + de-duplicate by lowercased name, dropping non-company junk
    # (e.g. the search query echoed back as a "company").
    seen, cleaned = set(), []
    for c in companies:
        if not isinstance(c, dict):
            continue
        name = str(c.get("name", "")).strip()
        low = name.lower()
        if not name or low in seen:
            continue
        # Skip descriptive phrases that aren't real company names.
        words = low.split()
        looks_like_query = (
            low in query.lower()
            or any(w in low for w in ("companies", "company in", "startups in", "firms in"))
            or len(words) > 6
        )
        if looks_like_query:
            print(f"[discover] dropping non-company entry: {name!r}")
            continue
        seen.add(low)
        cleaned.append({
            "name": name,
            "description": str(c.get("description", "")).strip(),
            "website": str(c.get("website", "")).strip(),
            "email": "",
        })

    # Look up emails concurrently (each call is network-bound), then verify.
    def _find_email(company):
        try:
            company["email"] = search_hr_email(
                company["name"], job_title,
                website=company.get("website", ""), api_key=tavily_api_key
            ) or ""
        except Exception as e:
            print(f"[discover] email lookup failed for {company['name']}: {e}")
            company["email"] = ""
        v = verify_email(company["email"], company.get("website", ""))
        company["email_status"] = v["status"]
        company["email_note"] = v["note"]
        return company

    if cleaned:
        with ThreadPoolExecutor(max_workers=5) as pool:
            cleaned = list(pool.map(_find_email, cleaned))

    print(f"[discover] found {len(cleaned)} companies")
    return cleaned


def draft_for_company(
    job_title: str,
    candidate_experience: str,
    company: dict,
    groq_api_key: str,
    tavily_api_key: str = "",
) -> dict:
    """Research a single company's role and write a tailored cover letter."""
    name = company.get("name", "")
    print(f"[draft] {name}")
    llm = get_llm(groq_api_key)

    # Light role research to ground the letter; fall back to the discovery blurb.
    try:
        raw = format_search_results(search_job(job_title, name, api_key=tavily_api_key))
    except Exception as e:
        print(f"[draft] search_job failed for {name}: {e}")
        raw = f"Company: {name}\n{company.get('description', '')}"

    extracted = _call_llm(
        llm, EXTRACT_PROMPT.format(raw_search_data=_truncate(raw))
    )

    letter = _call_llm(llm, COVER_LETTER_PROMPT.format(
        job_info=_truncate(extracted, 2500),
        candidate_experience=candidate_experience,
    ))

    v = verify_email(company.get("email", ""), company.get("website", ""))
    return {
        "name": name,
        "email": company.get("email", ""),
        "website": company.get("website", ""),
        "email_status": v["status"],
        "email_note": v["note"],
        "extracted_info": _no_dashes(extracted),
        "cover_letter": _no_dashes(letter),
    }


def draft_for_companies(
    job_title: str,
    candidate_experience: str,
    companies: list,
    groq_api_key: str,
    tavily_api_key: str = "",
) -> list:
    """Draft letters for several companies concurrently (modest pool to respect
    LLM rate limits)."""
    def _one(company):
        try:
            return draft_for_company(job_title, candidate_experience, company, groq_api_key, tavily_api_key)
        except Exception as e:
            print(f"[draft] failed for {company.get('name')}: {e}")
            return {
                "name": company.get("name", ""),
                "email": company.get("email", ""),
                "website": company.get("website", ""),
                "extracted_info": "",
                "cover_letter": f"(Failed to generate letter: {e})",
            }

    # Sequential on purpose: the Groq free tier (8000 TPM) can't sustain
    # several concurrent extract+write pairs. _call_llm handles any residual
    # rate-limit hits with backoff.
    return [_one(c) for c in companies]


def regenerate_letter(
    job_title: str,
    candidate_experience: str,
    extracted_info: str,
    previous_letter: str,
    feedback: str,
    groq_api_key: str,
) -> str:
    """Rewrite a single cover letter given reviewer feedback."""
    llm = get_llm(groq_api_key)
    prompt = REGENERATE_PROMPT.format(
        previous_letter=previous_letter,
        feedback=feedback,
        job_info=_truncate(extracted_info, 2500),
        candidate_experience=candidate_experience,
    )
    return _no_dashes(_call_llm(llm, prompt))