"""U.S. Census Bureau county population estimates (CO-EST...-alldata.csv).

Reads the July 1 population estimate for each year (POPESTIMATE2020, POPESTIMATE2021, ...)
for the counties in config/south_ga_counties.yaml, plus Georgia's statewide population.
Nothing is saved unless every county is found.
"""
import csv
import io
from pathlib import Path

from ..config import COUNTIES
from .base import Obs, Parsed, ParseError

VERSION = "census_county_population/2"
METRIC = "county_population"
PREFIX = "POPESTIMATE"
GEORGIA = "13"


def _years(row):
    for col, val in row.items():
        year = col[len(PREFIX):] if col and col.startswith(PREFIX) else ""
        if len(year) == 4 and year.isdigit() and val:
            yield year, int(val)


def parse(path: str) -> Parsed:
    text = Path(path).read_bytes().decode("latin-1")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or "SUMLEV" not in reader.fieldnames:
        raise ParseError("this doesn't look like the Census county totals file")

    wanted = {str(f).zfill(5) for f in COUNTIES.values()}
    out = Parsed(VERSION)
    found, state_found = set(), False
    for r in reader:
        level, state = r.get("SUMLEV"), r["STATE"].zfill(2)
        if level == "040" and state == GEORGIA:                 # Georgia statewide
            state_found = True
            out.observations += [Obs(METRIC, f"CY{y}", v) for y, v in _years(r)]
        elif level == "050":
            fips = state + r["COUNTY"].zfill(3)
            if fips in wanted:
                found.add(fips)
                out.observations += [Obs(METRIC, f"CY{y}", v, fips) for y, v in _years(r)]

    missing = sorted(n for n, f in COUNTIES.items() if str(f).zfill(5) not in found)
    if missing:
        raise ParseError(f"no population found for: {', '.join(missing)}")
    if not state_found:
        raise ParseError("no Georgia statewide row found")
    return out