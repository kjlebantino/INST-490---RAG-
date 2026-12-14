"""Shared read-only queries used by the dashboard (and any future interface).
Every function applies the same rules: latest-or-as-of values, small-number
suppression for county counts, and source details on every figure."""
from datetime import date, datetime
from decimal import Decimal

import atexit
import numpy as np
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import EMBED_DIM, EMBED_MODEL, FIPS_TO_NAME, READER_DSN, SUPPRESS_BELOW

_pool: ConnectionPool | None = None


def _db() -> ConnectionPool:
    global _pool
    if _pool is None:
        _pool = ConnectionPool(READER_DSN, min_size=1, max_size=5, open=True,
                               kwargs={"row_factory": dict_row})
        atexit.register(_pool.close)   # close connections cleanly when Python exits
    return _pool


def _clean(r: dict) -> dict:
    out = {}
    for k, v in r.items():
        if isinstance(v, Decimal):
            v = float(v)
        elif isinstance(v, (datetime, date)):
            v = v.isoformat()
        out[k] = v
    return out


def _rows(sql, params=None) -> list[dict]:
    with _db().connection() as conn:
        return [_clean(r) for r in conn.execute(sql, params or {}).fetchall()]


def _execute(sql, params) -> None:
    with _db().connection() as conn:
        conn.execute(sql, params)


def _small(v) -> bool:
    return v is not None and 0 < v < SUPPRESS_BELOW


def _present(r: dict) -> dict:
    r["suppressed"] = False
    if r.get("county_fips"):
        r["county"] = FIPS_TO_NAME.get(r["county_fips"], r["county_fips"])
        if r.get("unit") == "count" and _small(r.get("value")):
            r["value"] = None
            r["suppressed"] = True
    return r


OBS_COLS = """o.metric, o.county_fips, o.period, o.value, o.observed_at, o.parser_version,
  d.source_url, d.title AS source_title, d.published_date, d.is_backfill, s.agency, m.unit"""
OBS_FROM = """FROM observations o
  JOIN documents d ON d.id = o.document_id
  JOIN sources s ON s.key = d.source_key
  JOIN metric_definitions m ON m.metric = o.metric"""
AS_OF = "(%(as_of)s::date IS NULL OR o.observed_at < %(as_of)s::date + 1)"


# ---------- reference data ----------

def metrics() -> list[dict]:
    return _rows("SELECT metric, unit, granularity, definition FROM metric_definitions ORDER BY metric")


def periods(metric: str, county_fips: str | None = None, any_county: bool = False) -> list[str]:
    if any_county:
        sql = """SELECT DISTINCT period FROM observations
                 WHERE metric = %(m)s AND county_fips IS NOT NULL ORDER BY period"""
    else:
        sql = """SELECT DISTINCT period FROM observations
                 WHERE metric = %(m)s AND county_fips IS NOT DISTINCT FROM %(f)s ORDER BY period"""
    return [r["period"] for r in _rows(sql, {"m": metric, "f": county_fips})]


def freshness() -> dict:
    return _rows("""SELECT
        (SELECT max(last_checked) FROM fetch_state) AS last_checked,
        (SELECT max(fetched_at)   FROM documents)   AS last_new_document,
        (SELECT max(changed_at)   FROM change_log)  AS last_figure_change""")[0]


# ---------- statistics ----------

def time_series(metric: str, county_fips: str | None = None, start: str | None = None,
                end: str | None = None, as_of: date | None = None) -> list[dict]:
    """Latest (or as-of) value for each period."""
    return [_present(r) for r in _rows(f"""
        SELECT DISTINCT ON (o.period) {OBS_COLS} {OBS_FROM}
        WHERE o.metric = %(metric)s AND o.county_fips IS NOT DISTINCT FROM %(fips)s
          AND (%(start)s::text IS NULL OR o.period >= %(start)s)
          AND (%(end)s::text IS NULL OR o.period <= %(end)s)
          AND {AS_OF}
        ORDER BY o.period, o.observed_at DESC, o.id DESC""",
        {"metric": metric, "fips": county_fips, "start": start, "end": end, "as_of": as_of})]


def revision_history(metric: str, period: str, county_fips: str | None = None) -> list[dict]:
    """Every value ever reported for one figure, oldest first."""
    history = [_present(r) for r in _rows(f"""
        SELECT {OBS_COLS} {OBS_FROM}
        WHERE o.metric = %(metric)s AND o.county_fips IS NOT DISTINCT FROM %(fips)s
          AND o.period = %(period)s
        ORDER BY o.observed_at, o.id""",
        {"metric": metric, "fips": county_fips, "period": period})]
    prev = object()
    for r in history:
        r["changed"] = r["value"] != prev
        prev = r["value"]
    return history


def compare_counties(metric: str, period: str, as_of: date | None = None) -> list[dict]:
    """One figure for one period across all South Georgia counties."""
    return [_present(r) for r in _rows(f"""
        SELECT DISTINCT ON (o.county_fips) {OBS_COLS} {OBS_FROM}
        WHERE o.metric = %(metric)s AND o.period = %(period)s
          AND o.county_fips = ANY(%(fips)s) AND {AS_OF}
        ORDER BY o.county_fips, o.observed_at DESC, o.id DESC""",
        {"metric": metric, "period": period, "fips": list(FIPS_TO_NAME), "as_of": as_of})]


def recent_changes(since: date, limit: int = 300) -> list[dict]:
    """New and revised figures recorded since a date, newest first."""
    out = []
    for r in _rows("""
        SELECT c.metric, c.county_fips, c.period, c.old_value, c.new_value, c.changed_at,
               d.source_url, m.unit
        FROM change_log c
        JOIN observations o ON o.id = c.observation_id
        JOIN documents d ON d.id = o.document_id
        JOIN metric_definitions m ON m.metric = c.metric
        WHERE c.changed_at >= %(since)s::date
        ORDER BY c.changed_at DESC LIMIT %(limit)s""", {"since": since, "limit": limit}):
        r["change_type"] = "New" if r["old_value"] is None else "Revised"
        r["suppressed"] = False
        r["county"] = None
        if r["county_fips"]:
            r["county"] = FIPS_TO_NAME.get(r["county_fips"], r["county_fips"])
            if r["unit"] == "count" and (_small(r["old_value"]) or _small(r["new_value"])):
                r["old_value"] = r["new_value"] = None
                r["suppressed"] = True
        out.append(r)
    return out


# ---------- documents ----------

def search_documents(query: str, k: int = 10, as_of: date | None = None,
                     include_superseded: bool = False,
                     source_types: list[str] | None = None) -> list[dict]:
    """Search stored reports, research, expert input and community pages by meaning.
    The database picks the eligible pieces; similarity is computed here with numpy."""
    from .embeddings import embed_query      # loaded only when someone searches
    rows = _rows("""
        WITH v AS (
          SELECT d.id, d.source_url, d.source_type, d.title, d.published_date, d.doi,
                 CASE WHEN d.is_backfill AND d.published_date IS NOT NULL
                      THEN d.published_date::timestamptz ELSE d.fetched_at END AS version_date
          FROM documents d
        ), latest AS (
          SELECT source_url, max(version_date) AS newest FROM v GROUP BY source_url
        ), scoped AS (
          SELECT v.*, row_number() OVER (PARTITION BY source_url
                                         ORDER BY version_date DESC, id DESC) AS rn
          FROM v WHERE %(as_of)s::date IS NULL OR v.version_date < %(as_of)s::date + 1
        ), ev AS (
          SELECT DISTINCT ON (source_url) source_url, event
          FROM document_events ORDER BY source_url, occurred_at DESC
        )
        SELECT c.text, c.page, c.embedding, sc.source_url, sc.source_type, sc.title,
               sc.published_date, sc.doi, sc.version_date,
               sc.version_date < l.newest AS newer_version_exists,
               COALESCE(ev.event = 'withdrawn', false) AS withdrawn_from_source
        FROM chunks c
        JOIN scoped sc ON sc.id = c.document_id
        JOIN latest l ON l.source_url = sc.source_url
        LEFT JOIN ev ON ev.source_url = sc.source_url
        WHERE (%(all)s OR sc.rn = 1)
          AND (%(types)s::text[] IS NULL OR sc.source_type = ANY(%(types)s::text[]))
          AND c.embedding_model = %(model)s""",
        {"as_of": as_of, "all": include_superseded, "types": source_types, "model": EMBED_MODEL})
    if not rows:
        return []
    matrix = np.vstack([np.frombuffer(r.pop("embedding"), dtype=np.float32, count=EMBED_DIM)
                        for r in rows])
    scores = matrix @ np.asarray(embed_query(query), dtype=np.float32)  # cosine (normalized)
    notes = {
        "expert": "Expert perspective, human-reviewed; not official statistics.",
        "community": "From a community organization's own website; describes its programs "
                     "and views, not official statistics.",
    }
    results = []
    for i in np.argsort(-scores)[:max(1, min(k, 50))]:
        r = rows[int(i)]
        r["similarity"] = float(scores[i])
        r["note"] = notes.get(r["source_type"])
        results.append(r)
    return results


# ---------- sources and submissions ----------

def sources() -> list[dict]:
    return _rows("""
        SELECT s.key, s.agency, s.source_type,
               COALESCE(s.config->>'url', s.config->>'url_template') AS url,
               count(d.id) AS versions, count(d.parse_error) AS parse_errors,
               max(d.fetched_at) AS last_new_version,
               (SELECT max(f.last_checked) FROM fetch_state f WHERE f.source_key = s.key) AS last_checked
        FROM sources s LEFT JOIN documents d ON d.source_key = s.key
        GROUP BY s.key ORDER BY s.source_type, s.key""")


def request_refresh(source_key: str) -> str:
    if not _rows("SELECT 1 AS ok FROM sources WHERE key = %(k)s", {"k": source_key}):
        return f"Unknown source '{source_key}'."
    _execute("INSERT INTO poll_requests (source_key) VALUES (%(k)s)", {"k": source_key})
    return "Check requested. New data appears once the pipeline fetches and validates it."


def submit_expert_input(name: str, credentials: str, affiliation: str, text: str) -> None:
    _execute("""INSERT INTO expert_submissions (name, credentials, affiliation, text, consent)
                VALUES (%(n)s, %(c)s, %(a)s, %(t)s, true)""",
             {"n": name, "c": credentials, "a": affiliation, "t": text})