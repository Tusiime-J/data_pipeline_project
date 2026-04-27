-- ============================================================
-- schema.sql  –  Patent Intelligence Database
-- Compatible with: SQLite 3  (also works in PostgreSQL/MySQL
--                  with minor type adjustments)
-- ============================================================

-- Drop tables if re-running
DROP TABLE IF EXISTS relationships;
DROP TABLE IF EXISTS inventors;
DROP TABLE IF EXISTS companies;
DROP TABLE IF EXISTS patents;
DROP TABLE IF EXISTS locations;

-- ── locations ────────────────────────────────────────────────
CREATE TABLE locations (
    location_id  TEXT PRIMARY KEY,
    city         TEXT,
    state        TEXT,
    country      TEXT
);

-- ── patents ──────────────────────────────────────────────────
CREATE TABLE patents (
    patent_id    TEXT PRIMARY KEY,
    title        TEXT NOT NULL,
    abstract     TEXT,
    filing_date  DATE,
    patent_date  DATE,
    year         INTEGER,
    patent_type  TEXT
);

CREATE INDEX idx_patents_year ON patents(year);

-- ── inventors ────────────────────────────────────────────────
CREATE TABLE inventors (
    inventor_id  TEXT PRIMARY KEY,
    name         TEXT,
    country      TEXT
);

CREATE INDEX idx_inventors_country ON inventors(country);

-- ── companies ────────────────────────────────────────────────
CREATE TABLE companies (
    company_id   TEXT PRIMARY KEY,
    name         TEXT,
    country      TEXT
);

CREATE INDEX idx_companies_name ON companies(name);

-- ── relationships ────────────────────────────────────────────
-- Links patents ↔ inventors ↔ companies
CREATE TABLE relationships (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    patent_id    TEXT,
    inventor_id  TEXT,
    company_id   TEXT,
    FOREIGN KEY (patent_id)   REFERENCES patents(patent_id),
    FOREIGN KEY (inventor_id) REFERENCES inventors(inventor_id),
    FOREIGN KEY (company_id)  REFERENCES companies(company_id)
);

CREATE INDEX idx_rel_patent   ON relationships(patent_id);
CREATE INDEX idx_rel_inventor ON relationships(inventor_id);
CREATE INDEX idx_rel_company  ON relationships(company_id);
