# South Georgia Reentry Data

A dashboard that brings together official information about people coming home from
Georgia prisons, for the 43 counties of the Southern District of Georgia. It collects
public reports on its own, keeps every version of every number, and shows it all as
charts, tables and resource links in your web browser.

It runs on your own computer (Mac or Windows). Nothing is sent anywhere else.

Created by Karl Lebantino as part of INST 490 at the University of Maryland, College Park.

> **Status: early development.** The numbers are read automatically from government
> reports and are still being checked. Before you cite a figure, compare it with the
> original report. Every figure in the dashboard links to its source.

---

## What you can do with it

- See **how many people are released** from Georgia prisons each month, and how.
- See **how many people return to each county**, as a count or as a **share of the
  county's residents**, and how each county compares with **Georgia as a whole**.
- See **how often people are convicted of a new felony** within three years of release.
- Find **reentry programs** that serve these 43 counties, for jobs, housing,
  transportation, health care, IDs and legal needs, and education.
- See **what changed**: when a report revises a number, both the old and new values are kept.

---

## The pages

Pick a page from the menu on the left.

| Page | What it shows |
|---|---|
| **Overview** | Statewide prison releases each month for the last 48 months, by type of release, with a plain-language definition of each type. |
| **County trends** | One county over several years. Choose **Count** (number of people) or **% of residents** (people released as a share of the county's population). In % of residents, a dashed red line shows Georgia for comparison. |
| **Compare counties** | All counties side by side for one year, from highest to lowest. A dashed red line marks Georgia. |
| **Reconviction rates** | Statewide percent of people convicted of a new felony within three years of release, by type of facility. Add or remove facility types to compare them. |
| **Reentry resources** | Programs by need: Employment, Housing, Transportation, Health Care & Recovery, IDs/Finances & Legal Obligations, and Education & Digital Skills. Each topic shows key programs with links, plus related passages from the collected documents. |
| **Revision history** | Every value a report has given for one figure over time, so you can see when and how it was corrected. |
| **What's new** | Figures that are new or were changed recently. |
| **Sources** | Every source the app watches: when it was last checked, how many versions are saved, and any problems. The **Check now** button checks a source right away. |

**Looking back in time:** tick **"Show data as reported on a past date"** in the left
menu to see what the sources said on an earlier day.

**Downloading:** most pages have a **Download CSV** button, which saves the table as a
file you can open in Excel or Google Sheets.

---

## Terms used in the dashboard

| Term | Meaning |
|---|---|
| **Release** | A person leaving a Georgia Department of Corrections prison. |
| **Home county** | The county the released person is from. |
| **Clemency release** | Released before the sentence ended, by decision of the State Board of Pardons and Paroles (mostly parole). |
| **Max-out release** | Released after serving the full prison sentence. Some go on to probation; some have no supervision at all. |
| **Other releases** | Neither of the above, including deaths and sentences changed or overturned by a court. |
| **Reconviction** | A new felony conviction within three years of release. |
| **% of residents** | People released in a year, divided by that county's population, as a percent. Each county is measured against its own population, which makes small and large counties comparable. |
| **vs. Georgia** | How a county's rate compares with Georgia's. **1.0×** means the same as Georgia; **2.0×** means twice Georgia's rate. |
| **% of Georgia** | A county's share of all people released to Georgia counties that year. |
| **FY / CY** | FY is Georgia's state fiscal year (July 1 to June 30). CY is the calendar year. |

---

## Where the information comes from

| Source | What it provides |
|---|---|
| **Georgia Department of Corrections** | Weekly *Friday Report* (monthly releases by type), *Inmate Release by County* (releases by home county), and *3-Year Felony Reconviction* reports. |
| **U.S. Census Bureau** | Population of each county and of Georgia, used for "% of residents" and the Georgia comparison. |
| **Georgia state agencies** | Reentry program pages from Corrections, Community Supervision, Labor, Community Affairs, Behavioral Health (DBHDD), Pardons and Paroles, Georgia Pathways (Medicaid), the Georgia courts, the Georgia Public Library Service, and the Technical College System of Georgia. |
| **Regional government** | The Coastal Regional Commission's public transit service (Coastal Regional Coaches). |
| **Research** | National Institute of Justice and Bureau of Justice Statistics. |
| **Community organizations** | Websites of Georgia community groups chosen by the project's client: 9to5 Georgia, A Better Glynn, Barred Business, Black Men Decide, Coalition for the People's Agenda, Collective Renaissance Guild, GALEO, Georgia Justice Project, Georgia Muslim Voter Project, Latino Community Fund, Migrant Equity Southeast, Peach Concerned Citizens, ProGeorgia, RestoreHER U.S. America, and Women on the Rise Georgia. Their pages are labeled as **perspective**, not official information, and are never used for statistics. |

The full list, with web addresses, is on the **Sources** page. A record of every source
added or removed, and why, is at the bottom of `config/sources.yaml`.

### Good to know

- **Small numbers are hidden.** County counts from 1 to 9 are hidden to protect privacy.
  Those counties are listed under the chart as "Not shown".
- **Only totals are collected.** Nothing about individual people is collected or stored.
- **Reconviction rates are statewide only.** The Department of Corrections doesn't
  publish them by county.
- **Recent months change.** The Friday Report revises recent months each week as late
  information arrives. See **Revision history**.
- **The Georgia comparison** counts people released to any Georgia county (not other
  states), divided by Georgia's population.
- **Small counties can jump around.** A few more or fewer releases can change a small
  county's percentage a lot from one year to the next.
- **Programs change.** Reentry programs can end or change their rules. Check each
  program's own page, and review the list every few months.

---

## Counties covered

| Area | Counties |
|---|---|
| Augusta | Burke, Columbia, Glascock, Jefferson, Lincoln, McDuffie, Richmond, Taliaferro, Warren, Wilkes |
| Brunswick | Appling, Camden, Glynn, Jeff Davis, Long, McIntosh, Wayne |
| Dublin | Dodge, Johnson, Laurens, Montgomery, Telfair, Treutlen, Wheeler |
| Savannah | Bryan, Chatham, Effingham, Liberty |
| Statesboro | Bulloch, Candler, Emanuel, Evans, Jenkins, Screven, Tattnall, Toombs |
| Waycross | Atkinson, Bacon, Brantley, Charlton, Coffee, Pierce, Ware |

---

## What you need

- A **Mac or Windows** computer with about **5 GB of free space**.
- **Python** version 3.11, 3.12 or 3.13, from [python.org](https://www.python.org). On
  Windows, tick **"Add python.exe to PATH"** when installing.
- **PostgreSQL** version 15 or newer, from [postgresql.org](https://www.postgresql.org).
  This is the database that stores everything. Its installer includes **pgAdmin**, the
  program you'll use to set it up.
- **VS Code**, from [code.visualstudio.com](https://code.visualstudio.com). A free
  program for opening the project and typing commands.

The first time the app reads a document, it downloads a search model (about 1.3 GB).
This happens on its own.

---

## Setting it up (one time)

You'll type a few commands. In these instructions, **"the terminal"** means the panel at
the bottom of VS Code where you type commands. Open it with **Terminal → New Terminal**.
Type each command exactly as shown and press **Return** (Mac) or **Enter** (Windows).

### Step 1: Get the project

On the GitHub page, click **Code → Download ZIP** and unzip it. Open VS Code, choose
**File → Open Folder**, and pick the unzipped folder.

If you want everything stored on an external drive, move the folder there **first**. See
"Storing data on an external drive" below.

### Step 2: Set up Python for this project

This creates a private space (called an **environment**) with the tools the app needs.

**Mac:**
```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows:**
```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

The last command takes a few minutes. If Windows says *"running scripts is disabled on
this system"*, run this once, then try the second line again:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

### Step 3: Create the database

1. Open **pgAdmin** and connect with the password you chose when installing PostgreSQL.
2. Right-click **Databases → Create → Database**, give it a name (for example
   `reentry`), and click **Save**.
3. Click your new database, then **Tools → Query Tool**.
4. In the Query Tool, open the file `db/schema.sql` from the project folder (folder icon)
   and click **Run** (▶).
5. Clear the Query Tool, then run these two lines with passwords of your own choosing:
   ```sql
   ALTER ROLE pipeline_role PASSWORD 'choose-a-password';
   ALTER ROLE app_reader   PASSWORD 'choose-another-password';
   ```

### Step 4: Create the settings file

In VS Code, choose **File → New Text File** and type the following, using your own
database name, passwords and email:
```
DB_NAME=reentry
PIPELINE_PASSWORD=choose-a-password
READER_PASSWORD=choose-another-password
REENTRY_USER_AGENT=south-ga-reentry/0.4 (research; contact: you@example.org)
```
Choose **File → Save As**, name it exactly **`.env`** (with the dot), and save it in the
project folder, next to `app.py`.

- The email tells the websites being checked who to contact. Use your real one.
- On Windows, don't use Notepad; it may save the file as `.env.txt`, which won't work.
- **Never share or upload `.env`.** It contains your passwords.

### Step 5: Load past reports (one time)

This downloads past Friday Reports and yearly reports. It can take a while. Wait for each
command to finish (you'll see the prompt again) before typing the next one.
```bash
python -m reentry.backfill friday --start 2024-01-05
python -m reentry.backfill yearly gdc_release_profile_fy
```

### Step 6: Start the app

Follow "Using it day to day" below. The first time the collector runs, it also gets
everything else within a few minutes to an hour: the county report, the reconviction
report, Census population, the reentry resource pages, and the community websites.

---

## Using it day to day

Once the setup is done and past reports are loaded, this is all you need each time.

### 1. Open the project

In VS Code, choose **File → Open Folder** and pick the project folder.

### 2. Start the collector (Terminal 1)

Open a terminal with **Terminal → New Terminal** and type:

**Mac:**
```bash
source .venv/bin/activate
python -m reentry.pipeline
```

**Windows:**
```powershell
.venv\Scripts\Activate.ps1
python -m reentry.pipeline
```

Leave it running. It checks the sources for new information on its own schedule.

### 3. Start the dashboard (Terminal 2)

Click the **+** in the terminal panel to open a second terminal, then type:

**Mac:**
```bash
source .venv/bin/activate
streamlit run app.py
```

**Windows:**
```powershell
.venv\Scripts\Activate.ps1
streamlit run app.py
```

Then open **http://localhost:8501** in your web browser.

### 4. When you're done

Click in each terminal and press **Ctrl + C** (Mac and Windows).

**Just want to look?** You can skip Terminal 1 and only start the dashboard. You'll see
everything already collected, but nothing new will arrive until the collector runs again.

### Occasional commands

You only need these after making changes. Run them in a terminal with the environment
turned on (you'll see `(.venv)` at the start of the line).

| When | What to type |
|---|---|
| After editing `config/sources.yaml` | `python -m reentry.check_sources`, then stop and restart the collector |
| After changing a parser's `VERSION` number | `python -m reentry.reparse source_key`, using the source's `key:` from `sources.yaml` |
| After editing `app.py` | Click **Rerun** at the top right of the dashboard, or stop and restart it |

### How updates work

- **The collector checks the sources on a schedule**, only while it's running and the
  computer is awake: the Friday Report every 30 minutes, the county report hourly, most
  other sources daily or weekly. It only saves a file if it changed.
- **You don't need to run it all the time.** Most sources update weekly (the Friday
  Report) or a few times a year. Running the collector once a week until it has checked
  everything is enough for most uses.
- **The dashboard only displays what's been collected.** It refreshes about once a minute.
- If the computer was off, the collector catches up on missed Friday Reports (up to
  8 weeks back) when you start it again.
- If one source has a problem (for example, its website is down), the others keep going,
  and the problem source is tried again later.
- To check a source right away, use the **Check now** button on the **Sources** page
  (the collector must be running).

---

## Once a year: update the Census link

Each spring, the U.S. Census Bureau publishes new population estimates at a new address
(for example, `2020-2026/.../co-est2026-alldata.csv`). When that happens:

1. Find the new file on the Census Bureau's
   [County Population Totals](https://www.census.gov/data/tables/time-series/demo/popest/2020s-counties-total.html)
   page (the "all data" file for counties).
2. In `config/sources.yaml`, change only the `url:` line under `census_county_population`.
   Don't change the `key:` line.
3. Stop the collector (**Ctrl + C**) and start it again.

The new estimates are saved alongside the old ones, and the dashboard's citation updates
automatically.

---

## Every few months: review the reentry resources

Programs end, move or change their rules (Georgia Pathways, for example, changes on
January 1, 2027). Every few months:

1. Open each link on the **Reentry resources** page and confirm the program still exists
   and still serves these counties.
2. Update or remove anything that has changed: the links and descriptions are in the
   `TOPICS` list near the top of `app.py`, and the matching sources are in
   `config/sources.yaml`.
3. Record what you removed or added, and why, in the notes at the bottom of
   `config/sources.yaml`.

---

## Storing data on an external drive

The app saves to three places: downloaded files (the `raw` folder), the search model,
and the database. To keep all three on an external drive:

- Move the project folder to the drive **before the first run**. The database remembers
  where each downloaded file is, so moving the folder later breaks those links.
- Create the environment (Step 2) **after** moving the folder.
- Plug in the drive before starting PostgreSQL or the app.

### Mac

The drive must be formatted **APFS** or **Mac OS Extended** (check in Disk Utility).

1. Add this line to `.env`: `HF_HOME=/Volumes/YourDrive/reentry-cache/huggingface`
2. In Finder, choose **Get Info** on the drive and untick **"Ignore ownership on this volume"**.
3. In the terminal, create a folder for the database (skip the second line if you use Postgres.app):
   ```bash
   sudo mkdir /Volumes/YourDrive/pgdata
   sudo chown postgres /Volumes/YourDrive/pgdata
   ```
4. In pgAdmin, connected to the `postgres` database, run:
   ```sql
   CREATE TABLESPACE external_drive LOCATION '/Volumes/YourDrive/pgdata';
   CREATE DATABASE reentry TABLESPACE external_drive;
   ```

### Windows

The drive must be formatted **NTFS** (right-click it in File Explorer → **Properties**).

1. Give the drive a fixed letter: **Disk Management** → right-click the drive →
   **Change Drive Letter and Paths** (these steps use `E:`).
2. Add this line to `.env`: `HF_HOME=E:\reentry-cache\huggingface`
3. In PowerShell opened with **Run as administrator**:
   ```powershell
   mkdir E:\pgdata
   icacls E:\pgdata /grant "NT AUTHORITY\NetworkService:(OI)(CI)F"
   ```
4. In pgAdmin, connected to the `postgres` database:
   ```sql
   CREATE TABLESPACE external_drive LOCATION 'E:/pgdata';
   CREATE DATABASE reentry TABLESPACE external_drive;
   ```

---

## Settings

All settings go in `.env`. Only the first four are required.

| Setting | What it does | If left out |
|---|---|---|
| `DB_NAME` | Name of your database | `reentry` |
| `PIPELINE_PASSWORD` | Password for the collector's database account | required |
| `READER_PASSWORD` | Password for the dashboard's database account | required |
| `REENTRY_USER_AGENT` | How the collector introduces itself to websites, with your email | placeholder email |
| `DB_HOST` / `DB_PORT` | Where PostgreSQL runs | `localhost` / `5432` |
| `REENTRY_RAW_DIR` | Folder for downloaded files | `raw` in the project folder |
| `HF_HOME` | Folder for the search model | `.cache/huggingface` in your user folder |

---

## For whoever maintains the app

These tasks are more technical. They involve editing files in the project folder.

### Adding a source

All sources are listed in `config/sources.yaml`.

1. **Allow the website.** Add its domain (for example `example.georgia.gov`) under the
   right type in the `allowlist:` at the top: `state`, `county`, `research` or `community`.
2. **Add an entry** under `sources:` by copying a similar entry and changing its values.
   Each `key:` must be unique, lowercase, with underscores instead of spaces.
3. **Record it** in the "Added sources" notes at the bottom of the file, with the date
   and why it was added.
4. **Check the file:** `python -m reentry.check_sources`. It reports how many sources it
   found and any mistakes.
5. **Restart the collector** (Ctrl + C, then `python -m reentry.pipeline`).

To show a new resource on the Reentry resources page, also add it to the `TOPICS` list
near the top of `app.py`, with its name, agency, link and a short description.

Tips:
- Use spaces, not tabs, and match the indentation of the entries around it.
- Never rename an existing `key:`; its history is stored under that name.
- To stop using a source, delete its entry and record it in the "Removed sources" notes.
  Documents already collected stay in the database.
- The app only fetches addresses that start with `https://` and are on the allowlist,
  including any pages a website redirects to.

**A community organization's website** (collects up to 40 pages, once a day):
```yaml
  - <<: *community
    key: community_example_group
    agency: Example Group
    url: "https://examplegroup.org/"
```

**A single page or PDF:**
```yaml
  - key: example_report
    agency: Example Agency
    source_type: state
    kind: single_url
    url: "https://example.georgia.gov/report.pdf"
    index_text: true
    poll_minutes: 1440
```

### Turning a report's numbers into charts

New sources become readable documents automatically. Turning a report's **numbers**
into charts takes four things:

1. A **parser**: a small program in `reentry/parsers/` that reads that report's layout,
   registered in `reentry/parsers/__init__.py`.
2. The **measure** added to the `metric_definitions` table (see `db/schema.sql`).
3. A **label** for it in `app.py`.
4. A `parser:` line on the source in `sources.yaml`.

Community sources can never be turned into statistics.

### Re-reading saved reports after a parser changes

1. Raise the `VERSION` number at the top of the parser file (for example
   `".../2"` → `".../3"`).
2. Re-read only that source's reports (fast):
   ```bash
   python -m reentry.reparse gdc_releases_by_home_county
   ```
   Use the source's `key:` from `sources.yaml`. You can list several.

Running `python -m reentry.reparse` with no names checks every source, but it skips
anything already read with the current version, so it only re-reads what changed.
Earlier results are kept.

### Changing the counties

Edit `config/south_ga_counties.yaml`: one line per county, spelled the way the Georgia
Department of Corrections spells it, with its 5-digit FIPS code. Then:

1. In `reentry/parsers/gdc_county.py` **and** `reentry/parsers/census_population.py`,
   raise the number in `VERSION`.
2. Run `python -m reentry.reparse gdc_releases_by_home_county census_county_population`.
3. Restart the collector and the dashboard.

---

## Troubleshooting

| What you see | What to do |
|---|---|
| **"No module named ..."** | The environment isn't on in that terminal. Run `source .venv/bin/activate` (Mac) or `.venv\Scripts\Activate.ps1` (Windows). |
| **"running scripts is disabled on this system"** (Windows) | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then try again. |
| **"py" or "python3.13" is not recognized** (Windows) | Reinstall Python from python.org and tick **"Add python.exe to PATH"**. |
| **"Could not load data"** or **"Database not reachable"** | Make sure PostgreSQL is running, and that `DB_NAME` and the passwords in `.env` match the database. On Windows, check **Services → postgresql**. |
| **The app ignores `.env`** | The file must be named exactly `.env` (not `.env.txt`) and sit next to `app.py`. |
| **Can't see `.env`** | Mac: press **Cmd + Shift + .** in Finder. Windows: **View → Show → File name extensions**. VS Code always shows it. |
| **"No data yet"** | Make sure the collector is running and you've done Step 5. New sources can take a few minutes. |
| **No "% of residents" option** | Census data hasn't been collected yet. Check the `census_county_population` row on the **Sources** page. |
| **No Georgia line** | Check **Revision history → Prison releases by home county → Statewide**. If it's empty, check the Sources page for errors. |
| **A source shows "never" checked** | The collector may not have reached it yet (community websites take several minutes each), or its checks are failing. Try **Check now** on the Sources page, and look for "check failed" in the collector's terminal. |
| **A source shows errors on the Sources page** | The website may be down or the report's layout may have changed. The file is still saved; its parser may need updating. |
| **"check failed" in the collector** | One source had a problem and was skipped. The others keep running, and it's retried later. |
| **`check_sources` reports a problem** | Usually indentation in `sources.yaml`. Compare that line with an entry that works. |
| **The first page or search is slow** | The search model is loading (and downloading, the first time). |
| **`reparse` takes a very long time** | Name the sources you need, for example `python -m reentry.reparse census_county_population`. |

---

## Files that should never be shared

The project includes a `.gitignore` file, which keeps these out of GitHub automatically:

- **`.env`** and any other `.env` copies: your passwords. If one is ever shared by
  accident, change both passwords in pgAdmin and in `.env`.
- **`.venv/`**: the environment, which only works on your computer.
- **`raw/`** and **`reentry-cache/`**: downloaded reports and the search model, which
  anyone can re-download.
- **`__pycache__/`** and **`.DS_Store`**: temporary files.
- **Data files (`.csv`) and database backups (`.backup`, `.dump`).**

---

## Disclaimer

This software is provided "as is", without warranty of any kind, under the MIT License
(see [LICENSE](LICENSE)). The author is not responsible for how others use it or for
decisions made based on its output.

Figures come from public government sources and may contain errors or be revised. Check
them against the original documents before citing them. Program information on the
Reentry resources page summarizes each organization's own page and may change; the
linked pages are the official source. This project collects aggregate statistics only
and is not intended for identifying or targeting individuals.

This is an independent student project. It is not affiliated with or endorsed by any
agency or organization listed, and it is not an official publication of the University
of Maryland.

---

## What's changed

- **New page: Reconviction rates.** Statewide 3-year felony reconviction rates by
  facility type, from the Georgia Department of Corrections.
- **New page: Reentry resources** (replaces "Search documents"). Programs grouped into
  six needs, chosen to serve the 43 counties covered here, including public transit
  (Coastal Regional Coaches), Community Action Agencies, the Georgia Crisis and Access
  Line and 988, Georgia Legal Services Program, Georgia Pathways (Medicaid), housing
  search and navigation, and free digital skills at public libraries.
- **% of residents.** County pages can show releases as a share of each county's
  population, using U.S. Census Bureau estimates collected automatically.
- **Georgia comparison.** County pages show Georgia as a dashed red line, with "vs.
  Georgia" and "% of Georgia" columns.
- **Clearer charts.** Labeled lines and axes, percent signs, all county names shown,
  bars sorted from highest to lowest, and a legend that fits every facility type.
- **Definitions and citations.** Release types are defined on the Overview page, and
  every page cites its sources.
- **Source records.** Every source added or removed, and why, is recorded at the bottom
  of `config/sources.yaml`.
- **Removed:** the "Submit expert input" page; the manual research and expert input
  sources; outdated documents (a 2013-era reentry presentation, the DCS strategic plan
  for 2020 to 2023, the DCS 2018 annual report, a 2019 press release and an older RPH
  handout); and two unused sources from an earlier version. Every removal and its reason
  is recorded at the bottom of `config/sources.yaml`.
- **Verified sources.** Every source was checked on December 14, 2026 for content from
  2020 or later; the results are logged in `config/sources.yaml`.
- **Faster re-reading.** `reparse` skips reports already read and can re-read only the
  sources you name.
- Earlier: coverage changed to the 43 counties of the Southern District of Georgia;
  added `check_sources`; the collector keeps running if one source fails; setup
  instructions cover Mac and Windows.

---

## License

MIT. See [LICENSE](LICENSE).