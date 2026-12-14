"""Check config/sources.yaml before restarting the pipeline.
  python -m reentry.check_sources"""
from collections import Counter
from datetime import date

import httpx
import yaml

KINDS = {"single_url", "dated_url", "yearly_url", "listing", "site_crawl", "manual"}
TYPES = {"state", "county", "research", "expert", "community"}


def main():
    try:
        from . import gate
        from .config import SOURCES_CFG
        from .parsers import PARSERS
    except yaml.YAMLError as e:
        raise SystemExit(f"A YAML file has a formatting error (often indentation):\n{e}")

    sources = SOURCES_CFG.get("sources") or []
    problems = []

    entries = []
    for i, s in enumerate(sources, 1):
        if isinstance(s, dict):
            entries.append(s)
        else:
            problems.append(f"entry #{i} under 'sources:' isn't a proper entry "
                            f"(check its indentation): {s!r}")

    for key, n in Counter(s.get("key") for s in entries).items():
        if n > 1:
            problems.append(f"the key '{key}' is used {n} times; keys must be unique")

    for s in entries:
        key = s.get("key", "(entry with no key)")
        missing = [f for f in ("key", "agency", "source_type", "kind") if not s.get(f)]
        if missing:
            problems.append(f"{key}: missing {', '.join(missing)}")
            continue
        if s["source_type"] not in TYPES:
            problems.append(f"{key}: source_type must be one of {sorted(TYPES)}")
            continue
        if s["kind"] not in KINDS:
            problems.append(f"{key}: kind must be one of {sorted(KINDS)}")
            continue
        if s["kind"] == "manual":
            continue

        if s.get("parser"):
            if s["source_type"] in ("community", "expert"):
                problems.append(f"{key}: community and expert sources can't have a parser")
            elif s["parser"] not in PARSERS:
                problems.append(f"{key}: no parser named '{s['parser']}' "
                                f"(available: {', '.join(PARSERS)})")
        elif not s.get("index_text"):
            problems.append(f"{key}: has no parser and index_text isn't true, "
                            f"so nothing would be saved from it")
        if s["kind"] == "listing" and not s.get("link_pattern"):
            problems.append(f"{key}: kind 'listing' needs a link_pattern")

        if "url" in s:
            url = s["url"]
        elif "url_template" in s:
            try:
                url = s["url_template"].format(date=date.today(), year=date.today().year)
            except (KeyError, IndexError, ValueError) as e:
                problems.append(f"{key}: url_template has a placeholder the pipeline can't fill: {e}")
                continue
        else:
            problems.append(f"{key}: needs a url or url_template")
            continue

        try:
            gate.check(url, s["source_type"], s.get("doi"))
        except gate.GateRejected as e:
            problems.append(f"{key}: {e}")
        except httpx.HTTPError as e:
            problems.append(f"{key}: couldn't check the DOI with Crossref "
                            f"(is the internet connected?): {e}")

    if problems:
        print(f"Found {len(problems)} problem(s):")
        for p in problems:
            print(f"  - {p}")
        raise SystemExit(1)
    print(f"sources.yaml looks good: {len(entries)} sources.")


if __name__ == "__main__":
    main()