try:
    from tavily import TavilyClient
except Exception:
    TavilyClient = None

from dotenv import load_dotenv
import os

load_dotenv()

# Default env key (used when the caller doesn't pass one in).
_TAVILY_KEY = os.getenv("TAVILY_API_KEY")


def get_client(api_key: str = ""):
    """Build a Tavily client from the given key, or fall back to the env key.
    Returns None if no usable key/library is available (callers then mock)."""
    key = (api_key or "").strip() or _TAVILY_KEY
    if not TavilyClient or not key:
        return None
    try:
        return TavilyClient(api_key=key)
    except Exception:
        return None


def search_job(job_title: str, company: str, api_key: str = "") -> dict:
    client = get_client(api_key)
    # If Tavily is not available, return a minimal mocked response so the app can run locally
    if not client:
        sample = {
            "job_title": job_title,
            "company": company,
            "job_data": [
                {"title": f"{job_title} - Source A", "content": "Requirements: Python, communication. Responsibilities include..."}
            ],
            "company_data": [
                {"title": f"About {company}", "content": "Company focuses on innovation and collaboration."}
            ]
        }
        return sample

    query = f"{job_title} job requirements skills responsibilities"
    if company:
        query = f"{job_title} at {company} job requirements skills responsibilities"

    job_results = client.search(
        query=query,
        search_depth="advanced",
        max_results=5
    )

    company_results = client.search(
        query=f"{company} company culture values mission",
        search_depth="basic",
        max_results=3
    )

    return {
        "job_title": job_title,
        "company": company,
        "job_data": job_results.get("results", []),
        "company_data": company_results.get("results", [])
    }


def search_companies(query: str, api_key: str = "") -> str:
    """Search the web for companies matching a free-form description and return
    the raw results as a single text blob for an LLM to extract from."""
    client = get_client(api_key)
    if not client:
        # Mocked results so the flow can run locally without a Tavily key.
        return (
            f"[Source 1]: Tech companies matching '{query}'\n"
            "Several firms in this space include Acme AI (machine learning consultancy), "
            "Nimbus Labs (app development studio), and DataForge (analytics platform).\n"
        )

    results = client.search(query=query, search_depth="advanced", max_results=8)

    lines = []
    for i, r in enumerate(results.get("results", []), 1):
        lines.append(f"[Source {i}]: {r.get('title', '')}")
        lines.append(r.get("url", ""))
        lines.append(r.get("content", ""))
        lines.append("")
    return "\n".join(lines)


def search_hr_email(company: str, job_title: str, website: str = "", api_key: str = "") -> str:
    client = get_client(api_key)
    # If no client available, return None so the flow can continue
    if not client:
        return None

    import re
    from tools.verify import _domain_of

    site_domain = _domain_of(website)
    junk = [
        "noreply", "no-reply", "donotreply", "example", "test",
        "@website.com", "@domain.com", "@email.com", "@company.com",
        "@yourcompany", "@sentry", "@wixpress", "@2x", "@3x",
    ]

    # When we know the company's own domain, look there first — an email on the
    # company's website domain is the one that verifies as "deliverable".
    queries = []
    if site_domain:
        queries.append(f"{company} careers apply contact email {site_domain}")
    queries.append(f"{company} careers job openings apply email contact")

    other = []  # deliverable-looking emails that aren't on the company domain
    for query in queries:
        try:
            results = client.search(query=query, search_depth="advanced", max_results=5)
        except Exception:
            continue
        for result in results.get("results", []):
            content = result.get("content", "") + " " + result.get("url", "")
            emails = re.findall(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", content)
            for e in emails:
                if any(x in e.lower() for x in junk):
                    continue
                dom = e.split("@")[-1].lower()
                if site_domain and (dom == site_domain or dom.endswith("." + site_domain)):
                    return e  # exact company-domain match — best possible
                other.append(e)

    # No company-domain email found; fall back to the best other deliverable one.
    return other[0] if other else None


JOB_BOARD_HINTS = [
    "linkedin.com/jobs", "indeed.", "rozee.pk", "glassdoor.", "lever.co",
    "greenhouse.io", "workable.com", "bamboohr.com", "smartrecruiters",
    "/careers", "/career", "/jobs", "careers.", "jobs.", "boards.",
]
HIRING_WORDS = [
    "hiring", "apply now", "we are hiring", "we're hiring", "job opening",
    "open position", "open role", "vacancy", "vacancies", "now hiring",
    "current opening", "join our team", "apply for", "job description",
]


def check_vacancy(company: str, job_title: str, website: str = "", api_key: str = "") -> dict:
    """Check whether a company appears to have an open vacancy for `job_title`.
    Returns {offering: bool, source: url}. Best-effort, based on live search."""
    client = get_client(api_key)
    if not client:
        # Can't verify offline — don't over-filter in local/mock mode.
        return {"offering": True, "source": ""}

    import re
    title_tokens = [t for t in re.findall(r"[a-zA-Z]+", job_title.lower()) if len(t) > 2]

    try:
        results = client.search(
            query=f"{company} {job_title} job opening careers apply hiring",
            search_depth="advanced",
            max_results=5,
        )
    except Exception:
        return {"offering": False, "source": ""}

    for r in results.get("results", []):
        url = (r.get("url", "") or "").lower()
        text = ((r.get("title", "") or "") + " " + (r.get("content", "") or "")).lower()
        on_board = any(h in url for h in JOB_BOARD_HINTS)
        has_title = any(t in text for t in title_tokens) if title_tokens else True
        has_hiring = any(w in text for w in HIRING_WORDS)
        # A job-board/careers URL mentioning the role, or clear hiring language
        # alongside the role, counts as an active vacancy.
        if has_title and (on_board or has_hiring):
            return {"offering": True, "source": r.get("url", "")}

    return {"offering": False, "source": ""}


def format_search_results(search_output: dict) -> str:
    lines = []

    lines.append(f"Job Title: {search_output['job_title']}")
    lines.append(f"Company: {search_output['company']}")

    lines.append("\n--- Job Requirements & Responsibilities ---")
    for i, result in enumerate(search_output["job_data"], 1):
        lines.append(f"\n[Source {i}]: {result.get('title', '')}")
        lines.append(result.get("content", ""))

    lines.append("\n--- Company Info ---")
    for i, result in enumerate(search_output["company_data"], 1):
        lines.append(f"\n[Source {i}]: {result.get('title', '')}")
        lines.append(result.get("content", ""))

    return "\n".join(lines)