"""Autonomous tool-calling agent for company discovery.

Unlike the old scripted pipeline (search -> extract -> lookup, in a fixed
order), this gives the LLM a set of tools and lets *it* decide what to do:
which queries to run, how many times, which companies are worth keeping, when
to look up an email, and when it has gathered enough. That reasoning loop —
model proposes a tool call, we execute it, feed the result back, repeat — is
what makes this a real agent rather than a script.

A human still approves every letter before it is sent; autonomy covers the
research, not the irreversible action.
"""

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor

from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage

try:
    from langchain_groq import ChatGroq
except Exception:
    ChatGroq = None

from agent.nodes import _truncate, discover_companies, get_llm, _call_llm, _parse_json_array, _no_dashes
from agent.prompts import DISCOVER_COMPANIES_PROMPT
from tools.search import search_companies, search_hr_email, check_vacancy
from tools.verify import verify_email

# The agent's reasoning loop runs on a fast, high-throughput model (Groq's
# free tier gives llama-3.1-8b-instant a far larger tokens/min budget than
# the 120b model). Cover-letter *writing* still uses the stronger model in
# agent.nodes, where quality matters and calls are one-shot.
AGENT_MODEL = "llama-3.1-8b-instant"


AGENT_SYSTEM_PROMPT = """You are an autonomous job-search agent helping a candidate apply for {job_title} positions.

Your goal: find companies that match the user's description AND are hiring — i.e. they have open vacancies, a careers page, or job openings for {job_title} or related roles. Aim to record 8 to 12 candidates so enough survive contact verification.

Tools:
- search_web(query): search the internet for companies. One search usually returns several companies.
- record_company(name, description, website): save a matching company. Its contact email is found and verified automatically — you don't look it up yourself. ALWAYS pass the company's website domain when you know it, so the email can be verified.

How to work efficiently (you have a limited token budget):
1. Search with hiring-focused queries, e.g. add words like "careers", "hiring", "jobs", "{job_title} vacancy" to the user's description.
2. Read the results and identify real, specific companies that appear to be hiring.
3. Record every good match by emitting multiple record_company calls together in the SAME turn. Include each company's website.
4. Search again with a different angle if you have fewer than 8 candidates.
5. When you have recorded 8 to 12 companies, reply with the single word DONE.

Rules:
- Only record real, specific companies that plausibly have openings. Never record placeholders or the search phrase itself.
- Give each company a one-line description of the role/why it matches.
- Keep tool arguments as simple plain text. Do NOT put quotation marks or special characters inside argument values."""


def _invoke_with_backoff(bound, messages, retries: int = 6):
    """Invoke a tool-bound model, retrying on Groq rate limits (8000 TPM free tier)."""
    delay = 4.0
    for attempt in range(retries):
        try:
            return bound.invoke(messages)
        except Exception as e:
            msg = str(e)
            is_rate = getattr(e, "status_code", None) == 429 or "429" in msg or "rate_limit" in msg.lower()
            if not is_rate or attempt == retries - 1:
                raise
            m = re.search(r"try again in ([\d.]+)s", msg)
            wait = (float(m.group(1)) + 1.0) if m else delay
            print(f"[agent] rate limited — waiting {wait:.1f}s (attempt {attempt + 1}/{retries})")
            time.sleep(wait)
            delay = min(delay * 2, 30.0)
    raise RuntimeError("agent retries exhausted")


def run_discovery_agent(
    query: str,
    groq_api_key: str,
    job_title: str = "",
    tavily_api_key: str = "",
    max_steps: int = 16,
) -> tuple:
    """Run the autonomous discovery agent. Returns (companies, trace).

    `trace` is the sequence of actions the agent took, so the UI can show what
    it actually did. Falls back to the scripted discovery if tool-calling isn't
    available (e.g. no real LLM) or the agent finds nothing."""
    # Build the fast tool-calling model for the agent loop.
    agent_llm = None
    if ChatGroq is not None and groq_api_key:
        try:
            agent_llm = ChatGroq(model=AGENT_MODEL, api_key=groq_api_key, temperature=0)
        except Exception as e:
            print(f"[agent] could not init agent model: {e}")
            agent_llm = None

    # Tool-calling needs a real Groq model; fall back to scripted otherwise.
    if agent_llm is None:
        companies = discover_companies(query, groq_api_key, job_title, tavily_api_key)
        return companies, [{"tool": "fallback", "input": "scripted discovery (no tool-calling LLM)"}]

    recorded = []
    trace = []
    searched = {}                       # query -> extracted companies (blocks repeats)
    strong_llm = get_llm(groq_api_key)  # capable model, used to read messy search results

    @tool
    def search_web(query: str) -> str:
        """Search the internet for companies matching a description. Returns a clean numbered list of companies."""
        key = (query or "").strip().lower()
        if key in searched:
            return ("You already searched that. Do NOT search again — call record_company "
                    "for each company already listed above that fits.")
        trace.append({"tool": "search_web", "input": query})
        raw = search_companies(query, api_key=tavily_api_key)
        # Use the strong model to pull real company names out of the (listicle-style) results.
        try:
            content = _call_llm(strong_llm, DISCOVER_COMPANIES_PROMPT.format(
                query=query, search_results=_truncate(raw, 4500)))
            found = _parse_json_array(content)
        except Exception as e:
            print(f"[agent] extraction error: {e}")
            found = []
        searched[key] = found
        if not found:
            return "No clear companies in those results. Try a more specific query."
        lines = [
            f"{i+1}. {c.get('name','')} ({c.get('website','')}): {c.get('description','')}"
            for i, c in enumerate(found) if c.get("name")
        ]
        return ("Companies found (call record_company for each good match):\n" + "\n".join(lines))

    @tool
    def record_company(name: str, description: str, website: str = "") -> str:
        """Save a matching company you want to keep. Contact email is looked up afterwards."""
        name = (name or "").strip()
        if not name or name.lower() in {c["name"].lower() for c in recorded}:
            return f"Skipped (empty or duplicate). You have {len(recorded)} companies."
        recorded.append({
            "name": name,
            "description": (description or "").strip(),
            "website": (website or "").strip(),
        })
        trace.append({"tool": "record_company", "input": name})
        return f"Recorded {name}. You have {len(recorded)} companies."

    tools = [search_web, record_company]
    tool_map = {t.name: t for t in tools}
    bound = agent_llm.bind_tools(tools)

    messages = [
        SystemMessage(content=AGENT_SYSTEM_PROMPT.format(job_title=job_title or "the role")),
        HumanMessage(content=f"Find companies matching this description: {query}"),
    ]

    bad_json_retries = 0
    for step in range(max_steps):
        print(f"[agent] step {step + 1}: thinking... ({len(recorded)} recorded so far)")
        try:
            resp = _invoke_with_backoff(bound, messages)
        except Exception as e:
            msg = str(e)
            # gpt-oss on Groq sometimes emits malformed tool-call JSON — nudge and retry.
            if ("tool_use_failed" in msg or "Failed to parse tool call" in msg) and bad_json_retries < 4:
                bad_json_retries += 1
                print(f"[agent] malformed tool call — nudging model (retry {bad_json_retries})")
                messages.append(HumanMessage(
                    content="Your last tool call had invalid arguments. Retry it with plain, simple text and no quotation marks inside the values."
                ))
                continue
            raise

        messages.append(resp)

        tool_calls = getattr(resp, "tool_calls", None) or []
        if not tool_calls:
            break  # agent decided it's finished

        for tc in tool_calls:
            fn = tool_map.get(tc["name"])
            try:
                out = fn.invoke(tc["args"]) if fn else f"Unknown tool: {tc['name']}"
            except Exception as e:
                out = f"Tool error: {e}"
            messages.append(ToolMessage(content=str(out), tool_call_id=tc["id"]))

        if len(recorded) >= 12:
            break

    # Safety net: if the agent came back empty, use the scripted path.
    if not recorded:
        print("[agent] recorded nothing — falling back to scripted discovery")
        recorded = discover_companies(query, groq_api_key, job_title, tavily_api_key)
        trace.append({"tool": "fallback", "input": "scripted discovery"})

    # Enrich each company IN PARALLEL — find + verify a contact email AND check
    # for an open vacancy. These are the slow, network-bound steps, so we run
    # them off the (sequential) agent loop.
    recorded = recorded[:14]

    def _enrich(c):
        c["description"] = _no_dashes(c.get("description", ""))
        website = c.get("website", "")
        # Contact email + deliverability.
        if "email_status" not in c:  # scripted fallback already did this
            try:
                c["email"] = search_hr_email(c["name"], job_title, website=website, api_key=tavily_api_key) or ""
            except Exception as e:
                print(f"[agent] email lookup error for {c['name']}: {e}")
                c["email"] = ""
            v = verify_email(c["email"], website)
            c["email_status"] = v["status"]
            c["email_note"] = v["note"]
        # Open vacancy for the role?
        try:
            vac = check_vacancy(c["name"], job_title, website=website, api_key=tavily_api_key)
        except Exception as e:
            print(f"[agent] vacancy check error for {c['name']}: {e}")
            vac = {"offering": False, "source": ""}
        c["offering"] = vac["offering"]
        c["vacancy_source"] = vac["source"]
        return c

    if recorded:
        with ThreadPoolExecutor(max_workers=8) as pool:
            recorded = list(pool.map(_enrich, recorded))

    # Keep only companies that are BOTH offering the role AND have a deliverable,
    # domain-matched email. The user asked for verified companies actively hiring.
    verified = [c for c in recorded if c.get("email_status") == "ok" and c.get("offering")]
    trace.append({
        "tool": "verify_filter",
        "input": f"kept {len(verified)} hiring + verified of {len(recorded)} found",
    })
    print(f"[agent] finished: {len(verified)} hiring+verified of {len(recorded)} recorded, {len(trace)} actions")
    return verified, trace
