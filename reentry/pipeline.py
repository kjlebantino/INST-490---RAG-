"""Ingestion process: polls approved sources, archives every new version, parses, indexes.
Keep it running for live updates:  python -m reentry.pipeline"""
import logging
import re
import time
import urllib.robotparser
from collections import deque
from datetime import date, datetime, timedelta, timezone
from datetime import time as dtime
from urllib.parse import urldefrag, urljoin, urlparse

import httpx
import numpy as np
import psycopg
from bs4 import BeautifulSoup
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from . import fetch as fetcher
from . import gate
from .chunking import chunk_pages
from .config import EMBED_MODEL, PIPELINE_DSN, SOURCES_CFG, USER_AGENT
from .embeddings import embed_passages
from .parsers import PARSERS
from .textextract import pages as extract_pages
from .textextract import title as extract_title

log = logging.getLogger("reentry.pipeline")
MAX_CRAWL_FAILURES = 3        # stop crawling a site after this many failures in a row


def connect():
    return psycopg.connect(PIPELINE_DSN, row_factory=dict_row, autocommit=True)


def sync_sources(conn):
    for s in SOURCES_CFG["sources"]:
        conn.execute("""
            INSERT INTO sources (key, agency, source_type, config) VALUES (%s, %s, %s, %s)
            ON CONFLICT (key) DO UPDATE SET agency = EXCLUDED.agency,
              source_type = EXCLUDED.source_type, config = EXCLUDED.config""",
            (s["key"], s["agency"], s["source_type"], Jsonb(s)))


# ---------- which URLs to check ----------

def recent_weekdays(weekday: int, weeks: int, today: date | None = None) -> list[date]:
    today = today or date.today()
    last = today - timedelta(days=(today.weekday() - weekday) % 7)
    return [last - timedelta(weeks=i) for i in range(weeks)]


def candidate_urls(conn, src) -> list[str]:
    kind = src["kind"]
    if kind == "single_url":
        return [src["url"]]
    if kind == "dated_url":
        return [src["url_template"].format(date=d)
                for d in recent_weekdays(src.get("weekday", 4), src.get("lookback_weeks", 3))]
    if kind == "yearly_url":
        y = date.today().year
        return [src["url_template"].format(year=yr) for yr in (y - 1, y, y + 1)]
    if kind == "listing":
        return listing_links(conn, src)
    raise ValueError(f"unknown kind {kind}")


def listing_links(conn, src) -> list[str]:
    gate.check(src["url"], src["source_type"])
    r = fetcher.client.get(src["url"])
    r.raise_for_status()
    pattern = re.compile(src["link_pattern"])
    soup = BeautifulSoup(r.text, "html.parser")
    links = {urljoin(str(r.url), a["href"]) for a in soup.find_all("a", href=True)
             if pattern.search(a["href"])}
    seen = {row["source_url"] for row in conn.execute(
        "SELECT DISTINCT source_url FROM documents WHERE source_key = %s", (src["key"],))}
    for url in seen - links:
        mark(conn, url, "withdrawn")
    return sorted(links)


# ---------- withdrawals ----------

def mark(conn, url, event):
    """Record withdrawn/reappeared transitions only (no duplicates)."""
    if not conn.execute("SELECT 1 FROM documents WHERE source_url = %s LIMIT 1", (url,)).fetchone():
        return
    last = conn.execute("""SELECT event FROM document_events WHERE source_url = %s
                           ORDER BY occurred_at DESC LIMIT 1""", (url,)).fetchone()
    current = last["event"] if last else "present"
    if (event == "withdrawn" and current != "withdrawn") or \
       (event == "reappeared" and current == "withdrawn"):
        conn.execute("INSERT INTO document_events (source_url, event) VALUES (%s, %s)", (url, event))
        log.info("%s: %s", event, url)


# ---------- ingest one new version ----------

def ingest(conn, src, url, f: fetcher.Fetched, *, is_backfill=False,
           published_hint: date | None = None, doi=None, title=None):
    parsed, parse_error = None, None
    parser = (None if src["source_type"] in ("community", "expert")
              else PARSERS.get(src.get("parser")))
    if parser:
        try:
            parsed = parser(f.path)
        except Exception as e:                 # keep the file even if parsing fails
            parse_error = f"{type(e).__name__}: {e}"
            log.warning("parse failed for %s: %s", url, parse_error)
    published = (parsed.published_date if parsed else None) or published_hint

    with conn.transaction():
        doc = conn.execute("""
            INSERT INTO documents (source_key, source_url, final_url, source_type, title, doi,
              content_hash, storage_path, mime_type, published_date, is_backfill, parse_error)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (source_url, content_hash) DO NOTHING
            RETURNING id, fetched_at""",
            (src["key"], url, f.url, src["source_type"], title or extract_title(f.path), doi,
             f.sha256, f.path, f.mime, published, is_backfill, parse_error)).fetchone()
        fetcher.record(conn, url, src["key"], f)
        if doc is None:
            return None

        if parsed:
            observed_at = (datetime.combine(published, dtime.min, tzinfo=timezone.utc)
                           if is_backfill and published else doc["fetched_at"])
            with conn.cursor() as cur:
                cur.executemany("""
                    INSERT INTO observations (document_id, metric, county_fips, period, value,
                      observed_at, parser_version)
                    VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                    [(doc["id"], o.metric, o.county_fips, o.period, o.value, observed_at,
                      parsed.parser_version) for o in parsed.observations])

        if src.get("index_text"):
            index_document(conn, doc["id"], f.path)

    log.info("new version of %s (doc %s, %s observations)", url, doc["id"],
             len(parsed.observations) if parsed else 0)
    return doc["id"]


def index_document(conn, doc_id, path):
    """Split a document into pieces, embed them, and store the embeddings as bytes."""
    chunks = chunk_pages(extract_pages(path))
    if not chunks:
        return
    vectors = embed_passages([c["text"] for c in chunks])
    with conn.cursor() as cur:
        cur.executemany("""
            INSERT INTO chunks (document_id, chunk_index, page, text, embedding, embedding_model)
            VALUES (%s,%s,%s,%s,%s,%s)""",
            [(doc_id, i, c["page"], c["text"], np.asarray(v, dtype=np.float32).tobytes(), EMBED_MODEL)
             for i, (c, v) in enumerate(zip(chunks, vectors))])


# ---------- site crawler (community sources) ----------

SKIP_EXT = re.compile(r"\.(jpe?g|png|gif|svg|webp|mp4|mov|mp3|zip|css|js|ico|woff2?)$", re.I)
DEFAULT_EXCLUDE = (r"/(donate|give|cart|checkout|login|wp-admin|wp-login|account|"
                   r"my-account|feed|tag|author)(/|$)")


def _host(u: str) -> str:
    return (urlparse(u).hostname or "").lower().removeprefix("www.")


def _robots(start: str, source_type: str):
    rp = urllib.robotparser.RobotFileParser()
    robots_url = urljoin(start, "/robots.txt")
    try:
        gate.check(robots_url, source_type)
        r = fetcher.client.get(robots_url)
        if r.status_code in (401, 403):
            rp.disallow_all = True
        rp.parse(r.text.splitlines() if r.status_code == 200 else [])
    except (httpx.HTTPError, gate.GateRejected):
        rp.parse([])
    return rp


def _links(path, base, host, exclude, include):
    soup = BeautifulSoup(open(path, "rb").read(), "html.parser")
    out = []
    for a in soup.find_all("a", href=True):
        u, _ = urldefrag(urljoin(base, a["href"].strip()))
        u = u.split("?")[0]
        p = urlparse(u)
        if p.scheme != "https" or _host(u) != host:
            continue
        if SKIP_EXT.search(p.path) or exclude.search(p.path):
            continue
        if include and not include.search(u):
            continue
        out.append(u)
    return out


def crawl_site(conn, src):
    """Polite same-site crawl: robots.txt, page cap, delay. Every page found is archived
    and versioned like any other document; pages that later 404 are marked withdrawn.
    If a site stops answering, the crawl stops and tries again on the next round."""
    start = src["url"]
    try:
        gate.check(start, src["source_type"])
    except gate.GateRejected as e:
        log.warning("gate rejected: %s", e)
        return
    host = _host(start)
    rp = _robots(start, src["source_type"])
    exclude = re.compile(src.get("exclude_pattern", DEFAULT_EXCLUDE), re.I)
    include = re.compile(src["include_pattern"], re.I) if src.get("include_pattern") else None
    known = [r["source_url"] for r in conn.execute(
        "SELECT DISTINCT source_url FROM documents WHERE source_key = %s", (src["key"],))]
    queue, queued, fetched = deque([start, *known]), {start, *known}, 0
    failures = 0

    while queue and fetched < src.get("max_pages", 40):
        url = queue.popleft()
        if not rp.can_fetch(USER_AGENT, url):
            continue
        fetched += 1
        try:
            f = fetcher.fetch(conn, url, src["source_type"])
        except (gate.GateRejected, httpx.HTTPError) as e:
            log.warning("crawl skip %s: %s", url, e)
            failures += 1
            if failures >= MAX_CRAWL_FAILURES:
                log.warning("%s: %d failures in a row; will try again next round",
                            src["key"], failures)
                break
            continue
        failures = 0
        if f is fetcher.MISSING:
            mark(conn, url, "withdrawn")
        else:
            mark(conn, url, "reappeared")
            if f is not None:
                ingest(conn, src, url, f)
                path = f.path
            else:
                row = conn.execute("""SELECT storage_path FROM documents WHERE source_url = %s
                                      ORDER BY fetched_at DESC LIMIT 1""", (url,)).fetchone()
                path = row["storage_path"] if row else None
            if path and path.endswith((".html", ".htm")):
                for link in _links(path, url, host, exclude, include):
                    if link not in queued:
                        queued.add(link)
                        queue.append(link)
        time.sleep(src.get("crawl_delay_seconds", 3))


# ---------- polling ----------

def poll_source(conn, src):
    if src["kind"] == "site_crawl":
        crawl_site(conn, src)
        return
    try:
        urls = candidate_urls(conn, src)
    except (gate.GateRejected, httpx.HTTPError, ValueError) as e:
        log.warning("%s: cannot list URLs: %s", src["key"], e)
        return
    for url in urls:
        try:
            f = fetcher.fetch(conn, url, src["source_type"], src.get("doi"))
        except gate.GateRejected as e:
            log.warning("gate rejected: %s", e)
            continue
        except httpx.HTTPError as e:
            log.warning("fetch error %s: %s", url, e)
            continue
        if f is fetcher.MISSING:
            mark(conn, url, "withdrawn")
            continue
        mark(conn, url, "reappeared")
        if f is not None:
            ingest(conn, src, url, f)


def run_forever():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    pollable = {s["key"]: s for s in SOURCES_CFG["sources"] if s["kind"] != "manual"}
    due = {k: 0.0 for k in pollable}
    conn = connect()
    sync_sources(conn)
    log.info("pipeline started; checking %d sources", len(pollable))
    while True:
        try:
            for r in conn.execute("""UPDATE poll_requests SET handled_at = now()
                                     WHERE handled_at IS NULL RETURNING source_key""").fetchall():
                if r["source_key"] in due:
                    due[r["source_key"]] = 0.0
            for key in due:
                if due[key] <= time.monotonic():
                    try:
                        poll_source(conn, pollable[key])
                    except psycopg.OperationalError:
                        raise
                    except Exception:
                        # One bad file or site must not stop every other source.
                        log.exception("%s: check failed; will try again next round", key)
                    due[key] = time.monotonic() + 60 * pollable[key].get("poll_minutes", 60)
        except psycopg.OperationalError as e:
            log.error("database connection lost: %s; reconnecting", e)
            time.sleep(10)
            conn = connect()
        time.sleep(20)


if __name__ == "__main__":
    run_forever()