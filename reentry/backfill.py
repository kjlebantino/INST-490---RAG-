"""History rebuild and manual additions. Run backfill BEFORE starting the live pipeline,
oldest first, so the change log compares each edition with the one before it.

  python -m reentry.backfill friday --start 2024-01-05
  python -m reentry.backfill yearly gdc_release_profile_fy
  python -m reentry.backfill research https://example.org/paper.pdf --doi 10.1234/abcd
"""
import argparse
import logging
import time
from datetime import date, timedelta

from . import fetch as fetcher
from . import gate
from .config import SOURCES_BY_KEY
from .pipeline import connect, ingest, sync_sources


def friday(conn, start: date):
    src = SOURCES_BY_KEY["gdc_friday_report"]
    d = start + timedelta(days=(4 - start.weekday()) % 7)
    while d <= date.today():
        url = src["url_template"].format(date=d)
        f = fetcher.fetch(conn, url, src["source_type"])
        if isinstance(f, fetcher.Fetched):
            ingest(conn, src, url, f, is_backfill=True, published_hint=d)
        d += timedelta(weeks=1)
        time.sleep(2)


def yearly(conn, key: str):
    src = SOURCES_BY_KEY[key]
    for year in src.get("backfill_years", []):
        url = src["url_template"].format(year=year)
        f = fetcher.fetch(conn, url, src["source_type"])
        if isinstance(f, fetcher.Fetched):
            ingest(conn, src, url, f, is_backfill=True)
        time.sleep(2)


def research(conn, url: str, doi: str | None, title: str | None, published: str | None):
    src = SOURCES_BY_KEY["research_manual"]
    meta = gate.check(url, "research", doi)
    f = fetcher.fetch(conn, url, "research", doi)
    if isinstance(f, fetcher.Fetched):
        ingest(conn, src, url, f, is_backfill=True, doi=doi,
               title=title or meta.get("title"),
               published_hint=date.fromisoformat(published) if published else None)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("friday"); a.add_argument("--start", required=True)
    b = sub.add_parser("yearly"); b.add_argument("key")
    c = sub.add_parser("research"); c.add_argument("url")
    c.add_argument("--doi"); c.add_argument("--title"); c.add_argument("--published")
    args = p.parse_args()
    conn = connect()
    sync_sources(conn)
    if args.cmd == "friday":
        friday(conn, date.fromisoformat(args.start))
    elif args.cmd == "yearly":
        yearly(conn, args.key)
    else:
        research(conn, args.url, args.doi, args.title, args.published)