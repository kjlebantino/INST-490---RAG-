"""Re-run current parsers over archived documents after a parser improves.
New rows go in under the new parser_version; old rows stay.

  python -m reentry.reparse                     # every source with a parser
  python -m reentry.reparse KEY [KEY ...]       # only these sources (keys from sources.yaml)

Documents already read with the current version of their parser are skipped, so raise a
parser's VERSION before running this or nothing will be re-read.
"""
import sys
from datetime import datetime, timezone
from datetime import time as dtime

from .config import SOURCES_BY_KEY
from .parsers import PARSERS
from .pipeline import connect


def parser_version(parse):
    """The VERSION string of the module a parse function lives in."""
    return getattr(sys.modules.get(parse.__module__), "VERSION", None)


def main():
    wanted = set(sys.argv[1:])
    unknown = sorted(wanted - set(SOURCES_BY_KEY))
    if unknown:
        sys.exit(f"Unknown source key(s): {', '.join(unknown)}. "
                 "Use the key: values from config/sources.yaml.")

    conn = connect()
    docs = conn.execute("""SELECT id, source_key, storage_path, published_date, fetched_at, is_backfill
                           FROM documents ORDER BY COALESCE(published_date, fetched_at::date), id""").fetchall()
    already = {(r["document_id"], r["parser_version"]) for r in conn.execute(
        "SELECT DISTINCT document_id, parser_version FROM observations").fetchall()}

    todo = []
    for d in docs:
        if wanted and d["source_key"] not in wanted:
            continue
        parser = PARSERS.get(SOURCES_BY_KEY.get(d["source_key"], {}).get("parser"))
        if not parser:
            continue
        if (d["id"], parser_version(parser)) in already:
            continue
        todo.append((d, parser))

    print(f"{len(todo)} document(s) to re-read.", flush=True)
    failed = 0
    for i, (d, parser) in enumerate(todo, 1):
        print(f"[{i}/{len(todo)}] doc {d['id']} ({d['source_key']})", flush=True)
        try:
            parsed = parser(d["storage_path"])
        except Exception as e:
            failed += 1
            print(f"  could not read doc {d['id']}: {e}", flush=True)
            continue
        observed_at = (datetime.combine(d["published_date"], dtime.min, tzinfo=timezone.utc)
                       if d["is_backfill"] and d["published_date"] else d["fetched_at"])
        with conn.transaction(), conn.cursor() as cur:
            cur.executemany("""
                INSERT INTO observations (document_id, metric, county_fips, period, value,
                  observed_at, parser_version)
                VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
                [(d["id"], o.metric, o.county_fips, o.period, o.value, observed_at,
                  parsed.parser_version) for o in parsed.observations])
    print(f"Done. {len(todo) - failed} re-read, {failed} could not be read.", flush=True)


if __name__ == "__main__":
    main()