"""
Step 2: Clean Patent Data with pandas
======================================
Reads raw TSV files, cleans & transforms them,
and exports clean CSVs ready for SQL ingestion.

Outputs:
  data/clean/clean_patents.csv
  data/clean/clean_inventors.csv
  data/clean/clean_companies.csv
  data/clean/clean_relationships.csv
  data/clean/clean_locations.csv
"""

import pandas as pd
import numpy as np
from pathlib import Path

BASE_DIR  = Path(__file__).resolve().parent.parent
RAW_DIR   = BASE_DIR / "data" / "raw"
CLEAN_DIR = BASE_DIR / "data" / "clean"

# ── Helpers ───────────────────────────────────────────────────────────────────

def read_tsv(filename: str, usecols=None, nrows=None) -> pd.DataFrame:
    """Read a TSV file with error-tolerant settings."""
    path = RAW_DIR / filename
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Run 01_download_data.py first."
        )
    print(f"  Reading {filename} ...")
    return pd.read_csv(
        path,
        sep="\t",
        usecols=usecols,
        nrows=nrows,              # set to e.g. 500_000 for a smaller sample
        on_bad_lines="skip",      # skip malformed/truncated rows
        encoding="utf-8",
        encoding_errors="replace", # replace unreadable chars instead of crashing
        engine="python",           # avoids PyArrow/C parser EOF and dtype crashes
        dtype=str,                 # read all columns as plain str → no type conflicts
    )


def clean_str(series: pd.Series) -> pd.Series:
    """Strip whitespace and replace empty/NULL strings with NaN."""
    return (
        series.astype(str)
              .str.strip()
              .replace({"": np.nan, "nan": np.nan, "NULL": np.nan, "None": np.nan})
    )


# ── 1. Patents ────────────────────────────────────────────────────────────────

def build_patents() -> pd.DataFrame:
    print("\n[Patents]")

    # Core metadata
    pat = read_tsv(
        "g_patent.tsv",
        usecols=["patent_id", "patent_title", "patent_date", "patent_type"],
    )
    pat.columns = ["patent_id", "title", "patent_date", "patent_type"]

    # Abstracts (separate table)
    abst = read_tsv("g_patent_abstract.tsv", usecols=["patent_id", "patent_abstract"])
    abst.columns = ["patent_id", "abstract"]

    # Filing dates from g_application
    app = read_tsv("g_application.tsv", usecols=["patent_id", "filing_date"])

    # Merge
    df = pat.merge(abst, on="patent_id", how="left")
    df = df.merge(app, on="patent_id", how="left")

    # Clean strings
    df["patent_id"]   = clean_str(df["patent_id"])
    df["title"]       = clean_str(df["title"])
    df["abstract"]    = clean_str(df["abstract"])
    df["patent_type"] = clean_str(df["patent_type"])

    # Parse dates
    df["patent_date"] = pd.to_datetime(df["patent_date"], errors="coerce")
    df["filing_date"] = pd.to_datetime(df["filing_date"], errors="coerce")

    # Derive year
    df["year"] = df["patent_date"].dt.year

    # Drop rows with no patent_id or title
    df = df.dropna(subset=["patent_id", "title"])
    df = df.drop_duplicates(subset="patent_id")

    print(f"  → {len(df):,} patents")
    return df[["patent_id", "title", "abstract", "filing_date", "patent_date", "year", "patent_type"]]


# ── 2. Inventors ─────────────────────────────────────────────────────────────

def build_inventors() -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Returns:
      inventors_df  — deduplicated inventor records
      inv_patent_df — patent–inventor relationship rows
    """
    print("\n[Inventors]")
    df = read_tsv(
        "g_inventor_disambiguated.tsv",
        usecols=[
            "patent_id",
            "inventor_id",
            "disambig_inventor_name_first",
            "disambig_inventor_name_last",
            "location_id",
        ],
    )

    df["patent_id"]   = clean_str(df["patent_id"])
    df["inventor_id"] = clean_str(df["inventor_id"])
    df["first_name"]  = clean_str(df["disambig_inventor_name_first"])
    df["last_name"]   = clean_str(df["disambig_inventor_name_last"])
    df["location_id"] = clean_str(df["location_id"])

    # Build full name
    df["name"] = (
        df["first_name"].fillna("") + " " + df["last_name"].fillna("")
    ).str.strip().replace("", np.nan)

    # Keep relationship info before deduplication
    inv_patent = df[["patent_id", "inventor_id"]].dropna().drop_duplicates()

    # Deduplicated inventors table
    inventors = (
        df[["inventor_id", "name", "location_id"]]
        .dropna(subset=["inventor_id"])
        .drop_duplicates(subset="inventor_id")
    )

    print(f"  → {len(inventors):,} unique inventors, {len(inv_patent):,} patent–inventor links")
    return inventors, inv_patent


# ── 3. Companies (Assignees) ──────────────────────────────────────────────────

def build_companies() -> tuple[pd.DataFrame, pd.DataFrame]:
    print("\n[Companies / Assignees]")
    df = read_tsv(
        "g_assignee_disambiguated.tsv",
        usecols=[
            "patent_id",
            "assignee_id",
            "disambig_assignee_organization",
            "disambig_assignee_individual_name_first",
            "disambig_assignee_individual_name_last",
            "assignee_type",
            "location_id",
        ],
    )

    df["patent_id"]   = clean_str(df["patent_id"])
    df["assignee_id"] = clean_str(df["assignee_id"])
    df["org_name"]    = clean_str(df["disambig_assignee_organization"])
    df["ind_first"]   = clean_str(df["disambig_assignee_individual_name_first"])
    df["ind_last"]    = clean_str(df["disambig_assignee_individual_name_last"])
    df["location_id"] = clean_str(df["location_id"])

    # Prefer org name; fall back to individual name
    df["name"] = np.where(
        df["org_name"].notna(),
        df["org_name"],
        (df["ind_first"].fillna("") + " " + df["ind_last"].fillna("")).str.strip(),
    )
    df["name"] = df["name"].replace("", np.nan)

    # Relationship rows
    comp_patent = df[["patent_id", "assignee_id"]].dropna().drop_duplicates()
    comp_patent.columns = ["patent_id", "company_id"]

    # Deduplicated companies
    companies = (
        df[["assignee_id", "name", "assignee_type", "location_id"]]
        .dropna(subset=["assignee_id"])
        .drop_duplicates(subset="assignee_id")
        .rename(columns={"assignee_id": "company_id"})
    )

    print(f"  → {len(companies):,} unique companies, {len(comp_patent):,} patent–company links")
    return companies, comp_patent


# ── 4. Locations ─────────────────────────────────────────────────────────────

def build_locations() -> pd.DataFrame:
    print("\n[Locations]")
    df = read_tsv(
        "g_location_disambiguated.tsv",
        usecols=["location_id", "disambig_city", "disambig_state", "disambig_country"],
    )
    df.columns = ["location_id", "city", "state", "country"]
    for col in df.columns:
        df[col] = clean_str(df[col])
    df = df.dropna(subset=["location_id"]).drop_duplicates(subset="location_id")
    print(f"  → {len(df):,} locations")
    return df


# ── 5. Build relationships table ──────────────────────────────────────────────

def build_relationships(inv_patent: pd.DataFrame, comp_patent: pd.DataFrame) -> pd.DataFrame:
    print("\n[Relationships]")
    rel = inv_patent.merge(comp_patent, on="patent_id", how="outer")
    rel = rel.drop_duplicates()
    print(f"  → {len(rel):,} relationship rows")
    return rel


# ── 6. Enrich inventors/companies with country ───────────────────────────────

def enrich_with_country(df: pd.DataFrame, locations: pd.DataFrame) -> pd.DataFrame:
    """Adds 'country' column by joining on location_id."""
    loc_slim = locations[["location_id", "country"]].dropna()
    merged = df.merge(loc_slim, on="location_id", how="left")
    return merged


# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("Patent Data Cleaner")
    print("=" * 60)

    patents             = build_patents()
    inventors, inv_pat  = build_inventors()
    companies, comp_pat = build_companies()
    locations           = build_locations()

    # Enrich with country
    inventors = enrich_with_country(inventors, locations)
    companies = enrich_with_country(companies, locations)

    # Relationships
    relationships = build_relationships(inv_pat, comp_pat)

    # ── Export ────────────────────────────────────────────────────────────────
    print("\n[Saving clean files]")

    patents.to_csv(CLEAN_DIR / "clean_patents.csv", index=False)
    print(f"  ✓ clean_patents.csv  ({len(patents):,} rows)")

    inventors[["inventor_id", "name", "country"]].to_csv(
        CLEAN_DIR / "clean_inventors.csv", index=False
    )
    print(f"  ✓ clean_inventors.csv ({len(inventors):,} rows)")

    companies[["company_id", "name", "country"]].to_csv(
        CLEAN_DIR / "clean_companies.csv", index=False
    )
    print(f"  ✓ clean_companies.csv ({len(companies):,} rows)")

    relationships.to_csv(CLEAN_DIR / "clean_relationships.csv", index=False)
    print(f"  ✓ clean_relationships.csv ({len(relationships):,} rows)")

    locations.to_csv(CLEAN_DIR / "clean_locations.csv", index=False)
    print(f"  ✓ clean_locations.csv ({len(locations):,} rows)")

    print("\n✅ Cleaning complete.")
