"""Paths, connection strings and the South Georgia definition."""
import os
import re
from pathlib import Path
from urllib.parse import quote

import yaml

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Read KEY=VALUE lines from .env without overriding variables already set."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(ROOT / ".env")

_HOST = os.environ.get("DB_HOST", "localhost")
_PORT = os.environ.get("DB_PORT", "5432")
_NAME = os.environ.get("DB_NAME", "reentry")


def _dsn(role: str, password_var: str) -> str:
    password = quote(os.environ.get(password_var, "change-me"), safe="")
    return f"postgresql://{role}:{password}@{_HOST}:{_PORT}/{_NAME}"


# Full connection strings in .env take priority; otherwise they are built from the values above.
PIPELINE_DSN = os.environ.get("REENTRY_PIPELINE_DSN") or _dsn("pipeline_role", "PIPELINE_PASSWORD")
READER_DSN = os.environ.get("REENTRY_READER_DSN") or _dsn("app_reader", "READER_PASSWORD")
RAW_DIR = Path(os.environ.get("REENTRY_RAW_DIR", ROOT / "raw"))
EMBED_MODEL = os.environ.get("REENTRY_EMBED_MODEL", "BAAI/bge-large-en-v1.5")
EMBED_DIM = 1024
SUPPRESS_BELOW = 10                   # county counts 1-9 are hidden
USER_AGENT = os.environ.get(
    "REENTRY_USER_AGENT", "south-ga-reentry/0.4 (research; contact: you@example.org)")


def _load(name):
    return yaml.safe_load((ROOT / "config" / name).read_text(encoding="utf-8"))


SOURCES_CFG = _load("sources.yaml")
SOURCES_BY_KEY = {s["key"]: s for s in SOURCES_CFG["sources"]}
COUNTIES: dict[str, str] = _load("south_ga_counties.yaml")["counties"]
FIPS_TO_NAME = {fips: name for name, fips in COUNTIES.items()}


def norm(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.lower().replace("county", ""))


_BY_NAME = {norm(n): f for n, f in COUNTIES.items()}


def county_fips_for_name(name: str) -> str | None:
    return _BY_NAME.get(norm(name))


def resolve_county(value: str) -> str | None:
    """Accept a 5-digit FIPS or a county name; return FIPS only if in South Georgia."""
    v = value.strip()
    return v if v in FIPS_TO_NAME else county_fips_for_name(v)