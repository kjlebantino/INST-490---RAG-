"""Human review of expert submissions (sent from the dashboard's expert form).
Approved input is searchable as perspective, never as statistics.
  python -m reentry.review list
  python -m reentry.review approve 12 --reviewer "Your Name"
  python -m reentry.review reject 12 --reviewer "Your Name" --note "reason"
"""
import argparse
import hashlib

from .config import RAW_DIR, SOURCES_BY_KEY
from .pipeline import connect, index_document, sync_sources


def approve(conn, sub_id, reviewer):
    s = conn.execute("SELECT * FROM expert_submissions WHERE id = %s AND status = 'pending'",
                     (sub_id,)).fetchone()
    if not s:
        raise SystemExit("no pending submission with that id")
    body = (f"EXPERT PERSPECTIVE (not official statistics)\n"
            f"Name: {s['name']}\nCredentials: {s['credentials']}\n"
            f"Affiliation: {s['affiliation']}\nSubmitted: {s['submitted_at']:%Y-%m-%d}\n\n{s['text']}")
    digest = hashlib.sha256(body.encode()).hexdigest()
    path = RAW_DIR / "expert" / f"{digest}.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    src = SOURCES_BY_KEY["expert_input"]
    with conn.transaction():
        doc = conn.execute("""
            INSERT INTO documents (source_key, source_url, source_type, title, content_hash,
              storage_path, mime_type, published_date)
            VALUES (%s, %s, 'expert', %s, %s, %s, 'text/plain', %s) RETURNING id""",
            (src["key"], f"expert://submission/{sub_id}", f"Expert input: {s['name']}",
             digest, str(path), s["submitted_at"].date())).fetchone()
        index_document(conn, doc["id"], str(path))
        conn.execute("""UPDATE expert_submissions SET status = 'approved', reviewed_by = %s,
                        reviewed_at = now(), document_id = %s WHERE id = %s""",
                     (reviewer, doc["id"], sub_id))
    print(f"approved; document {doc['id']}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["list", "approve", "reject"])
    p.add_argument("id", nargs="?", type=int)
    p.add_argument("--reviewer")
    p.add_argument("--note")
    args = p.parse_args()
    conn = connect()
    sync_sources(conn)
    if args.cmd == "list":
        for r in conn.execute("""SELECT id, name, affiliation, submitted_at, left(text, 120) AS preview
                                 FROM expert_submissions WHERE status = 'pending' ORDER BY id"""):
            print(r)
    elif args.cmd == "approve":
        approve(conn, args.id, args.reviewer)
    else:
        conn.execute("""UPDATE expert_submissions SET status = 'rejected', reviewed_by = %s,
                        reviewed_at = now(), review_note = %s WHERE id = %s AND status = 'pending'""",
                     (args.reviewer, args.note, args.id))