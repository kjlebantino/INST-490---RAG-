"""GDC Friday Report, page MO-02: 48 months of releases by type (statewide).

Data rows look like:
  Oct-26 468 75 550 54 19 1166 543 604 46.57% 51.80%
Columns: A clemency w/ probation, B clemency only, C maxout w/ probation,
D maxout only, E other, F total, G total clemency, H total maxout, I % clemency, J % maxout.
A row is kept only if A+B+C+D+E=F, A+B=G and C+D=H, which also filters out other tables.
"""
import re
from datetime import datetime

import pdfplumber

from .base import Obs, Parsed, ParseError

VERSION = "gdc_friday_mo02/1"
MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}
ROW = re.compile(
    r"^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)-(\d{2})"
    r"((?:\s+[\d,]+){8})\s+([\d.]+)%\s+([\d.]+)%\s*$", re.M)
FOOTER_DATE = re.compile(r"Page MO-0[12]\s+(\d{2}/\d{2}/\d{4})")
METRICS = ["gdc_rel_clemency_with_probation", "gdc_rel_clemency_only",
           "gdc_rel_maxout_with_probation", "gdc_rel_maxout_only", "gdc_rel_other",
           "gdc_rel_total", "gdc_rel_total_clemency", "gdc_rel_total_maxout",
           "gdc_rel_pct_clemency", "gdc_rel_pct_maxout"]


def parse(path: str) -> Parsed:
    with pdfplumber.open(path) as pdf:
        texts = [p.extract_text() or "" for p in pdf.pages]
    out = Parsed(VERSION)
    for t in texts:
        if m := FOOTER_DATE.search(t):
            out.published_date = datetime.strptime(m.group(1), "%m/%d/%Y").date()
            break

    candidates = [t for t in texts if "MO-02" in t] or texts
    rows = {}
    for t in candidates:
        for m in ROW.finditer(t):
            a, b, c, d, e, f, g, h = (int(x.replace(",", "")) for x in m.group(3).split())
            if a + b + c + d + e != f or a + b != g or c + d != h:
                continue
            period = f"20{m.group(2)}-{MONTHS[m.group(1)]:02d}"
            rows[period] = [a, b, c, d, e, f, g, h, float(m.group(4)), float(m.group(5))]
    if not rows:
        raise ParseError("no MO-02 rows matched; the PDF layout may differ")
    for period, values in sorted(rows.items()):
        out.observations += [Obs(mt, period, v) for mt, v in zip(METRICS, values)]
    return out