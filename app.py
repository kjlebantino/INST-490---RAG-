"""South Georgia Reentry Data: dashboard.
Run with the pipeline running in another terminal:  streamlit run app.py"""
import re
from datetime import date, timedelta

import altair as alt
import pandas as pd
import streamlit as st

from reentry import queries as q
from reentry.config import COUNTIES, SOURCES_BY_KEY, SUPPRESS_BELOW

st.set_page_config(page_title="South Georgia Reentry Data", layout="wide")

REFRESH_SECONDS = 60   # new data appears within about a minute of the pipeline saving it
NO_DATA = "No data yet. Run the backfill commands and keep the pipeline running."
POP_METRIC = "county_population"
COUNT = "Count"
PCT = "% of residents"
COUNTY_COLOR = "#1f77b4"    # blue
GEORGIA_COLOR = "#d62728"   # red
CENSUS_PAGE = "https://www.census.gov/data/tables/time-series/demo/popest/2020s-counties-total.html"
LABELS = {
    "gdc_rel_total": "Total releases",
    "gdc_rel_clemency_with_probation": "Clemency, with probation",
    "gdc_rel_clemency_only": "Clemency only",
    "gdc_rel_maxout_with_probation": "Max-out, with probation",
    "gdc_rel_maxout_only": "Max-out only (unsupervised)",
    "gdc_rel_other": "Other releases",
    "gdc_rel_total_clemency": "Total clemency releases",
    "gdc_rel_total_maxout": "Total max-out releases",
    "gdc_rel_pct_clemency": "% of releases by clemency",
    "gdc_rel_pct_maxout": "% of releases by max-out",
    "prison_releases_home_county": "Prison releases by home county",
    "county_population": "County population (Census estimate)",
    "reconviction_rate_3yr": "Reconviction rate, all facilities",
    "reconviction_rate_3yr_private": "Reconviction rate, private prisons",
    "reconviction_rate_3yr_state_prison": "Reconviction rate, state prisons",
    "reconviction_rate_3yr_county_ci": "Reconviction rate, county prisons",
    "reconviction_rate_3yr_transition": "Reconviction rate, transition centers",
    "reconviction_rate_3yr_female_all": "Reconviction rate, all female facilities",
    "reconviction_rate_3yr_female_state_prison": "Reconviction rate, female state prisons",
    "reconviction_rate_3yr_female_transition": "Reconviction rate, female transition centers",
}
RECONVICTION = ["reconviction_rate_3yr", "reconviction_rate_3yr_state_prison",
                "reconviction_rate_3yr_private", "reconviction_rate_3yr_county_ci",
                "reconviction_rate_3yr_transition", "reconviction_rate_3yr_female_all",
                "reconviction_rate_3yr_female_state_prison",
                "reconviction_rate_3yr_female_transition"]
COUNTY_NAMES = sorted(COUNTIES)
PLACES = ["Statewide"] + COUNTY_NAMES

# Plain-language definitions of the Friday Report release types (GDC Friday Report, MO-02).
RELEASE_DEFINITIONS = [
    ("Total clemency releases",
     "People released before their sentence ended, by action of the State Board of "
     "Pardons and Paroles: parole, reprieve, commutation, or transfer before the sentence "
     "expires. Includes people released with probation to follow and people released with "
     "no probation to follow."),
    ("Total max-out releases",
     "People released after serving 100% of their court-ordered sentence. Includes people "
     "who go on to a probation term and people released with no supervision to follow."),
    ("Other releases",
     "Releases that are neither clemency nor max-out, including deaths and sentences "
     "modified or overturned by the courts."),
]

# Reentry topics: a search phrase used to find related passages in collected documents,
# and key programs shown as links (name, agency, url, short description).
TOPICS = {
    "Employment": {
        "query": "finding a job after prison, employers hiring people with criminal records, "
                 "job training and career centers",
        "links": [
            ("Federal Bonding Program", "Georgia Department of Labor",
             "https://dol.georgia.gov/node/18206",
             "Free bonds that protect an employer during a new hire's first six months, for "
             "job seekers whose records make them hard to hire, including people with "
             "convictions. Available through Department of Labor career centers."),
        ],
    },
    "Housing": {
        "query": "housing after release from prison, transitional housing, place to live, "
                 "rent and shelter",
        "links": [
            ("Reentry Partnership Housing", "Georgia Department of Community Affairs",
             "https://dca.georgia.gov/node/2781",
             "Short-term housing and food for people on parole or probation who don't have "
             "an approved place to live. Placements go through Community Supervision."),
            ("Housing programs and THOR directory", "Georgia Department of Community Supervision",
             "https://dcs.georgia.gov/node/121",
             "Includes THOR, an online directory of community housing options for people "
             "under supervision."),
        ],
    },
    "Transportation": {
        "query": "transportation after release, getting to work or appointments, driver's "
                 "license, bus and rides",
        "links": [],
    },
    "Health Care & Recovery": {
        "query": "health care after prison, mental health services, substance use treatment "
                 "and recovery, medication",
        "links": [
            ("Returning citizens with mental illness", "Georgia DBHDD",
             "https://dbhdd.georgia.gov/document/publication/collaborative-initiatives-returning-citizens-mental-illness-and-housing/download",
             "How state agencies coordinate mental health care and housing for people "
             "leaving prison with a mental health classification."),
        ],
    },
    "IDs, Finances & Legal Obligations": {
        "query": "state ID and birth certificate after release, fines, fees, restitution, "
                 "child support, pardon, restoring rights, clearing a criminal record",
        "links": [
            ("State ID at release", "Georgia Department of Corrections",
             "https://gdc.georgia.gov/node/1581",
             "Corrections and the Department of Driver Services provide a state ID or "
             "renewed driver's license at release, with help getting documents like a "
             "birth certificate."),
            ("Pardons and Restoration of Rights", "State Board of Pardons and Paroles",
             "https://pap.georgia.gov/node/25",
             "How to apply for a pardon or to restore civil and political rights, such as "
             "serving on a jury or holding office. Applications are online."),
            ("Record restriction", "Georgia Justice Project (community organization)",
             "https://www.gjp.org/record-restriction-expungement/",
             "Guidance on restricting (sealing) criminal records in Georgia."),
        ],
    },
    "Education & Digital Skills": {
        "query": "GED and adult education, college and vocational training, computer and "
                 "digital skills classes",
        "links": [
            ("Adult Education", "Technical College System of Georgia",
             "https://tcsg.edu/?p=65990",
             "Free classes to prepare for the GED or HiSET and to build reading, writing "
             "and math skills, offered through Georgia's technical colleges."),
            ("Adult Education", "Savannah Technical College",
             "https://savannahtech.edu/?p=312",
             "Free GED preparation and other adult education classes in Bryan, Chatham, "
             "Effingham and Liberty counties, in person or online."),
        ],
    },
}
SKIP_IN_TOPICS = ("annual-statistical-reports",)   # statistical tables, not useful here


def label(metric: str) -> str:
    return LABELS.get(metric, metric)


def short_label(metric: str) -> str:
    """'Reconviction rate, all facilities' -> 'All facilities'."""
    text = label(metric).replace("Reconviction rate, ", "")
    return text[:1].upper() + text[1:]


def place_fips(place: str):
    return None if place == "Statewide" else COUNTIES[place]


def fmt_time(value) -> str:
    """Show a timestamp as 'YYYY-MM-DD HH:MM', or 'never' if it is missing."""
    if not isinstance(value, str) or not value:
        return "never"
    return value[:16].replace("T", " ")

def shown(value, suppressed) -> str:
    if suppressed:
        return f"<{SUPPRESS_BELOW}"
    if value is None or pd.isna(value):
        return ""
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def as_float(v):
    return None if v is None or pd.isna(v) else float(v)


def year_of(period):
    m = re.search(r"(20\d{2})", str(period))
    return int(m.group(1)) if m else None


def suppressed_flags(df) -> list:
    if "suppressed" in df.columns:
        return [bool(s) for s in df["suppressed"]]
    return [False] * len(df)


def fmt_pct(value) -> str:
    return "" if value is None else f"{value:.2f}%"


def pct_axis(decimals=2, **kwargs) -> alt.Axis:
    """Axis whose tick labels end in '%' (the values are already percentages)."""
    return alt.Axis(labelExpr=f"format(datum.value, '.{decimals}f') + '%'", **kwargs)


# ---------- citations ----------

def first_url(df):
    if "source_url" in df.columns and df["source_url"].notna().any():
        return df["source_url"].dropna().iloc[0]
    return None


def census_citation() -> str:
    url = SOURCES_BY_KEY.get("census_county_population", {}).get("url", CENSUS_PAGE)
    m = re.search(r"est(20\d{2})", url)
    vintage = f", Vintage {m.group(1)}" if m else ""
    return (f"U.S. Census Bureau, county and state population estimates{vintage} "
            f"([data file]({url}); [about the estimates]({CENSUS_PAGE}))")


def county_report_citation(url) -> str:
    link = f" ([report]({url}))" if url else ""
    return f"Georgia Department of Corrections, Inmate Release by County, Calendar Year{link}"


def cite(*parts):
    st.caption("**Sources:** " + "; ".join(p for p in parts if p) + ".")


# ---------- population and Georgia figures ----------

@st.cache_data(ttl=REFRESH_SECONDS, show_spinner=False)
def population(as_of=None) -> dict:
    """{(fips, year): population} from the Census figures the pipeline collected."""
    pops = {}
    for p in q.periods(POP_METRIC, None, True):
        year = year_of(p)
        if not year:
            continue
        for r in q.compare_counties(POP_METRIC, p, as_of):
            fips = COUNTIES.get(r["county"])
            value = as_float(r["value"])
            if fips and value:
                pops[(str(fips).zfill(5), year)] = int(value)
    return pops


@st.cache_data(ttl=REFRESH_SECONDS, show_spinner=False)
def statewide(metric, as_of=None) -> dict:
    """{year: value} for Georgia statewide figures of one measure."""
    out = {}
    for r in q.time_series(metric, None, as_of=as_of):
        year, value = year_of(r["period"]), as_float(r["value"])
        if year and value:
            out[year] = value
    return out


def nearest(by_year: dict, year):
    """(value, year used): the exact year, else the nearest year available."""
    if not by_year or year is None:
        return None, None
    years = sorted(by_year)
    use = year if year in by_year else (years[-1] if year > years[-1] else years[0])
    return by_year[use], use


def pop_for(fips, period, as_of):
    """Population for a county and a period like 'CY2025'. Returns (population, year used)."""
    if fips is None:
        return None, None
    fips = str(fips).zfill(5)
    by_year = {y: p for (f, y), p in population(as_of).items() if f == fips}
    return nearest(by_year, year_of(period))


def georgia(metric, period, as_of):
    """Georgia statewide figures for one period, or None if not available.
    pct = releases as a percent of Georgia's population."""
    year = year_of(period)
    releases = statewide(metric, as_of).get(year)
    pop, pop_year = nearest(statewide(POP_METRIC, as_of), year)
    if not releases:
        return None
    return {"releases": releases, "population": pop, "pop_year": pop_year,
            "pct": releases / pop * 100 if pop else None}


def add_rates(df, fips_list, period_list, as_of) -> pd.DataFrame:
    """Add population and percent-of-residents columns. Suppressed counts get no rate."""
    df = df.copy()
    found = [pop_for(f, p, as_of) for f, p in zip(fips_list, period_list)]
    df["population"] = [p for p, _ in found]
    df["pop_year"] = [y for _, y in found]
    pcts = []
    for v, p, s in zip(df["value"], df["population"], suppressed_flags(df)):
        v = as_float(v)
        pcts.append(None if s or v is None or not p else v / p * 100)
    df["pct"] = pcts
    df["% of residents"] = [fmt_pct(r) for r in pcts]
    df["Population"] = ["" if not p else f"{int(p):,}" for p in df["population"]]
    return df


def share_of_georgia(df, ga_list) -> list:
    """Each county's count as a percent of Georgia's total for the same period."""
    out = []
    for v, s, ga in zip(df["value"], suppressed_flags(df), ga_list):
        v = as_float(v)
        out.append("" if s or v is None or not ga else f"{v / ga['releases'] * 100:.1f}%")
    return out


def rate_toggle(key, as_of) -> str:
    """Returns COUNT or PCT."""
    if not population(as_of):
        st.caption("Percent-of-residents figures need Census population data, which the "
                   "pipeline collects. Keep it running and check the census_county_population "
                   "row on the Sources page.")
        return COUNT
    return st.radio("Show as", [COUNT, PCT], horizontal=True, key=key)


def pct_note(df, period_list):
    st.caption("% of residents uses U.S. Census Bureau population estimates (July 1 of each "
               "year), and each county is divided by its own population. Rates for small "
               "counties can change a lot from year to year.")
    mismatched = sorted({f"{p} uses {y} population" for p, y in zip(period_list, df["pop_year"])
                         if y and str(y) not in str(p)})
    if mismatched:
        st.caption("Newest population estimates available: " + "; ".join(mismatched) + ".")


GA_NOTE = ("Georgia counts releases whose home county is in Georgia, from the same GDC "
           "report, divided by Georgia's Census population.")
RATE_TABLE = {"Value": "Count", "Population": "Population", "% of residents": "% of residents"}


def county_vs_georgia_chart(years, county, county_vals, ga_vals):
    """Line chart with a solid county line and a dashed Georgia line, each labeled."""
    rows = [{"Year": y, "Place": county, "pct": v} for y, v in zip(years, county_vals)]
    rows += [{"Year": y, "Place": "Georgia", "pct": v} for y, v in zip(years, ga_vals)]
    data = pd.DataFrame(rows).dropna(subset=["pct"])
    places = [p for p in (county, "Georgia") if p in set(data["Place"])]
    colors = [COUNTY_COLOR if p == county else GEORGIA_COLOR for p in places]
    dashes = [[1, 0] if p == county else [6, 4] for p in places]

    color = alt.Color("Place:N", scale=alt.Scale(domain=places, range=colors),
                      legend=alt.Legend(title=None, orient="top"))
    base = alt.Chart(data).encode(
        x=alt.X("Year:N", title="Year", sort=list(years), axis=alt.Axis(labelAngle=0)),
        y=alt.Y("pct:Q", title=PCT, axis=pct_axis(2)),
    )
    lines = base.mark_line(point=True, strokeWidth=2.5).encode(
        color=color,
        strokeDash=alt.StrokeDash("Place:N", scale=alt.Scale(domain=places, range=dashes),
                                  legend=None),
        tooltip=[alt.Tooltip("Place:N"), alt.Tooltip("Year:N"),
                 alt.Tooltip("pct:Q", title=PCT, format=".2f")],
    )
    last = data.groupby("Place", as_index=False).tail(1)
    labels = alt.Chart(last).mark_text(align="left", dx=8, fontSize=13, fontWeight="bold").encode(
        x=alt.X("Year:N", sort=list(years)), y="pct:Q", text="Place:N",
        color=alt.Color("Place:N", scale=alt.Scale(domain=places, range=colors), legend=None),
    )
    return (lines + labels).properties(height=380, padding={"right": 90})


# ---------- cached reads (short cache keeps pages fast but current) ----------

@st.cache_data(ttl=REFRESH_SECONDS, show_spinner=False)
def metrics():
    return q.metrics()


@st.cache_data(ttl=REFRESH_SECONDS, show_spinner=False)
def periods(metric, fips=None, any_county=False):
    return q.periods(metric, fips, any_county)


@st.cache_data(ttl=REFRESH_SECONDS, show_spinner=False)
def time_series(metric, fips, as_of):
    return q.time_series(metric, fips, as_of=as_of)


@st.cache_data(ttl=REFRESH_SECONDS, show_spinner=False)
def compare(metric, period, as_of):
    return q.compare_counties(metric, period, as_of)


@st.cache_data(ttl=REFRESH_SECONDS, show_spinner=False)
def revisions(metric, period, fips):
    return q.revision_history(metric, period, fips)


@st.cache_data(ttl=REFRESH_SECONDS, show_spinner=False)
def sources():
    return q.sources()


@st.cache_data(ttl=3600, show_spinner=False)
def topic_passages(query, as_of):
    rows = q.search_documents(query, k=30, as_of=as_of, include_superseded=False,
                              source_types=None)
    keep = [r for r in rows if not any(s in r["source_url"] for s in SKIP_IN_TOPICS)]
    return keep[:6]


def metric_keys(kind: str) -> list[str]:
    return [m["metric"] for m in metrics() if kind in m["granularity"]]


def definition(metric: str) -> str:
    return next((m["definition"] for m in metrics() if m["metric"] == metric), "")


def to_df(rows) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    if not df.empty and "value" in df.columns:
        flags = df["suppressed"] if "suppressed" in df.columns else [False] * len(df)
        df["Value"] = [shown(v, s) for v, s in zip(df["value"], flags)]
    return df


def table(df: pd.DataFrame, columns: dict):
    columns = {k: v for k, v in columns.items() if k in df.columns}
    st.dataframe(df[list(columns)].rename(columns=columns), hide_index=True,
                 column_config={"Source": st.column_config.LinkColumn("Source")})


def download(df: pd.DataFrame, filename: str):
    skip = {"Value", "% of residents", "Population"}
    cols = [c for c in df.columns if c not in skip]
    st.download_button("Download CSV", df[cols].to_csv(index=False).encode("utf-8"),
                       file_name=filename, mime="text/csv")


def suppression_note(df: pd.DataFrame):
    if "suppressed" in df.columns and df["suppressed"].any():
        st.caption(f"Counts below {SUPPRESS_BELOW} are hidden to protect privacy "
                   f"(shown as <{SUPPRESS_BELOW}).")


def show_passage(r):
    title = r["title"] or r["source_url"]
    if r["source_url"].startswith("http"):
        st.markdown(f"**[{title}]({r['source_url']})**")
    else:
        st.markdown(f"**{title}**")
    tags = [r["source_type"], f"version of {fmt_time(r['version_date'])[:10]}"]
    if r.get("page"):
        tags.append(f"page {r['page']}")
    if r["withdrawn_from_source"]:
        tags.append("removed from source site")
    st.caption(" · ".join(tags))
    st.write(r["text"][:500] + ("…" if len(r["text"]) > 500 else ""))
    if r["note"]:
        st.caption(r["note"])
    st.divider()


# ---------- live panels (refresh themselves) ----------

@st.fragment(run_every=f"{REFRESH_SECONDS}s")
def status_panel():
    f = q.freshness()
    st.caption("Data status · updates automatically")
    st.markdown(f"Last source check: **{fmt_time(f['last_checked'])}**  \n"
                f"Last new document: **{fmt_time(f['last_new_document'])}**  \n"
                f"Last figure change: **{fmt_time(f['last_figure_change'])}**")


@st.fragment(run_every=f"{REFRESH_SECONDS}s")
def changes_panel(since: date):
    rows = q.recent_changes(since)
    if not rows:
        st.info("No new or revised figures in this period.")
        return
    df = pd.DataFrame(rows)
    df["Measure"] = df["metric"].map(label)
    df["Place"] = df["county"].fillna("Statewide")
    df["Before"] = [shown(v, s) for v, s in zip(df["old_value"], df["suppressed"])]
    df["Now"] = [shown(v, s) for v, s in zip(df["new_value"], df["suppressed"])]
    df["Recorded"] = df["changed_at"].map(fmt_time)
    st.caption(f"{len(df)} changes · refreshes every {REFRESH_SECONDS} seconds")
    table(df, {"Recorded": "Recorded", "change_type": "Type", "Measure": "Measure",
               "Place": "Place", "period": "Period", "Before": "Before", "Now": "Now",
               "source_url": "Source"})


# ---------- pages ----------

def overview(as_of):
    st.header("Statewide releases from Georgia prisons")
    df = to_df(time_series("gdc_rel_total", None, as_of))
    if df.empty:
        st.info(NO_DATA)
        return
    latest = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else None
    pct = to_df(time_series("gdc_rel_pct_clemency", None, as_of))
    c1, c2, c3 = st.columns(3)
    c1.metric(f"Total releases, {latest['period']}", f"{latest['value']:,.0f}",
              None if prev is None else f"{latest['value'] - prev['value']:+,.0f} vs previous month")
    if not pct.empty:
        c2.metric(f"Released by clemency, {pct.iloc[-1]['period']}", f"{pct.iloc[-1]['value']:.1f}%")
    c3.metric("Figure last reported", fmt_time(latest["observed_at"]))

    series = {}
    for m in ("gdc_rel_total_clemency", "gdc_rel_total_maxout", "gdc_rel_other"):
        for r in time_series(m, None, as_of):
            series.setdefault(r["period"], {})[label(m)] = as_float(r["value"])
    if series:
        st.subheader("Releases by type, last 48 months")
        st.line_chart(pd.DataFrame.from_dict(series, orient="index").sort_index().tail(48),
                      x_label="Month", y_label="Releases")
    st.caption("Recent months are revised weekly as late data arrives; see Revision history.")

    st.markdown("#### What the release types mean")
    for name, text in RELEASE_DEFINITIONS:
        st.markdown(f"**{name}:** {text}")
    cite(f"Georgia Department of Corrections, Friday Report, page MO-02 "
         f"([latest edition]({latest['source_url']}))")


def county_trends(as_of):
    st.header("County trends")
    keys = metric_keys("county")
    if not keys:
        st.info(NO_DATA)
        return
    default = COUNTY_NAMES.index("Chatham") if "Chatham" in COUNTY_NAMES else 0
    if len(keys) == 1:
        metric = keys[0]
        county = st.selectbox("County", COUNTY_NAMES, index=default)
        st.caption(f"**{label(metric)}.** {definition(metric)}")
    else:
        c1, c2 = st.columns(2)
        county = c1.selectbox("County", COUNTY_NAMES, index=default)
        metric = c2.selectbox("Measure", keys, format_func=label)
        st.caption(definition(metric))
    mode = rate_toggle("trends_rate", as_of)

    df = to_df(time_series(metric, COUNTIES[county], as_of))
    if df.empty:
        st.info(f"No data for {county} yet.")
        return
    ga_list = [georgia(metric, p, as_of) for p in df["period"]]
    has_ga = any(ga_list)

    if mode == COUNT:
        chart = pd.DataFrame({"Year": df["period"],
                              county: [as_float(v) for v in df["value"]]})
        st.line_chart(chart, x="Year", y=county, x_label="Year", y_label="People released")
        if has_ga:
            df["% of Georgia"] = share_of_georgia(df, ga_list)
    else:
        df = add_rates(df, [COUNTIES[county]] * len(df), list(df["period"]), as_of)
        county_vals = [as_float(v) for v in df["pct"]]
        ga_vals = [g["pct"] if g and g["pct"] else None for g in ga_list]
        if has_ga:
            df["Georgia"] = [fmt_pct(v) for v in ga_vals]
            df["vs. Georgia"] = ["" if c is None or not g else f"{c / g:.1f}×"
                                 for c, g in zip(county_vals, ga_vals)]
        st.altair_chart(county_vs_georgia_chart(list(df["period"]), county, county_vals,
                                                ga_vals if has_ga else [None] * len(df)),
                        width="stretch")
    suppression_note(df)

    if mode == COUNT:
        table(df, {"period": "Period", "Value": "Value", "% of Georgia": "% of Georgia",
                   "observed_at": "Reported", "source_url": "Source"})
        if has_ga:
            st.caption(f"% of Georgia is {county}'s share of all releases to Georgia counties "
                       "that year. " + GA_NOTE)
        cite(county_report_citation(first_url(df)))
    else:
        pct_note(df, list(df["period"]))
        table(df, {"period": "Period", **RATE_TABLE, "Georgia": "Georgia (% of residents)",
                   "vs. Georgia": "vs. Georgia", "observed_at": "Reported",
                   "source_url": "Source"})
        if has_ga:
            st.caption("vs. Georgia shows the county's rate as a multiple of Georgia's "
                       "(1.0× = same as Georgia, 2.0× = twice Georgia's rate). " + GA_NOTE)
        cite(county_report_citation(first_url(df)), census_citation())
    download(df, f"{county}_{metric}.csv")


def compare_counties(as_of):
    st.header("Compare counties")
    keys = metric_keys("county")
    if not keys:
        st.info(NO_DATA)
        return
    if len(keys) == 1:
        metric = keys[0]
        options = periods(metric, any_county=True)
        if not options:
            st.info(NO_DATA)
            return
        period = st.selectbox("Year", options, index=len(options) - 1)
        st.caption(f"**{label(metric)}.** {definition(metric)}")
    else:
        c1, c2 = st.columns(2)
        metric = c1.selectbox("Measure", keys, format_func=label)
        options = periods(metric, any_county=True)
        if not options:
            st.info(NO_DATA)
            return
        period = c2.selectbox("Period", options, index=len(options) - 1)
        st.caption(definition(metric))
    mode = rate_toggle("compare_rate", as_of)

    df = to_df(compare(metric, period, as_of))
    if df.empty:
        st.info("No county data for this period.")
        return
    ga = georgia(metric, period, as_of)
    ga_rate = None

    if mode == COUNT:
        field, title, fmt = "value", "People released", ","
        x_axis = alt.Axis(format=",d", tickCount=10)
        if ga:
            df["% of Georgia"] = share_of_georgia(df, [ga] * len(df))
    else:
        df = add_rates(df, [COUNTIES.get(c) for c in df["county"]], [period] * len(df), as_of)
        field, title, fmt = "pct", PCT, ".2f"
        x_axis = pct_axis(2, tickCount=10)
        if ga and ga["pct"]:
            ga_rate = ga["pct"]
            df["vs. Georgia"] = ["" if r is None else f"{float(r) / ga_rate:.1f}×"
                                 for r in df[field]]
    df = df.sort_values(field, ascending=False, na_position="last")

    if ga and mode == COUNT:
        st.markdown(f"**Georgia, {period}:** {ga['releases']:,.0f} releases")
    elif ga_rate is not None:
        st.markdown(f"**Georgia, {period}:** {fmt_pct(ga_rate)} of residents "
                    "(dashed red line)")

    # Chart only counties with a shown value; suppressed counts are never plotted.
    flags = pd.Series(suppressed_flags(df), index=df.index)
    plot = df[~flags & df[field].notna()].copy()
    plot[field] = [as_float(v) for v in plot[field]]
    if not plot.empty:
        bars = alt.Chart(plot).mark_bar(color=COUNTY_COLOR).encode(
            x=alt.X(f"{field}:Q", title=title, axis=x_axis),
            y=alt.Y("county:N", sort="-x", title="County",
                    axis=alt.Axis(labelOverlap=False, labelLimit=200)),
            tooltip=[alt.Tooltip("county:N", title="County"),
                     alt.Tooltip(f"{field}:Q", title=title, format=fmt)],
        )
        layers = bars
        if ga_rate is not None:
            ga_data = pd.DataFrame({"georgia": [ga_rate],
                                    "label": [f"Georgia: {fmt_pct(ga_rate)}"]})
            line = alt.Chart(ga_data).mark_rule(
                color=GEORGIA_COLOR, strokeDash=[6, 4], size=2).encode(
                x="georgia:Q",
                tooltip=[alt.Tooltip("georgia:Q", title="Georgia", format=fmt)])
            text = alt.Chart(ga_data).mark_text(
                align="left", dx=6, dy=-8, baseline="bottom", fontSize=13,
                fontWeight="bold", color=GEORGIA_COLOR).encode(
                x="georgia:Q", y=alt.value(0), text="label:N")
            layers = bars + line + text
        st.altair_chart(layers.properties(height=max(300, 24 * len(plot)),
                                          padding={"top": 24}),
                        width="stretch")

    shown_counties = set(plot["county"])
    hidden = sorted(c for c in COUNTY_NAMES if c not in shown_counties)
    if hidden:
        st.caption(f"Not shown: {', '.join(hidden)}. Counts from 1 to {SUPPRESS_BELOW - 1} are "
                   "hidden to protect privacy, and some counties may have no figure.")

    if mode == COUNT:
        table(df, {"county": "County", "Value": "Value", "% of Georgia": "% of Georgia",
                   "observed_at": "Reported", "source_url": "Source"})
        if ga:
            st.caption("% of Georgia is each county's share of all releases to Georgia "
                       "counties that year. " + GA_NOTE)
        cite(county_report_citation(first_url(df)))
    else:
        pct_note(df, [period] * len(df))
        table(df, {"county": "County", **RATE_TABLE, "vs. Georgia": "vs. Georgia",
                   "observed_at": "Reported", "source_url": "Source"})
        if ga_rate is not None:
            st.caption("vs. Georgia shows each county's rate as a multiple of Georgia's "
                       "(1.0× = same as Georgia, 2.0× = twice Georgia's rate). " + GA_NOTE)
        cite(county_report_citation(first_url(df)), census_citation())
    download(df, f"counties_{metric}_{period}.csv")


def reconviction(as_of):
    st.header("3-year felony reconviction rates (statewide)")
    st.caption("Percent of people released from Georgia prisons who were convicted of a new "
               "felony within three years, by the year they were released. The Georgia "
               "Department of Corrections doesn't publish these rates by county.")
    picked = st.multiselect("Facility types", RECONVICTION,
                            default=["reconviction_rate_3yr"], format_func=short_label,
                            help="Pick one, or add more to compare them on the same chart.")

    series, latest = {}, None
    for m in RECONVICTION:
        rows = time_series(m, None, as_of)
        if m == "reconviction_rate_3yr" and rows:
            latest = rows[-1]
        if m not in picked:
            continue
        for r in rows:
            series.setdefault(r["period"], {})[short_label(m)] = as_float(r["value"])

    if latest is None and not series:
        st.info(NO_DATA)
        return
    if latest:
        st.metric(f"All facilities, released in {latest['period']}",
                  f"{float(latest['value']):.1f}%")
    if not picked:
        st.info("Pick at least one facility type above.")
        return
    if not series:
        st.info("No data for these facility types yet.")
        return

    df = pd.DataFrame.from_dict(series, orient="index").sort_index()
    order = [short_label(m) for m in picked if short_label(m) in df.columns]
    df = df[order]
    long = (df.reset_index(names="Year")
              .melt(id_vars="Year", var_name="Facility", value_name="pct")
              .dropna(subset=["pct"]))
    chart = alt.Chart(long).mark_line(point=True, strokeWidth=2.5).encode(
        x=alt.X("Year:N", title="Release year (state fiscal year)", sort=list(df.index),
                axis=alt.Axis(labelAngle=0)),
        y=alt.Y("pct:Q", title="% reconvicted within 3 years", scale=alt.Scale(zero=True),
                axis=pct_axis(0)),
        color=alt.Color("Facility:N", sort=order, scale=alt.Scale(scheme="tableau10"),
                        legend=alt.Legend(title=None, orient="top", columns=4,
                                          labelLimit=300, symbolSize=120)),
        tooltip=[alt.Tooltip("Facility:N"), alt.Tooltip("Year:N", title="Release year"),
                 alt.Tooltip("pct:Q", title="% reconvicted", format=".1f")],
    ).properties(height=380)
    st.altair_chart(chart, width="stretch")

    shown_table = df.apply(lambda col: col.map(lambda v: "" if pd.isna(v) else f"{v:.1f}%"))
    st.dataframe(shown_table.rename_axis("Release year"))
    st.download_button("Download CSV", df.to_csv(index_label="Release year").encode("utf-8"),
                       file_name="reconviction_rates.csv", mime="text/csv")
    st.caption("FY is Georgia's state fiscal year, July 1 to June 30. A reconviction is a new "
               "felony conviction within three years of release.")
    if latest:
        cite(f"Georgia Department of Corrections, Office of Data Management & Research, "
             f"FY Recidivism Rates (Felony Reconviction) ([report]({latest['source_url']}))")


def revision_history(as_of):
    st.header("Revision history")
    st.caption("Every value a source has reported for one figure, oldest first.")
    all_metrics = [m["metric"] for m in metrics()]
    if not all_metrics:
        st.info(NO_DATA)
        return
    c1, c2, c3 = st.columns(3)
    metric = c1.selectbox("Measure", all_metrics, format_func=label)
    place = c2.selectbox("Place", PLACES)
    options = periods(metric, place_fips(place))
    if not options:
        st.info("No data for this measure and place.")
        return
    period = c3.selectbox("Period", options, index=len(options) - 1)
    df = to_df(revisions(metric, period, place_fips(place)))
    if df.empty:
        st.info("No data for this figure.")
        return
    changes = max(int(df["changed"].sum()) - 1, 0)
    st.markdown(f"Reported **{len(df)}** times · changed **{changes}** times")
    if changes:
        chart = pd.DataFrame({"Reported": df["observed_at"],
                              label(metric): [as_float(v) for v in df["value"]]})
        st.line_chart(chart, x="Reported", y=label(metric),
                      x_label="Date reported", y_label=label(metric))
    else:
        st.caption("The source reported the same value every time, so there's no chart.")
    suppression_note(df)
    df["Changed"] = df["changed"].map({True: "yes", False: ""})
    table(df, {"observed_at": "Reported", "Value": "Value", "Changed": "Changed",
               "source_url": "Source"})
    st.caption("Each row links to the source document that reported that value.")
    download(df, f"revisions_{metric}_{period}.csv")


def reentry_resources(as_of):
    st.header("Reentry resources")
    st.caption("Programs and information for people returning home from prison, by need. "
               "Programs change, so check each link for current eligibility and contacts.")
    topic = st.radio("Topic", list(TOPICS), horizontal=True, label_visibility="collapsed")
    info = TOPICS[topic]

    st.subheader("Key programs")
    if info["links"]:
        for name, agency, url, desc in info["links"]:
            st.markdown(f"**[{name}]({url})** · {agency}  \n{desc}")
        st.caption("Program descriptions summarize each organization's own page, linked "
                   "above. The linked pages are the official source.")
    else:
        st.info("No programs have been added for this topic yet.")

    st.subheader("From collected documents")
    with st.spinner("Finding related passages. The first time takes longer."):
        results = topic_passages(info["query"], as_of)
    if not results:
        st.info("No related passages yet. New sources are added as the pipeline collects them.")
        return
    st.caption("Closest matches from state reports and community organizations, each linked "
               "to its source. Community pages are perspective, not official information.")
    for r in results:
        show_passage(r)


def whats_new(as_of):
    st.header("What's new")
    since = st.date_input("Show new and revised figures since",
                          value=date.today() - timedelta(days=7), max_value=date.today())
    changes_panel(since)
    st.caption("Each row links to the source document that reported the figure.")


def sources_page(as_of):
    st.header("Sources")
    df = pd.DataFrame(sources())
    if df.empty:
        st.info("No sources loaded. Start the pipeline once to register them.")
        return
    df["last_checked"] = df["last_checked"].map(fmt_time)
    df["last_new_version"] = df["last_new_version"].map(fmt_time)
    st.dataframe(df.rename(columns={"key": "Key", "agency": "Agency", "source_type": "Type",
                                    "url": "URL", "versions": "Versions stored",
                                    "parse_errors": "Parse errors",
                                    "last_new_version": "Last new version",
                                    "last_checked": "Last checked"}),
                 hide_index=True, column_config={"URL": st.column_config.LinkColumn("URL")})
    st.subheader("Check a source now")
    key = st.selectbox("Source", df["key"])
    if st.button("Check now"):
        st.success(q.request_refresh(key))
    st.caption("Checks happen automatically on a schedule. "
               "This button only works while the pipeline is running.")


def footer():
    st.divider()
    st.caption(
        "**About this data.** Statistics come from the Georgia Department of Corrections "
        "(Friday Report; Inmate Release by County; 3-Year Felony Reconviction reports) and the "
        "U.S. Census Bureau (county and state population estimates). Reentry resources link to "
        "Georgia state agencies and community organizations; community pages are perspective, "
        "not official information. Every figure links to its source document, and the Sources "
        "page lists every source with its address. This dashboard is independent and not "
        "affiliated with any agency or organization listed. Check figures against the original "
        "documents before citing them.")


PAGES = {
    "Overview": overview,
    "County trends": county_trends,
    "Compare counties": compare_counties,
    "Reconviction rates": reconviction,
    "Reentry resources": reentry_resources,
    "Revision history": revision_history,
    "What's new": whats_new,
    "Sources": sources_page,
}

# ---------- layout ----------

with st.sidebar:
    st.title("South Georgia Reentry Data")
    page = st.radio("Page", list(PAGES), label_visibility="collapsed")
    st.divider()
    past = st.checkbox("Show data as reported on a past date")
    as_of = st.date_input("As of", value=date.today(), max_value=date.today()) if past else None
    st.divider()
    try:
        status_panel()
    except Exception:
        st.caption("Database not reachable.")

if as_of:
    st.warning(f"Showing data as the sources reported it on {as_of:%B %d, %Y}.")

try:
    PAGES[page](as_of)
except Exception as e:                      # e.g. database not running
    st.error(f"Could not load data: {e}")
    st.caption("Check that PostgreSQL is running and that the passwords in .env are correct.")

footer()