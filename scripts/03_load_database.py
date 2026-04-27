"""
Step 3: Load Clean Data into SQLite Database
=============================================
Reads clean CSVs and loads them into patents.db
using the schema defined in sql/schema.sql.
"""

import sqlite3
import pandas as pd
from pathlib import Path


BASE_DIR   = Path(__file__).resolve().parent.parent  # goes up from scripts/ to project root
CLEAN_DIR  = BASE_DIR / "data" / "clean"
DB_PATH    = BASE_DIR / "patents.db"
SCHEMA_SQL = BASE_DIR / "sql" / "schema.sql"

CHUNK_SIZE = 100_000   # rows per INSERT batch


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA cache_size=-64000;")   # 64 MB cache
    return conn


def apply_schema(conn: sqlite3.Connection) -> None:
    print("[schema] Applying schema.sql ...")
    with open(SCHEMA_SQL) as f:
        conn.executescript(f.read())
    conn.commit()
    print("  ✓ Schema applied.")


def load_csv(
    conn: sqlite3.Connection,
    csv_path: Path,
    table: str,
    if_exists: str = "append",
) -> None:
    print(f"[load] {csv_path.name} → {table} ...")
    total = 0
    for chunk in pd.read_csv(csv_path, chunksize=CHUNK_SIZE, low_memory=False):
        chunk.to_sql(table, conn, if_exists=if_exists, index=False)
        if_exists = "append"   # first chunk may replace; rest always append
        total += len(chunk)
    conn.commit()
    print(f"  ✓ {total:,} rows loaded.")


def verify(conn: sqlite3.Connection) -> None:
    print("\n[verify] Row counts:")
    for table in ["patents", "inventors", "companies", "relationships", "locations"]:
        cur = conn.execute(f"SELECT COUNT(*) FROM {table}")
        count = cur.fetchone()[0]
        print(f"  {table:<18} {count:>12,} rows")


if __name__ == "__main__":
    print("=" * 60)
    print("Patent Database Loader")
    print("=" * 60)

    conn = get_connection()
    apply_schema(conn)

    # Load in dependency order
    load_csv(conn, CLEAN_DIR / "clean_locations.csv",     "locations",  if_exists="replace")
    load_csv(conn, CLEAN_DIR / "clean_patents.csv",       "patents",    if_exists="replace")
    load_csv(conn, CLEAN_DIR / "clean_inventors.csv",     "inventors",  if_exists="replace")
    load_csv(conn, CLEAN_DIR / "clean_companies.csv",     "companies",  if_exists="replace")
    load_csv(conn, CLEAN_DIR / "clean_relationships.csv", "relationships", if_exists="replace")

    verify(conn)
    conn.close()
    print(f"\n✅ Database saved to {DB_PATH.resolve()}")
