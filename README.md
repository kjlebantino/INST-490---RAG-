# South Georgia Reentry Data

A local dashboard that tracks statistics on the reentry of formerly incarcerated people
in the 43 counties of the Southern District of Georgia. It collects official figures and
documents automatically, keeps the full history of every number (including revisions), and
shows it all in your browser. Works on Mac and Windows.

> **Status: early development.** The statistics parsers are still being verified against
> the source PDFs. Check figures against the original documents before citing them.

## What it does

- **Watches approved sources** and picks up new or changed files automatically.
- **Keeps full history.** Nothing is overwritten, so you can see how a number was revised
  and what a source reported on any past date.
- **Shows it in a dashboard:** statewide trends, county trends and comparisons, revision
  history, document search, recent changes, and source status.

## Counties covered

The 43 counties of the Southern District of Georgia, listed in `config/south_ga_counties.yaml`:

| Division | Counties |
|---|---|
| Augusta | Burke, Columbia, Glascock, Jefferson, Lincoln, McDuffie, Richmond, Taliaferro, Warren, Wilkes |
| Brunswick | Appling, Camden, Glynn, Jeff Davis, Long, McIntosh, Wayne |
| Dublin | Dodge, Johnson, Laurens, Montgomery, Telfair, Treutlen, Wheeler |
| Savannah | Bryan, Chatham, Effingham, Liberty |
| Statesboro | Bulloch, Candler, Emanuel, Evans, Jenkins, Screven, Tattnall, Toombs |
| Waycross | Atkinson, Bacon, Brantley, Charlton, Coffee, Pierce, Ware |

Statewide figures (such as the GDC Friday Report) cover all of Georgia and can't be
filtered to these counties. County figures come from reports that list each county.

## Sources and rules

| Type | Examples | How it's used |
|---|---|---|
| State | Georgia Dept. of Corrections, Dept. of Community Supervision, CJCC, Board of Pardons and Paroles | Statistics and searchable reports |
| County | A county government's own website | Searchable |
| Research | National Institute of Justice, Bureau of Justice Statistics; papers with a verified DOI | Searchable |
| Expert | Subject matter experts, human-reviewed before inclusion | Searchable, labeled as perspective |
| Community | Georgia community organizations' own websites | Searchable, labeled as perspective |

- Every fetch, including redirects, must pass a domain allowlist (`config/sources.yaml`).
- Community and expert content is **never** turned into statistics.
- County counts from 1 to 9 are hidden to protect privacy.
- Data is aggregate only; nothing person-level is collected.

This project is independent and not affiliated with any agency or organization listed.

## Requirements

- Mac or Windows
- Python 3.11, 3.12, or 3.13 (from python.org)
- PostgreSQL 15 or newer (pgAdmin is included with the installer)
- VS Code (recommended)
- About 5 GB of free disk space. This includes the search model (about 1.3 GB), which
  downloads automatically the first time a document is indexed or searched.

## Setup

1. Click **Code → Download ZIP** on this page and unzip it. Open the folder in VS Code
   (**File → Open Folder**). If you want everything stored on an external drive, put the
   folder there first (see "Storing data on an external drive" below).

2. Open a terminal in VS Code (**Terminal → New Terminal**). Create the environment and
   install packages:

   **Mac:**
   ```bash
   python3.13 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

   **Windows (PowerShell, the VS Code default):**
   ```powershell
   py -3.13 -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
   If Windows says "running scripts is disabled on this system," run this once, then try
   the activate line again:
   ```powershell
   Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
   ```

3. In pgAdmin, connected as `postgres`: create a database, open a Query Tool on it, run
   `db/schema.sql`, then set two passwords:
   ```sql
   ALTER ROLE pipeline_role PASSWORD 'your-pipeline-password';
   ALTER ROLE app_reader   PASSWORD 'your-reader-password';
   ```

4. Create a file named `.env` in the project folder with at least these lines
   (see "Settings" below for the full list):
   ```
   DB_NAME=your-database-name
   PIPELINE_PASSWORD=your-pipeline-password
   READER_PASSWORD=your-reader-password
   REENTRY_USER_AGENT=south-ga-reentry/0.4 (research; contact: you@yourdomain.org)
   ```
   Create it in VS Code (**File → New Text File**, then **Save As** `.env` in the project
   folder). On Windows, don't use Notepad: it can save the file as `.env.txt`, which the
   app won't find. If `.env.example` exists, you can copy it instead.

   Put your real email in `REENTRY_USER_AGENT`. It tells the sites being checked who to
   contact. Never share or upload `.env`: it contains your passwords.

5. Load history (one time, before starting the pipeline, oldest first):
   ```bash
   python -m reentry.backfill friday --start 2024-01-05
   python -m reentry.backfill yearly gdc_release_profile_fy
   ```

6. Run it in two terminals (both with the environment active):
   ```bash
   python -m reentry.pipeline
   ```
   ```bash
   streamlit run app.py
   ```
   Open http://localhost:8501.

From step 5 on, every command is the same on Mac and Windows, as long as the environment
is active.

## Running it day to day

Open two terminals in the project folder (in VS Code, the **+** in the terminal panel
opens another one) and activate the environment in each:

- **Mac:** `source .venv/bin/activate`
- **Windows:** `.venv\Scripts\Activate.ps1`

You'll see `(.venv)` at the start of the prompt. Then:

- **Terminal 1:** `python -m reentry.pipeline` collects data. Leave it running.
- **Terminal 2:** `streamlit run app.py` runs the dashboard at http://localhost:8501.

Press **Ctrl + C** in each terminal to stop (on Mac and Windows). The dashboard works
without the pipeline but only shows data already collected. The pipeline only collects
while the computer is on and awake; it looks back 8 weeks for missed Friday Reports when
restarted. If one source fails (a site is down, a file can't be read), the error is
logged and the pipeline moves on to the other sources, retrying the failed one on the
next round.

## Dashboard pages

| Page | Shows |
|---|---|
| Overview | Latest statewide release figures and a 48-month trend by release type |
| County trends | One county's figures over time (opens on Chatham County) |
| Compare counties | One figure across all 43 counties for a chosen year |
| Revision history | Every value a source has reported for one figure |
| Search documents | Search reports, research, expert input, and community pages by meaning |
| What's new | Figures that are new or were revised recently |
| Sources | Each source's status, last check, and errors, with a "Check now" button |
| Submit expert input | A form for experts; submissions are reviewed before they're searchable |

The sidebar option **"Show data as reported on a past date"** shows what the sources said
on any earlier day. Most pages can download their data as a CSV.

## Settings

All settings go in `.env`. Only the first block is required.

| Setting | What it does | Default |
|---|---|---|
| `DB_NAME` | Database name | `reentry` |
| `PIPELINE_PASSWORD` | Password for `pipeline_role` | none |
| `READER_PASSWORD` | Password for `app_reader` | none |
| `REENTRY_USER_AGENT` | How the collector identifies itself to sites, with your contact email | placeholder email |
| `DB_HOST` / `DB_PORT` | Where PostgreSQL runs | `localhost` / `5432` |
| `REENTRY_RAW_DIR` | Folder for downloaded files | `raw` in the project folder |
| `HF_HOME` | Folder for the search model | Your user folder's `.cache/huggingface` |

Don't change `REENTRY_EMBED_MODEL` unless you also update `EMBED_DIM` in
`reentry/config.py` and re-index every document.

## Storing data on an external drive

The app writes to three places:

1. **Downloaded files:** the `raw` folder inside the project folder, or `REENTRY_RAW_DIR` if set.
2. **The search model:** `.cache/huggingface` in your user folder, or `HF_HOME` if set.
3. **The database:** PostgreSQL's own data folder.

On both Mac and Windows:

- Put the project folder on the drive **before the first run**. The database stores the full
  path of each downloaded file, so moving the folder later breaks those links. Create `.venv`
  after moving; environments can't be moved.
- Plug in the drive before starting PostgreSQL or the app.

### Mac

The drive must be formatted **APFS** or **Mac OS Extended** (check in Disk Utility).

1. Add to `.env`: `HF_HOME=/Volumes/YourDrive/reentry-cache/huggingface`
2. In Finder, choose **Get Info** on the drive and uncheck **"Ignore ownership on this volume"**.
3. Create a folder for the database, owned by PostgreSQL (skip `chown` if you use Postgres.app):
   ```bash
   sudo mkdir /Volumes/YourDrive/pgdata
   sudo chown postgres /Volumes/YourDrive/pgdata
   ```
4. In pgAdmin, connected as `postgres` to the `postgres` database:
   ```sql
   CREATE TABLESPACE external_drive LOCATION '/Volumes/YourDrive/pgdata';
   CREATE DATABASE reentry TABLESPACE external_drive;
   ```

### Windows

The drive must be formatted **NTFS** (right-click it in File Explorer → **Properties**).
exFAT and FAT32 drives can't hold the database.

1. **Give the drive a fixed letter**, so it's the same every time it's plugged in: open
   **Disk Management**, right-click the drive → **Change Drive Letter and Paths** → pick a
   letter (these steps use `E:`).
2. Add to `.env`: `HF_HOME=E:\reentry-cache\huggingface`
3. Create a folder for the database and let PostgreSQL use it. In PowerShell opened with
   **Run as administrator**:
   ```powershell
   mkdir E:\pgdata
   icacls E:\pgdata /grant "NT AUTHORITY\NetworkService:(OI)(CI)F"
   ```
   (`NetworkService` is the account the standard PostgreSQL installer runs as. If you
   installed PostgreSQL differently, check the account under **Services → postgresql →
   Log On**.)
4. In pgAdmin, connected as `postgres` to the `postgres` database (use forward slashes):
   ```sql
   CREATE TABLESPACE external_drive LOCATION 'E:/pgdata';
   CREATE DATABASE reentry TABLESPACE external_drive;
   ```

For a database that already exists, stop the app and run
`ALTER DATABASE reentry SET TABLESPACE external_drive;` instead of `CREATE DATABASE`.

## Adding a source

All sources live in `config/sources.yaml`. After any change:

1. Check the file: `python -m reentry.check_sources`
2. Stop the pipeline (Ctrl + C) and start it again: `python -m reentry.pipeline`

Indentation matters: use spaces, not tabs. Copy an existing entry and change only the values.
Never rename the `key` of an existing source: its history is stored under that key.
To stop using a source, delete its entry. Documents already collected stay searchable.

### Step 1: Allow the domain

Add the site's domain under the matching type in the `allowlist:` at the top of the file.
`www.` is not needed: `example.org` also allows `www.example.org`.

| Type | Use for |
|---|---|
| `state` | Georgia state agencies |
| `county` | A county government's own website |
| `research` | Research sites (papers elsewhere need a DOI instead) |
| `community` | A community organization's own website |

### Step 2: Add the source

Add one entry under `sources:`. Every `key` must be unique: lowercase, underscores, no spaces.

**A community organization's website** (collects up to 40 pages, once a day):
```yaml
  - <<: *community
    key: community_example_group
    agency: Example Group
    url: "https://examplegroup.org/"
```

**A single page or PDF** (a report, a county page):
```yaml
  - key: chatham_reentry_report
    agency: Chatham County
    source_type: county
    kind: single_url
    url: "https://www.chathamcountyga.gov/path/to/report.pdf"
    index_text: true
    poll_minutes: 1440
```

**A report published every year at a predictable address** (put `{year}` where the year goes):
```yaml
  - key: example_annual_report
    agency: Example Agency
    source_type: state
    kind: yearly_url
    url_template: "https://example.georgia.gov/annual-report-{year}.pdf"
    backfill_years: [2023, 2024, 2025]
    index_text: true
    poll_minutes: 1440
```
Load past years once with `python -m reentry.backfill yearly example_annual_report`.

**A research paper outside the approved research sites** (needs a DOI; no edit to the file):
```bash
python -m reentry.backfill research https://example.edu/paper.pdf --doi 10.1234/abcd
```

### Numbers for the charts

Sources above become searchable documents. Turning a report's numbers into charts needs a
parser written for that report's layout (see `reentry/parsers/`), a new measure in the
`metric_definitions` table, a label in `app.py`, and a `parser:` line on the source.
Community and expert sources can never have a parser.

### Rules the code enforces

- Addresses must start with `https://`.
- Every address, including redirects, must be on the allowlist for the source's type.
- Research needs an approved domain or a DOI confirmed by Crossref.

## Changing the counties

Edit `config/south_ga_counties.yaml`: one line per county, with the county name spelled
as the Georgia Dept. of Corrections spells it and its 5-digit FIPS code. Restart both the
pipeline and the dashboard.

If county data has already been collected, saved reports must be re-read for the new list:

1. In `reentry/parsers/gdc_county.py`, raise the number in `VERSION`
   (for example, from `"gdc_county_releases/2"` to `"gdc_county_releases/3"`).
2. Run `python -m reentry.reparse`.

Without step 1, reparse skips reports it has already read, and the new counties stay empty.

## Other commands

**Review expert submissions** (sent from the dashboard's "Submit expert input" page):
```bash
python -m reentry.review list
python -m reentry.review approve 12 --reviewer "Your Name"
python -m reentry.review reject 12 --reviewer "Your Name" --note "reason"
```
Approved input becomes searchable, labeled as expert perspective.

**Re-read saved reports after a parser is improved:**
```bash
python -m reentry.reparse
```
Raise the parser's `VERSION` first. New results are added under the new version; earlier
results are kept.

## Troubleshooting

- **"No module named ..."**: the environment isn't active in that terminal. From the
  project folder, run `source .venv/bin/activate` (Mac) or `.venv\Scripts\Activate.ps1`
  (Windows).
- **Windows: "running scripts is disabled on this system"**: run
  `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then activate again.
- **Windows: "py" or "python3.13" is not recognized**: install Python from python.org and
  check **"Add python.exe to PATH"** in the installer.
- **"Could not load data" or "Database not reachable"**: check that PostgreSQL is running
  and that the passwords and `DB_NAME` in `.env` match the database. On Windows, check
  **Services → postgresql** is running; on Mac, check pgAdmin can connect.
- **The app ignores your `.env`**: make sure the file is named exactly `.env`, not
  `.env.txt`, and sits in the same folder as `app.py`.
- **The first search is slow**: the search model loads (and downloads, the first time).
- **A source shows parse errors on the Sources page**: the report's layout may have
  changed. The file is still saved; the parser needs updating.
- **"check failed" in the pipeline terminal**: one source had a problem and was skipped.
  The others keep running, and that source is retried on the next round.
- **`check_sources` reports a formatting error**: usually indentation in `sources.yaml`.
  Compare the line it names with an entry that works.
- **Can't see `.env` in the file browser**: on Mac, press **Cmd + Shift + .** in Finder
  to show hidden files. On Windows, in File Explorer choose **View → Show → File name
  extensions** so you can see the full name. VS Code shows it either way.

## What's changed

- Coverage changed from 40 southwest Georgia counties to the 43 counties of the Southern
  District of Georgia.
- Added `python -m reentry.check_sources` to check `sources.yaml` before restarting.
- The pipeline now keeps running if one source fails; the error is logged and that source
  is retried on the next round.
- The County trends page opens on Chatham County.
- Setup and troubleshooting instructions now cover both Mac and Windows.

## License

MIT. See [LICENSE](LICENSE).