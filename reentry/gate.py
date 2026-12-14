"""Source rules enforced in code. Anything that fails is logged and dropped."""
import re
from urllib.parse import urlparse

import httpx

from .config import SOURCES_CFG, USER_AGENT

DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$", re.I)


class GateRejected(Exception):
    pass


def _host_allowed(url: str, source_type: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    domains = SOURCES_CFG["allowlist"].get(source_type) or []
    return any(host == d or host.endswith("." + d) for d in domains)


def verify_doi(doi: str) -> dict | None:
    """Confirm a DOI exists in Crossref and return basic metadata."""
    if not DOI_RE.match(doi):
        return None
    r = httpx.get(f"https://api.crossref.org/works/{doi}",
                  headers={"User-Agent": USER_AGENT}, timeout=30)
    if r.status_code != 200:
        return None
    m = r.json()["message"]
    parts = (m.get("issued") or {}).get("date-parts") or [[None]]
    return {"title": (m.get("title") or [None])[0],
            "publisher": m.get("publisher"), "year": parts[0][0]}


def check(url: str, source_type: str, doi: str | None = None) -> dict:
    """Raise GateRejected unless the URL is allowed for this source type."""
    if urlparse(url).scheme != "https":
        raise GateRejected(f"not https: {url}")
    if source_type in ("state", "county", "community"):
        if _host_allowed(url, source_type):
            return {}
        raise GateRejected(f"{source_type} domain not on allowlist: {url}")
    if source_type == "research":
        if _host_allowed(url, "research"):
            return {}
        if doi and (meta := verify_doi(doi)):
            return meta
        raise GateRejected(f"research needs an approved domain or a verified DOI: {url}")
    if source_type == "expert":
        raise GateRejected("expert input only enters through the review queue")
    raise GateRejected(f"unknown source_type {source_type}")