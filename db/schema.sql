-- South Georgia Reentry Data: database schema. PostgreSQL 15 or newer.
-- Run in pgAdmin's Query Tool on your database, connected as postgres.

CREATE TABLE sources (
  key          TEXT PRIMARY KEY,
  agency       TEXT NOT NULL,
  source_type  TEXT NOT NULL CHECK (source_type IN ('state','county','research','expert','community')),
  config       JSONB NOT NULL,
  added_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Bookkeeping for "has this changed?" checks. Not history.
CREATE TABLE fetch_state (
  url           TEXT PRIMARY KEY,
  source_key    TEXT REFERENCES sources(key),
  etag          TEXT,
  last_modified TEXT,
  last_hash     TEXT,
  last_checked  TIMESTAMPTZ,
  last_status   INT
);

-- Every distinct version of every file ever fetched. Insert-only.
CREATE TABLE documents (
  id             BIGSERIAL PRIMARY KEY,
  source_key     TEXT NOT NULL REFERENCES sources(key),
  source_url     TEXT NOT NULL,
  final_url      TEXT,
  source_type    TEXT NOT NULL CHECK (source_type IN ('state','county','research','expert','community')),
  title          TEXT,
  doi            TEXT,
  content_hash   TEXT NOT NULL,
  storage_path   TEXT NOT NULL,
  mime_type      TEXT,
  published_date DATE,
  fetched_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  is_backfill    BOOLEAN NOT NULL DEFAULT false,
  parse_error    TEXT,
  UNIQUE (source_url, content_hash)
);

-- Files removed from (or restored to) a source site, recorded as events.
CREATE TABLE document_events (
  id          BIGSERIAL PRIMARY KEY,
  source_url  TEXT NOT NULL,
  event       TEXT NOT NULL CHECK (event IN ('withdrawn','reappeared')),
  occurred_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ON document_events (source_url, occurred_at DESC);

CREATE TABLE metric_definitions (
  metric      TEXT PRIMARY KEY,
  unit        TEXT NOT NULL CHECK (unit IN ('count','percent')),
  granularity TEXT NOT NULL,
  definition  TEXT NOT NULL
);

-- Every value ever reported. Insert-only.
CREATE TABLE observations (
  id             BIGSERIAL PRIMARY KEY,
  document_id    BIGINT NOT NULL REFERENCES documents(id),
  metric         TEXT NOT NULL REFERENCES metric_definitions(metric),
  county_fips    TEXT,                 -- NULL = statewide
  period         TEXT NOT NULL,        -- '2026-10', 'CY2025', 'FY2026'
  value          NUMERIC,
  observed_at    TIMESTAMPTZ NOT NULL,
  parser_version TEXT NOT NULL,
  UNIQUE NULLS NOT DISTINCT (document_id, metric, county_fips, period, parser_version)
);
CREATE INDEX observations_lookup
  ON observations (metric, county_fips, period, observed_at DESC, id DESC);

-- Searchable text pieces. The embedding is 1,024 float32 numbers stored as bytes;
-- similarity is computed in Python, so no database extension is needed.
CREATE TABLE chunks (
  id              BIGSERIAL PRIMARY KEY,
  document_id     BIGINT NOT NULL REFERENCES documents(id),
  chunk_index     INT NOT NULL,
  page            INT,
  text            TEXT NOT NULL,
  embedding       BYTEA NOT NULL,
  embedding_model TEXT NOT NULL
);
CREATE INDEX ON chunks (document_id);

-- Automatic record of every new or revised figure.
CREATE TABLE change_log (
  id             BIGSERIAL PRIMARY KEY,
  observation_id BIGINT NOT NULL REFERENCES observations(id),
  metric         TEXT NOT NULL,
  county_fips    TEXT,
  period         TEXT NOT NULL,
  old_value      NUMERIC,              -- NULL = first time this figure was seen
  new_value      NUMERIC,
  changed_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ON change_log (changed_at DESC);

CREATE FUNCTION log_observation_change() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
  prev NUMERIC;
BEGIN
  SELECT o.value INTO prev
  FROM observations o
  WHERE o.metric = NEW.metric
    AND o.county_fips IS NOT DISTINCT FROM NEW.county_fips
    AND o.period = NEW.period
    AND o.id <> NEW.id
    AND o.observed_at <= NEW.observed_at
  ORDER BY o.observed_at DESC, o.id DESC
  LIMIT 1;

  IF NOT FOUND OR prev IS DISTINCT FROM NEW.value THEN
    INSERT INTO change_log (observation_id, metric, county_fips, period, old_value, new_value)
    VALUES (NEW.id, NEW.metric, NEW.county_fips, NEW.period, prev, NEW.value);
  END IF;
  RETURN NEW;
END $$;

CREATE TRIGGER observations_change
  AFTER INSERT ON observations
  FOR EACH ROW EXECUTE FUNCTION log_observation_change();

CREATE TABLE poll_requests (
  id           BIGSERIAL PRIMARY KEY,
  source_key   TEXT NOT NULL REFERENCES sources(key),
  requested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  handled_at   TIMESTAMPTZ
);

CREATE TABLE expert_submissions (
  id           BIGSERIAL PRIMARY KEY,
  name         TEXT NOT NULL,
  credentials  TEXT NOT NULL,
  affiliation  TEXT NOT NULL,
  text         TEXT NOT NULL,
  consent      BOOLEAN NOT NULL CHECK (consent),
  submitted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  status       TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected')),
  reviewed_by  TEXT,
  reviewed_at  TIMESTAMPTZ,
  review_note  TEXT,
  document_id  BIGINT REFERENCES documents(id)
);

CREATE VIEW current_stats AS
SELECT DISTINCT ON (o.metric, o.county_fips, o.period)
       o.*, d.source_url, d.published_date, d.source_key
FROM observations o JOIN documents d ON d.id = o.document_id
ORDER BY o.metric, o.county_fips, o.period, o.observed_at DESC, o.id DESC;

-- Measures. A granularity containing the word "county" puts a measure on the
-- County trends and Compare counties pages.
INSERT INTO metric_definitions (metric, unit, granularity, definition) VALUES
 ('gdc_rel_clemency_with_probation','count','statewide monthly',
  'Releases from GDC prisons by Board of Pardons and Paroles action (parole, reprieve, commutation, or transfer before sentence expiration) followed by probation. Source: GDC Friday Report page MO-02. Recent months are revised weekly.'),
 ('gdc_rel_clemency_only','count','statewide monthly',
  'Clemency releases with no probation to follow. Source: GDC Friday Report MO-02.'),
 ('gdc_rel_maxout_with_probation','count','statewide monthly',
  'Releases after serving 100% of the court-ordered sentence, followed by probation. Source: GDC Friday Report MO-02.'),
 ('gdc_rel_maxout_only','count','statewide monthly',
  'Max-out releases with no supervision to follow. Source: GDC Friday Report MO-02.'),
 ('gdc_rel_other','count','statewide monthly',
  'Other releases, including deaths and sentences modified or overturned by courts. Source: GDC Friday Report MO-02.'),
 ('gdc_rel_total','count','statewide monthly','All releases (sum of the five types). Source: GDC Friday Report MO-02.'),
 ('gdc_rel_total_clemency','count','statewide monthly','Clemency releases, with or without probation.'),
 ('gdc_rel_total_maxout','count','statewide monthly','Max-out releases, with or without probation.'),
 ('gdc_rel_pct_clemency','percent','statewide monthly','Share of releases by clemency.'),
 ('gdc_rel_pct_maxout','percent','statewide monthly','Share of releases by max-out.'),
 ('prison_releases_home_county','count','county calendar-year',
  'Releases from GDC prisons, by the released person''s home county. Source: GDC Inmate Release by County - Calendar Year.'),
 ('county_population','count','population yearly',
  'Resident population estimate on July 1 of each year. Source: U.S. Census Bureau county population estimates. Each yearly release revises the earlier years.'),
 ('reconviction_rate_3yr','percent','statewide yearly',
  'Share of people released from GDC facilities (all facility types) convicted of a new felony within three years. Period is the release year. Source: GDC 3-Year Reconviction report.'),
 ('reconviction_rate_3yr_private','percent','statewide yearly',
  '3-year felony reconviction rate, releases from private prisons. Period is the release year. Source: GDC 3-Year Reconviction report.'),
 ('reconviction_rate_3yr_state_prison','percent','statewide yearly',
  '3-year felony reconviction rate, releases from state prisons and IBCs. Period is the release year. Source: GDC 3-Year Reconviction report.'),
 ('reconviction_rate_3yr_county_ci','percent','statewide yearly',
  '3-year felony reconviction rate, releases from county correctional institutions. Period is the release year. Source: GDC 3-Year Reconviction report.'),
 ('reconviction_rate_3yr_transition','percent','statewide yearly',
  '3-year felony reconviction rate, releases from transition centers. Period is the release year. Source: GDC 3-Year Reconviction report.'),
 ('reconviction_rate_3yr_female_all','percent','statewide yearly',
  '3-year felony reconviction rate, releases from all female facilities. Period is the release year. Source: GDC 3-Year Reconviction report.'),
 ('reconviction_rate_3yr_female_state_prison','percent','statewide yearly',
  '3-year felony reconviction rate, releases from female state prisons and IBCs. Period is the release year. Source: GDC 3-Year Reconviction report.'),
 ('reconviction_rate_3yr_female_transition','percent','statewide yearly',
  '3-year felony reconviction rate, releases from female transition centers. Period is the release year. Source: GDC 3-Year Reconviction report.');

-- Database users. The pipeline can add data but never change or delete history;
-- the dashboard only reads (plus queuing "check now" requests and expert submissions).
-- Created only if they don't exist yet, so this file can also set up a second database.
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pipeline_role') THEN
    CREATE ROLE pipeline_role LOGIN PASSWORD 'change-me';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_reader') THEN
    CREATE ROLE app_reader LOGIN PASSWORD 'change-me';
  END IF;
END $$;

GRANT SELECT, INSERT ON documents, document_events, observations, chunks, change_log TO pipeline_role;
GRANT SELECT, INSERT, UPDATE ON sources, fetch_state, poll_requests, expert_submissions TO pipeline_role;
GRANT SELECT ON metric_definitions, current_stats TO pipeline_role;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO app_reader;
GRANT INSERT ON poll_requests, expert_submissions TO app_reader;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO pipeline_role, app_reader;