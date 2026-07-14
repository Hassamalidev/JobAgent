"""Lightweight recipient-email verification.

We can never be 100% sure an address exists without sending, but we can catch
the common failure modes before an application goes out:

  * malformed addresses
  * domains that can't receive mail at all (no MX / don't resolve)
  * addresses whose domain doesn't match the company's own website
    (a strong hint the scraped address belongs to someone else)
"""

import re
import socket

try:
    import dns.resolver
except Exception:  # dnspython not available — fall back to plain DNS
    dns = None

EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+\-]+@([a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})$")

GENERIC_LOCAL_PARTS = {
    "info", "contact", "admin", "sales", "hr", "hello", "careers",
    "jobs", "support", "team", "office", "recruitment", "hiring", "career",
}

_domain_cache = {}


def _domain_of(value: str) -> str:
    """Extract a bare domain from a URL or leave a plain domain as-is."""
    if not value:
        return ""
    value = value.strip().lower()
    value = re.sub(r"^https?://", "", value)
    value = value.split("/")[0]
    value = value.split("@")[-1]
    if value.startswith("www."):
        value = value[4:]
    return value


def _domain_status(domain: str) -> str:
    """Return 'mx' (has a mail server), 'resolve' (exists, no MX found) or
    'none' (does not resolve). Cached per process."""
    if domain in _domain_cache:
        return _domain_cache[domain]

    status = "none"
    try:
        if dns is not None:
            try:
                answers = dns.resolver.resolve(domain, "MX", lifetime=5)
                if len(answers) > 0:
                    status = "mx"
            except Exception:
                status = "none"
        if status == "none":
            try:
                socket.gethostbyname(domain)
                status = "resolve"
            except Exception:
                status = "none"
    except Exception:
        status = "none"

    _domain_cache[domain] = status
    return status


def verify_email(email: str, website: str = "") -> dict:
    """Return {status, note}. status is one of:
    ok | risky | invalid | empty."""
    email = (email or "").strip()
    if not email:
        return {"status": "empty", "note": "No email address yet."}

    m = EMAIL_RE.match(email)
    if not m:
        return {"status": "invalid", "note": "Not a valid email format."}

    domain = m.group(1).lower()
    local = email.split("@")[0].lower()

    dstat = _domain_status(domain)
    if dstat == "none":
        return {
            "status": "invalid",
            "note": f"'{domain}' can't be found, so it won't receive mail.",
        }

    site_domain = _domain_of(website)
    matches_site = bool(site_domain) and (
        site_domain == domain
        or domain.endswith("." + site_domain)
        or site_domain.endswith("." + domain)
    )

    if site_domain and not matches_site:
        return {
            "status": "risky",
            "note": f"Domain doesn't match the company site ({site_domain}). Double-check this belongs to them.",
        }

    if dstat == "resolve":
        return {
            "status": "risky",
            "note": "Domain exists but no mail server was detected, so delivery may fail.",
        }

    if local in GENERIC_LOCAL_PARTS:
        return {"status": "ok", "note": "Deliverable domain. General inbox (may be a shared mailbox)."}

    return {"status": "ok", "note": "Format valid and domain can receive mail."}
