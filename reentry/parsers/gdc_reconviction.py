"""GDC '3-Year Reconviction' report (fiscal-year or calendar-year edition).

Statewide three-year felony reconviction rates by facility type. Each row is a
facility type followed by one percentage per release year, e.g.
  All inmate facilities ** 27.00 26.50 ... 31.60
Rows are matched by name; rows not listed in ROWS are ignored. Nothing is saved
unless the 'All inmate facilities' row is found and every value is a valid percent.
"""
import re
from datetime import datetime

import pdfplumber

from .base import Obs, Parsed, ParseError

VERSION = "gdc_reconviction_3yr/1"
YEAR = re.compile(r"\b(20\d{2})\b")
DATE = re.compile(r"\b(\d{2}/\d{2}/\d{4})\b")
ROW = re.compile(r"^\s*(.*?[A-Za-z].*?)((?:\s+\d{1,3}\.\d{1,2})+)\s*$")

# Row name in the report (lowercase, asterisks removed) -> measure
ROWS = {
    "all inmate facilities": "reconviction_rate_3yr",
    "private prisons": "reconviction_rate_3yr_private",
    "state prison, ibcs": "reconviction_rate_3yr_state_prison",
    "county ci": "reconviction_rate_3yr_county_ci",
    "transition centers": "reconviction_rate_3yr_transition",
    "all female facilities": "reconviction_rate_3yr_female_all",
    "female state prison, ibcs": "reconviction_rate_3yr_female_state_prison",
    "female transition centers": "reconviction_rate_3yr_female_transition",
}
HEADLINE = "reconviction_rate_3yr"


def parse(path: str) -> Parsed:
    with pdfplumber.open(path) as pdf:
        text = "\n".join(p.extract_text() or "" for p in pdf.pages)

    if re.search(r"\bCY\b|Calendar Year", text, re.I):
        prefix = "CY"
    elif re.search(r"\bFY\b|Fiscal Year", text, re.I):
        prefix = "FY"
    else:
        raise ParseError("can't tell whether this is the fiscal-year or calendar-year report")

    years = None
    for line in text.splitlines():
        found = YEAR.findall(line)
        if len(found) >= 3 and "." not in line:
            years = found
            break
    if not years:
        raise ParseError("could not find the row of years in the table header")

    found_rows = {}
    for line in text.splitlines():
        m = ROW.match(line)
        if not m:
            continue
        name = " ".join(m.group(1).replace("*", " ").split()).lower()
        metric = ROWS.get(name)
        if not metric:
            continue
        values = [float(v) for v in m.group(2).split()]
        if len(values) != len(years):
            raise ParseError(f"row '{name}' has {len(values)} values but there are "
                             f"{len(years)} years")
        if any(not 0 <= v <= 100 for v in values):
            raise ParseError(f"row '{name}' has a value outside 0-100")
        found_rows[metric] = values

    if HEADLINE not in found_rows:
        raise ParseError("could not find the 'All inmate facilities' row")

    out = Parsed(VERSION)
    if m := DATE.search(text):
        out.published_date = datetime.strptime(m.group(1), "%m/%d/%Y").date()
    for metric, values in found_rows.items():
        out.observations += [Obs(metric, f"{prefix}{y}", v) for y, v in zip(years, values)]
    return out