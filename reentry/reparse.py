"""Re-run current parsers over every archived document after a parser improves.
New rows go in under the new parser_version; old rows stay.
  python -m reentry.reparse"""
from datetime import datetime, timezone
from datetime import time as dtime

from .config import SOURCES_BY_KEY
from .parsers import PARSERS
from .pipeline import connect


def main():
    conn = connect()
    docs = conn.execute("""SELECT id, source_key, storage_path, published_date, fetched_at, is_backfill
                           FROM documents ORDER BY COALESCE(published_date, fetched_at::date), id""").fetchall()
    for d in docs:
        parser = PARSERS.get(SOURCES_BY_KEY.get(d["source_key"], {}).get("parser"))
        if not parser:
            continue
        try:
            parsed = parser(d["storage_path"])
        except Exception as e:
            print(f"doc {d['id']}: {e}")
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


if __name__ == "__main__":
    main()