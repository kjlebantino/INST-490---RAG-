"""Conditional fetching: downloads and archives only bytes that actually changed."""
import hashlib
import mimetypes
from dataclasses import dataclass

import httpx

from . import gate
from .config import RAW_DIR, USER_AGENT

# Up to 90 seconds to download, but give up after 15 seconds if a site doesn't answer.
client = httpx.Client(timeout=httpx.Timeout(90, connect=15), follow_redirects=True,
                      headers={"User-Agent": USER_AGENT})
MISSING = "missing"   # 404/410: not posted yet, or removed


@dataclass
class Fetched:
    url: str
    content: bytes
    sha256: str
    path: str
    mime: str
    etag: str | None
    last_modified: str | None


def fetch(conn, url: str, source_type: str, doi: str | None = None):
    """Return Fetched for new bytes, None if unchanged, MISSING if absent.
    fetch_state is only finalized by record(), inside the caller's insert transaction."""
    gate.check(url, source_type, doi)
    state = conn.execute(
        "SELECT etag, last_modified, last_hash FROM fetch_state WHERE url = %s", (url,)
    ).fetchone() or {}
    headers = {}
    if state.get("etag"):
        headers["If-None-Match"] = state["etag"]
    if state.get("last_modified"):
        headers["If-Modified-Since"] = state["last_modified"]

    r = client.get(url, headers=headers)
    if r.status_code == 304:
        touch(conn, url, 304)
        return None
    if r.status_code in (404, 410):
        touch(conn, url, r.status_code)
        return MISSING
    r.raise_for_status()
    gate.check(str(r.url), source_type, doi)       # redirects must stay on the allowlist

    digest = hashlib.sha256(r.content).hexdigest()
    if digest == state.get("last_hash"):
        touch(conn, url, r.status_code)
        return None
    mime = r.headers.get("content-type", "application/octet-stream").split(";")[0].strip()
    ext = ".pdf" if r.content[:4] == b"%PDF" else (mimetypes.guess_extension(mime) or ".bin")
    path = RAW_DIR / digest[:2] / f"{digest}{ext}"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(r.content)
    return Fetched(str(r.url), r.content, digest, str(path), mime,
                   r.headers.get("etag"), r.headers.get("last-modified"))


def touch(conn, url, status):
    conn.execute("""
        INSERT INTO fetch_state (url, last_checked, last_status) VALUES (%s, now(), %s)
        ON CONFLICT (url) DO UPDATE SET last_checked = now(), last_status = EXCLUDED.last_status""",
        (url, status))


def record(conn, url, source_key, f: Fetched):
    conn.execute("""
        INSERT INTO fetch_state (url, source_key, etag, last_modified, last_hash, last_checked, last_status)
        VALUES (%s, %s, %s, %s, %s, now(), 200)
        ON CONFLICT (url) DO UPDATE SET source_key = EXCLUDED.source_key, etag = EXCLUDED.etag,
          last_modified = EXCLUDED.last_modified, last_hash = EXCLUDED.last_hash,
          last_checked = now(), last_status = 200""",
        (url, source_key, f.etag, f.last_modified, f.sha256))