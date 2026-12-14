"""South Georgia Reentry Data: dashboard.
Run with the pipeline running in another terminal:  streamlit run app.py"""
from datetime import date, timedelta

import pandas as pd
import streamlit as st

from reentry import queries as q
from reentry.config import COUNTIES, SUPPRESS_BELOW

st.set_page_config(page_title="South Georgia Reentry Data", layout="wide")

REFRESH_SECONDS = 60   # new data appears within about a minute of the pipeline saving it
NO_DATA = "No data yet. Run the backfill commands and keep the pipeline running."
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
    "reconviction_rate_3yr": "3-year felony reconviction rate",
}
COUNTY_NAMES = sorted(COUNTIES)
PLACES = ["Statewide"] + COUNTY_NAMES
SOURCE_TYPES = ["state", "county", "research", "expert", "community"]


def label(metric: str) -> str:
    return LABELS.get(metric, metric)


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
    st.dataframe(df[list(columns)].rename(columns=columns), hide_index=True,
                 column_config={"Source": st.column_config.LinkColumn("Source")})


def download(df: pd.DataFrame, filename: str):
    cols = [c for c in df.columns if c != "Value"]
    st.download_button("Download CSV", df[cols].to_csv(index=False).encode("utf-8"),
                       file_name=filename, mime="text/csv")


def suppression_note(df: pd.DataFrame):
    if "suppressed" in df.columns and df["suppressed"].any():
        st.caption(f"Counts below {SUPPRESS_BELOW} are hidden to protect privacy "
                   f"(shown as <{SUPPRESS_BELOW}).")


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
            series.setdefault(r["period"], {})[label(m)] = r["value"]
    if series:
        st.subheader("Releases by type, last 48 months")
        st.line_chart(pd.DataFrame.from_dict(series, orient="index").sort_index().tail(48))
    st.caption(f"Source: Georgia Department of Corrections Friday Report "
               f"([latest edition]({latest['source_url']})). Recent months are revised weekly "
               "as late data arrives; see Revision history.")


def county_trends(as_of):
    st.header("County trends")
    keys = metric_keys("county")
    if not keys:
        st.info(NO_DATA)
        return
    c1, c2 = st.columns(2)
    county = c1.selectbox("County", COUNTY_NAMES,
                          index=COUNTY_NAMES.index("Chatham") if "Chatham" in COUNTY_NAMES else 0)
    metric = c2.selectbox("Measure", keys, format_func=label)
    st.caption(definition(metric))
    df = to_df(time_series(metric, COUNTIES[county], as_of))
    if df.empty:
        st.info(f"No data for {county} yet.")
        return
    st.line_chart(df, x="period", y="value")
    suppression_note(df)
    table(df, {"period": "Period", "Value": "Value", "observed_at": "Reported",
               "source_url": "Source"})
    download(df, f"{county}_{metric}.csv")


def compare_counties(as_of):
    st.header("Compare counties")
    keys = metric_keys("county")
    if not keys:
        st.info(NO_DATA)
        return
    c1, c2 = st.columns(2)
    metric = c1.selectbox("Measure", keys, format_func=label)
    options = periods(metric, any_county=True)
    if not options:
        st.info(NO_DATA)
        return
    period = c2.selectbox("Period", options, index=len(options) - 1)
    df = to_df(compare(metric, period, as_of))
    if df.empty:
        st.info("No county data for this period.")
        return
    df = df.sort_values("value", ascending=False, na_position="last")
    st.bar_chart(df, x="county", y="value")
    suppression_note(df)
    table(df, {"county": "County", "Value": "Value", "observed_at": "Reported",
               "source_url": "Source"})
    download(df, f"counties_{metric}_{period}.csv")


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
    st.line_chart(df, x="observed_at", y="value")
    suppression_note(df)
    df["Changed"] = df["changed"].map({True: "yes", False: ""})
    table(df, {"observed_at": "Reported", "Value": "Value", "Changed": "Changed",
               "source_url": "Source"})
    download(df, f"revisions_{metric}_{period}.csv")


def search_documents(as_of):
    st.header("Search documents")
    with st.form("search"):
        text = st.text_input("Search reports, research, expert input and community pages",
                             placeholder="e.g. housing assistance after release")
        c1, c2, c3 = st.columns(3)
        types = c1.multiselect("Source types", SOURCE_TYPES)
        k = c2.slider("Number of results", 5, 30, 10)
        older = c3.checkbox("Include older versions")
        go = st.form_submit_button("Search")
    if not (go and text.strip()):
        return
    with st.spinner("Searching. The first search loads the language model and takes longer."):
        results = q.search_documents(text, k=k, as_of=as_of, include_superseded=older,
                                     source_types=types or None)
    if not results:
        st.info("No matching passages.")
        return
    for r in results:
        title = r["title"] or r["source_url"]
        if r["source_url"].startswith("http"):
            st.markdown(f"**[{title}]({r['source_url']})**")
        else:
            st.markdown(f"**{title}**")
        tags = [r["source_type"], f"version of {fmt_time(r['version_date'])[:10]}"]
        if r.get("page"):
            tags.append(f"page {r['page']}")
        if r["newer_version_exists"]:
            tags.append("newer version exists")
        if r["withdrawn_from_source"]:
            tags.append("removed from source site")
        st.caption(" · ".join(tags))
        st.write(r["text"][:600] + ("…" if len(r["text"]) > 600 else ""))
        if r["note"]:
            st.caption(r["note"])
        st.divider()


def whats_new(as_of):
    st.header("What's new")
    since = st.date_input("Show new and revised figures since",
                          value=date.today() - timedelta(days=7), max_value=date.today())
    changes_panel(since)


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


def expert_input(as_of):
    st.header("Submit expert input")
    st.caption("Submissions are reviewed before they become searchable, and are always labeled "
               "as expert perspective, not official statistics.")
    with st.form("expert", clear_on_submit=True):
        name = st.text_input("Name")
        credentials = st.text_input("Credentials")
        affiliation = st.text_input("Affiliation")
        text = st.text_area("Your input", height=200)
        consent = st.checkbox("I agree to have this input stored, shown, and cited with my "
                              "name and affiliation.")
        sent = st.form_submit_button("Submit for review")
    if sent:
        if not all(v.strip() for v in (name, credentials, affiliation, text)):
            st.error("Please fill in every field.")
        elif not consent:
            st.error("Consent is required.")
        else:
            q.submit_expert_input(name.strip(), credentials.strip(), affiliation.strip(),
                                  text.strip())
            st.success("Thank you. Your input is waiting for review.")


PAGES = {
    "Overview": overview,
    "County trends": county_trends,
    "Compare counties": compare_counties,
    "Revision history": revision_history,
    "Search documents": search_documents,
    "What's new": whats_new,
    "Sources": sources_page,
    "Submit expert input": expert_input,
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