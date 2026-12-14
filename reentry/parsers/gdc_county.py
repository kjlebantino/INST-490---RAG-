"""GDC 'Inmate releases by county' report (past five calendar years).

The PDF's plain text does not keep each county's name next to its numbers, so this
parser rebuilds the table's visual rows from word positions: words whose vertical
positions line up are treated as one row. A row is a county name (e.g. "001 - Appling
County") followed by one count per year. The county rows must add up to the report's
Total row, or nothing is saved.

Saves each South Georgia county, plus a Georgia statewide figure: the sum of the rows for
Georgia's counties (so out-of-state or unknown home counties are not counted). If the
Georgia county rows can't be recognized, the report's Total row is used instead.
"""
import re

import pdfplumber

from ..config import county_fips_for_name
from .base import Obs, Parsed, ParseError

VERSION = "gdc_county_releases/3"
METRIC = "prison_releases_home_county"
YEAR = re.compile(r"(?:CY)?(20\d{2})")
NUM = re.compile(r"^[\d,]+$")
GA_COUNTY_ROW = re.compile(r"^\d{3}\s*-\s*.+\bcounty$", re.I)   # "001 - Appling County"
MIN_GA_COUNTIES = 100       # Georgia has 159; fewer recognized means the labels changed
LINE_TOLERANCE = 3          # points; words this close vertically are on the same row


def _visual_rows(path):
    """Yield each visual row of every page as a list of words, left to right."""
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            words = sorted(page.extract_words(), key=lambda w: (w["top"], w["x0"]))
            row, row_top = [], None
            for w in words:
                if row and abs(w["top"] - row_top) > LINE_TOLERANCE:
                    yield [x["text"] for x in sorted(row, key=lambda x: x["x0"])]
                    row = []
                if not row:
                    row_top = w["top"]
                row.append(w)
            if row:
                yield [x["text"] for x in sorted(row, key=lambda x: x["x0"])]


def parse(path: str) -> Parsed:
    years, by_label, totals, unlabeled = None, {}, None, 0
    for tokens in _visual_rows(path):
        found_years = [m.group(1) for t in tokens if (m := YEAR.fullmatch(t))]
        if len(found_years) >= 3:
            years = found_years
            continue
        if years is None:
            continue

        # Split the row into a text label and the trailing numbers.
        i = len(tokens)
        while i > 0 and NUM.match(tokens[i - 1]):
            i -= 1
        label, tail = " ".join(tokens[:i]).strip(), tokens[i:]
        if len(tail) < len(years):
            continue
        values = [int(t.replace(",", "")) for t in tail[:len(years)]]

        if label.lower().startswith("total"):
            totals = values
        elif label:
            by_label[label] = values
        else:                                   # numbers on a line of their own
            unlabeled += 1
            by_label[f"(unlabeled row {unlabeled})"] = values

    if not years:
        raise ParseError("could not find the row of years in the table header")
    if not by_label:
        raise ParseError("could not find any county rows")
    if totals:
        sums = [sum(v[i] for v in by_label.values()) for i in range(len(years))]
        if sums != totals:
            raise ParseError(f"county rows sum to {sums}, total row says {totals} "
                             f"({len(by_label)} rows read)")

    out = Parsed(VERSION)
    for label, values in by_label.items():
        fips = county_fips_for_name(label)
        if fips:
            out.observations += [Obs(METRIC, f"CY{y}", v, fips)
                                 for y, v in zip(years, values)]
    if not out.observations:
        raise ParseError("no South Georgia counties found in the table")

    # Georgia statewide: releases to Georgia home counties.
    ga_rows = [v for label, v in by_label.items() if GA_COUNTY_ROW.match(label)]
    if len(ga_rows) >= MIN_GA_COUNTIES:
        statewide = [sum(v[i] for v in ga_rows) for i in range(len(years))]
    else:
        statewide = totals
    if statewide:
        out.observations += [Obs(METRIC, f"CY{y}", v) for y, v in zip(years, statewide)]
    return out