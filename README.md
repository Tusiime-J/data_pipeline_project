# 🔬 Global Patent Intelligence Data Pipeline
### Step-by-Step Project Guide — Complete Solution

---

## 📁 Project Structure

```
patent_pipeline/
├── run_pipeline.py              ← Master runner (runs all steps)
├── requirements.txt
├── scripts/
│   ├── 01_download_data.py      ← Step 1: Download from USPTO
│   ├── 02_clean_data.py         ← Step 2: Clean with pandas
│   ├── 03_load_database.py      ← Step 3: Load into SQLite
│   ├── 04_generate_reports.py   ← Step 4: Reports (console/CSV/JSON/charts)
│   └── 05_dashboard.py          ← BONUS: Streamlit dashboard
├── sql/
│   ├── schema.sql               ← Database schema
│   └── queries.sql              ← All 7 analytical queries
├── data/
│   ├── raw/                     ← Downloaded TSV files (auto-created)
│   └── clean/                   ← Cleaned CSV files (auto-created)
├── reports/
│   ├── top_inventors.csv
│   ├── top_companies.csv
│   ├── country_trends.csv
│   ├── yearly_patent_counts.csv
│   ├── report.json
│   └── charts/                  ← PNG visualisations
└── patents.db                   ← SQLite database (auto-created)
```

---

## 🚀 Quick Start (run everything)

```bash
# 1. Clone / create the project folder
cd patent_pipeline

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the full pipeline
python run_pipeline.py

# 4. (Optional) Launch the dashboard
streamlit run scripts/05_dashboard.py
```

---

## 📋 Step-by-Step Guide

---

### STEP 1 — Download Data (`scripts/01_download_data.py`)

**What it does:**
Downloads 6 TSV files from the USPTO PatentsView Open Data Portal and extracts them into `data/raw/`.

| File downloaded | Contains |
|---|---|
| `g_patent.tsv` | Patent titles, dates, type |
| `g_patent_abstract.tsv` | Full abstract text |
| `g_application.tsv` | Filing dates |
| `g_inventor_disambiguated.tsv` | Inventor names & location IDs |
| `g_assignee_disambiguated.tsv` | Company/assignee names & location IDs |
| `g_location_disambiguated.tsv` | City, state, country for each location_id |

**Data source URL:**
```
https://data.uspto.gov/bulkdata/datasets/pvgpatdis/files/<filename>
```

**Run:**
```bash
python scripts/01_download_data.py
```

> ⚠️ Files are large (several GB total). The script skips already-downloaded files.
> To work with a sample first, set `nrows=500_000` in `02_clean_data.py`.

---

### STEP 2 — Clean Data (`scripts/02_clean_data.py`)

**What it does:**
Reads the raw TSVs and produces 5 clean CSVs:

| Output file | What was cleaned |
|---|---|
| `clean_patents.csv` | Merged patent + abstract + filing date; parsed dates; derived `year` |
| `clean_inventors.csv` | Combined first+last name; removed nulls; joined country from locations |
| `clean_companies.csv` | Preferred org name over individual name; removed nulls; joined country |
| `clean_relationships.csv` | Outer join of patent↔inventor and patent↔company links |
| `clean_locations.csv` | Deduplicated location lookup table |

**Key cleaning operations:**
- Strip whitespace from all string columns
- Replace `"NULL"`, `"nan"`, `""` → proper `NaN`
- Parse dates with `errors="coerce"` (bad dates → NaT)
- Extract `year` from `patent_date`
- Merge first name + last name into single `name` field
- Deduplicate on primary key columns

**Run:**
```bash
python scripts/02_clean_data.py
```

---

### STEP 3 — Load Database (`scripts/03_load_database.py`)

**What it does:**
Creates `patents.db` (SQLite), applies the schema, and bulk-loads all 5 CSVs in chunks of 100,000 rows.

**Database tables created:**

```sql
patents        (patent_id PK, title, abstract, filing_date, patent_date, year, patent_type)
inventors      (inventor_id PK, name, country)
companies      (company_id PK, name, country)
relationships  (id PK, patent_id FK, inventor_id FK, company_id FK)
locations      (location_id PK, city, state, country)
```

**Key design decisions:**
- SQLite chosen for portability (zero install, single file)
- `PRAGMA journal_mode=WAL` for faster writes
- Indexes on `year`, `country`, `name`, and all FK columns
- Chunked loading so large files don't exhaust RAM

**Run:**
```bash
python scripts/03_load_database.py
```

**Verify manually:**
```bash
sqlite3 patents.db "SELECT COUNT(*) FROM patents;"
sqlite3 patents.db ".tables"
```

---

### STEP 4 — Generate Reports (`scripts/04_generate_reports.py`)

Runs all 7 SQL queries and produces three report types.

**Run:**
```bash
python scripts/04_generate_reports.py
```

---

#### A) Console Report (Terminal Output)

```
=======================================================
         GLOBAL PATENT INTELLIGENCE REPORT
         Generated: 2025-04-14 12:00:00
=======================================================

📊  Total Patents in Database : 8,247,531

────────────────────────────
🏆  TOP 10 INVENTORS (most patents)
────────────────────────────
   1. Kia Silverbrook                    4,747  [AU]
   2. Shunpei Yamazaki                   3,904  [JP]
   ...

🏢  TOP 10 COMPANIES (most patents)
────────────────────────────
   1. International Business Machines   157,212  [US]
   2. Samsung Electronics Co., Ltd.     102,314  [KR]
   ...

🌍  TOP 10 COUNTRIES
────────────────────────────
   1. US         4,921,000  (59.7%)
   2. JP           820,000  ( 9.9%)
   ...
```

---

#### B) CSV Exports

| File | Contents |
|---|---|
| `reports/top_inventors.csv` | Name, country, patent count |
| `reports/top_companies.csv` | Company, country, patent count |
| `reports/country_trends.csv` | Country, patents, % share |
| `reports/yearly_patent_counts.csv` | Year, count |
| `reports/inventor_rankings.csv` | Global & country rank per inventor |
| `reports/inventor_company_collaborations.csv` | CTE query results |
| `reports/patent_inventor_company_join.csv` | JOIN query sample |

---

#### C) JSON Report

```json
{
  "generated_at": "2025-04-14T12:00:00",
  "total_patents": 8247531,
  "top_inventors": [
    {"rank": 1, "name": "Kia Silverbrook", "country": "AU", "patents": 4747}
  ],
  "top_companies": [
    {"rank": 1, "name": "International Business Machines", "country": "US", "patents": 157212}
  ],
  "top_countries": [
    {"rank": 1, "country": "US", "patents": 4921000, "share_pct": 59.7}
  ],
  "yearly_trends": [
    {"year": 1976, "patents_granted": 74145},
    ...
  ]
}
```

---

#### D) Charts (PNG)

| File | Description |
|---|---|
| `reports/charts/yearly_trends.png` | Area chart of patents granted per year |
| `reports/charts/top_companies.png` | Horizontal bar chart, top 15 companies |
| `reports/charts/country_share.png` | Pie chart, top 10 countries |
| `reports/charts/top_inventors.png` | Horizontal bar chart, top 20 inventors |

---

### STEP 5 (BONUS) — Streamlit Dashboard

```bash
streamlit run scripts/05_dashboard.py
```

Opens an interactive web dashboard at `http://localhost:8501` with:
- KPI cards (total patents, inventors, companies)
- Interactive yearly trend chart
- Adjustable top-N inventor and company bar charts
- World choropleth map of patent activity by country
- Country share pie chart
- Searchable recent patents table

---

## 🗄️ SQL Queries Explained

All 7 queries are in `sql/queries.sql`.

### Q1 — Top Inventors
```sql
SELECT i.name, i.country, COUNT(DISTINCT r.patent_id) AS patent_count
FROM inventors i
JOIN relationships r ON i.inventor_id = r.inventor_id
GROUP BY i.inventor_id ORDER BY patent_count DESC LIMIT 20;
```
Joins `inventors` to `relationships` to count distinct patents per inventor.

### Q2 — Top Companies
Same pattern as Q1 but against `companies`.

### Q3 — Countries
Groups by `inventors.country` and adds a percentage share column using a scalar subquery.

### Q4 — Trends Over Time
Simple `GROUP BY year` on `patents` with a filter for valid years (1976–2025).

### Q5 — JOIN Query
Connects `patents → relationships → inventors` (INNER JOIN) and `→ companies` (LEFT JOIN so patents without an assignee are still returned).

### Q6 — CTE Query
Uses `WITH` to break a complex "inventor loyalty" calculation into 3 readable steps:
1. Count patents per inventor–company pair
2. Count total patents per inventor
3. Compute % of patents associated with their primary company

### Q7 — Ranking Query
Uses `RANK() OVER (PARTITION BY country ...)` for country-level ranking and `RANK() OVER (ORDER BY ...)` for a global ranking, both in the same query.

---

## 🔧 Tips & Troubleshooting

| Problem | Fix |
|---|---|
| Download too slow | Set `nrows=500_000` in `02_clean_data.py` to work with a sample |
| Out of memory | Reduce `CHUNK_SIZE` in `03_load_database.py` to 50,000 |
| File not found | Make sure Step 1 completed; check `data/raw/` |
| Charts not saved | `pip install matplotlib` |
| Dashboard won't start | `pip install streamlit plotly` |

---

## 🐙 GitHub Setup

```bash
git init
git add .
git commit -m "Initial commit: Patent Intelligence Data Pipeline"
git branch -M main
git remote add origin https://github.com/<your-username>/patent-pipeline.git
git push -u origin main
```

Add a `.gitignore`:
```
data/raw/
data/clean/
patents.db
reports/
__pycache__/
*.pyc
```

> Keep raw data out of git (files are GBs). Anyone cloning can run `python run_pipeline.py` to reproduce everything.

---

## ✅ Submission Checklist

- [ ] `scripts/01_download_data.py` — downloads all source files
- [ ] `scripts/02_clean_data.py` — produces clean CSVs
- [ ] `scripts/03_load_database.py` — creates `patents.db`
- [ ] `sql/schema.sql` — full schema with indexes
- [ ] `sql/queries.sql` — all 7 queries (Q1–Q7)
- [ ] `scripts/04_generate_reports.py` — console + CSV + JSON + charts
- [ ] `data/clean/clean_patents.csv`
- [ ] `data/clean/clean_inventors.csv`
- [ ] `data/clean/clean_companies.csv`
- [ ] `reports/top_inventors.csv`
- [ ] `reports/top_companies.csv`
- [ ] `reports/country_trends.csv`
- [ ] `reports/report.json`
- [ ] `scripts/05_dashboard.py` — BONUS Streamlit dashboard
- [ ] `README.md` — this file
- [ ] `requirements.txt`
- [ ] `run_pipeline.py` — reproducible single-command run
