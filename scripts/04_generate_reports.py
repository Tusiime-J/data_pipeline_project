"""
Step 4: Generate Reports
=========================
Runs all 7 SQL queries against patents.db and produces:
  A) Console report   (terminal output)
  B) CSV exports      (top_inventors.csv, top_companies.csv, country_trends.csv)
  C) JSON report      (report.json)
  D) Visualizations   (charts/*.png)  — requires matplotlib
"""

import sqlite3
import json
import pandas as pd
from pathlib import Path
from datetime import datetime

BASE_DIR    = Path(__file__).resolve().parent.parent
DB_PATH     = BASE_DIR / "patents.db"
REPORTS_DIR = BASE_DIR / "reports"
CHARTS_DIR  = REPORTS_DIR / "charts"

# ── Connect ───────────────────────────────────────────────────────────────────

def conn() -> sqlite3.Connection:
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def q(sql: str, params=()) -> pd.DataFrame:
    with conn() as c:
        return pd.read_sql_query(sql, c, params=params)


# ── SQL Queries ───────────────────────────────────────────────────────────────

QUERIES = {
    "top_inventors": """
        SELECT i.name AS inventor_name, i.country,
               COUNT(DISTINCT r.patent_id) AS patent_count
        FROM inventors i
        JOIN relationships r ON i.inventor_id = r.inventor_id
        GROUP BY i.inventor_id, i.name, i.country
        ORDER BY patent_count DESC
        LIMIT 20
    """,
    "top_companies": """
        SELECT c.name AS company_name, c.country,
               COUNT(DISTINCT r.patent_id) AS patent_count
        FROM companies c
        JOIN relationships r ON c.company_id = r.company_id
        GROUP BY c.company_id, c.name, c.country
        ORDER BY patent_count DESC
        LIMIT 20
    """,
    "top_countries": """
        SELECT i.country,
               COUNT(DISTINCT r.patent_id) AS patent_count,
               ROUND(COUNT(DISTINCT r.patent_id)*100.0 /
                     (SELECT COUNT(DISTINCT patent_id) FROM relationships), 2
               ) AS pct_share
        FROM inventors i
        JOIN relationships r ON i.inventor_id = r.inventor_id
        WHERE i.country IS NOT NULL
        GROUP BY i.country
        ORDER BY patent_count DESC
        LIMIT 20
    """,
    "yearly_trends": """
        SELECT year, COUNT(*) AS patents_granted
        FROM patents
        WHERE year IS NOT NULL AND year BETWEEN 1976 AND 2025
        GROUP BY year
        ORDER BY year
    """,
    "total_patents": "SELECT COUNT(*) AS total FROM patents",
    "cte_collaborators": """
        WITH icc AS (
            SELECT r.inventor_id, r.company_id,
                   COUNT(DISTINCT r.patent_id) AS shared
            FROM relationships r WHERE r.company_id IS NOT NULL
            GROUP BY r.inventor_id, r.company_id
        ),
        itot AS (
            SELECT inventor_id, COUNT(DISTINCT patent_id) AS total
            FROM relationships GROUP BY inventor_id
        )
        SELECT i.name AS inventor_name, i.country,
               c.name AS primary_company,
               icc.shared AS shared_patents,
               itot.total AS total_patents,
               ROUND(icc.shared*100.0/itot.total,1) AS pct_with_company
        FROM icc
        JOIN itot ON icc.inventor_id = itot.inventor_id
        JOIN inventors  i ON icc.inventor_id = i.inventor_id
        JOIN companies  c ON icc.company_id  = c.company_id
        WHERE itot.total >= 5
        ORDER BY itot.total DESC, pct_with_company DESC
        LIMIT 50
    """,
    "ranked_inventors": """
        SELECT i.country, i.name AS inventor_name,
               COUNT(DISTINCT r.patent_id) AS patent_count,
               RANK() OVER (PARTITION BY i.country
                            ORDER BY COUNT(DISTINCT r.patent_id) DESC) AS country_rank,
               RANK() OVER (ORDER BY COUNT(DISTINCT r.patent_id) DESC) AS global_rank
        FROM inventors i
        JOIN relationships r ON i.inventor_id = r.inventor_id
        WHERE i.country IS NOT NULL
        GROUP BY i.inventor_id, i.name, i.country
        HAVING patent_count >= 3
        ORDER BY patent_count DESC
        LIMIT 100
    """,
    "join_sample": """
        SELECT p.patent_id, p.title, p.year,
               i.name AS inventor_name, i.country AS inventor_country,
               c.name AS company_name
        FROM patents p
        JOIN relationships r  ON p.patent_id   = r.patent_id
        JOIN inventors i      ON r.inventor_id = i.inventor_id
        LEFT JOIN companies c ON r.company_id  = c.company_id
        ORDER BY p.year DESC, p.patent_id
        LIMIT 500
    """,
}


# ── A. Console Report ─────────────────────────────────────────────────────────

def console_report(data: dict) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    total = data["total_patents"]["total"].iloc[0]

    print()
    print("=" * 55)
    print("         GLOBAL PATENT INTELLIGENCE REPORT")
    print(f"         Generated: {ts}")
    print("=" * 55)

    print(f"\n📊  Total Patents in Database : {total:,}")

    print("\n─" * 28)
    print("🏆  TOP 10 INVENTORS (most patents)")
    print("─" * 28)
    for i, row in data["top_inventors"].head(10).iterrows():
        country = row["country"] if pd.notna(row["country"]) else "??"
        print(f"  {i+1:>2}. {row['inventor_name']:<35} {row['patent_count']:>6,}  [{country}]")

    print("\n─" * 28)
    print("🏢  TOP 10 COMPANIES (most patents)")
    print("─" * 28)
    for i, row in data["top_companies"].head(10).iterrows():
        country = row["country"] if pd.notna(row["country"]) else "??"
        print(f"  {i+1:>2}. {row['company_name']:<35} {row['patent_count']:>6,}  [{country}]")

    print("\n─" * 28)
    print("🌍  TOP 10 COUNTRIES")
    print("─" * 28)
    for i, row in data["top_countries"].head(10).iterrows():
        print(f"  {i+1:>2}. {row['country']:<10} {row['patent_count']:>8,}  ({row['pct_share']:.1f}%)")

    print("\n─" * 28)
    print("📈  YEARLY TREND  (last 10 years)")
    print("─" * 28)
    recent = data["yearly_trends"].tail(10)
    for _, row in recent.iterrows():
        bar = "█" * int(row["patents_granted"] / recent["patents_granted"].max() * 30)
        print(f"  {int(row['year'])}  {bar:<30}  {row['patents_granted']:,}")

    print("\n" + "=" * 55)
    print("✅  Full CSVs & JSON saved to reports/")
    print("=" * 55 + "\n")


# ── B. CSV Exports ────────────────────────────────────────────────────────────

def save_csvs(data: dict) -> None:
    data["top_inventors"].to_csv(REPORTS_DIR / "top_inventors.csv", index=False)
    data["top_companies"].to_csv(REPORTS_DIR / "top_companies.csv", index=False)
    data["top_countries"].to_csv(REPORTS_DIR / "country_trends.csv", index=False)
    data["yearly_trends"].to_csv(REPORTS_DIR / "yearly_patent_counts.csv", index=False)
    data["join_sample"].to_csv(REPORTS_DIR / "patent_inventor_company_join.csv", index=False)
    data["cte_collaborators"].to_csv(REPORTS_DIR / "inventor_company_collaborations.csv", index=False)
    data["ranked_inventors"].to_csv(REPORTS_DIR / "inventor_rankings.csv", index=False)
    print("📁  CSVs saved to reports/")


# ── C. JSON Report ────────────────────────────────────────────────────────────

def save_json(data: dict) -> None:
    total = int(data["total_patents"]["total"].iloc[0])

    report = {
        "generated_at": datetime.now().isoformat(),
        "total_patents": total,
        "top_inventors": [
            {
                "rank": i + 1,
                "name": row["inventor_name"],
                "country": row["country"] if pd.notna(row["country"]) else None,
                "patents": int(row["patent_count"]),
            }
            for i, row in data["top_inventors"].head(10).iterrows()
        ],
        "top_companies": [
            {
                "rank": i + 1,
                "name": row["company_name"],
                "country": row["country"] if pd.notna(row["country"]) else None,
                "patents": int(row["patent_count"]),
            }
            for i, row in data["top_companies"].head(10).iterrows()
        ],
        "top_countries": [
            {
                "rank": i + 1,
                "country": row["country"],
                "patents": int(row["patent_count"]),
                "share_pct": float(row["pct_share"]),
            }
            for i, row in data["top_countries"].head(10).iterrows()
        ],
        "yearly_trends": [
            {"year": int(row["year"]), "patents_granted": int(row["patents_granted"])}
            for _, row in data["yearly_trends"].iterrows()
        ],
    }

    out = REPORTS_DIR / "report.json"
    with open(out, "w") as f:
        json.dump(report, f, indent=2)
    print(f"📄  JSON report saved to {out}")


# ── D. Visualizations ─────────────────────────────────────────────────────────

def save_charts(data: dict) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import matplotlib.ticker as mticker
    except ImportError:
        print("⚠️  matplotlib not installed — skipping charts.")
        return

    style = {"figure.facecolor": "#0f1117", "axes.facecolor": "#1a1d2e",
             "text.color": "white", "axes.labelcolor": "white",
             "xtick.color": "white", "ytick.color": "white",
             "axes.edgecolor": "#333"}
    plt.rcParams.update(style)
    accent = "#5c7cfa"
    gold   = "#ffd43b"

    # Chart 1: Yearly trends
    fig, ax = plt.subplots(figsize=(14, 5))
    yt = data["yearly_trends"]
    ax.fill_between(yt["year"], yt["patents_granted"], alpha=0.3, color=accent)
    ax.plot(yt["year"], yt["patents_granted"], color=accent, linewidth=2)
    ax.set_title("US Patents Granted per Year (1976–2025)", fontsize=15, pad=14)
    ax.set_xlabel("Year"); ax.set_ylabel("Patents Granted")
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:,.0f}"))
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "yearly_trends.png", dpi=150)
    plt.close()

    # Chart 2: Top 15 companies (horizontal bar)
    fig, ax = plt.subplots(figsize=(12, 7))
    top15 = data["top_companies"].head(15).sort_values("patent_count")
    bars = ax.barh(top15["company_name"], top15["patent_count"], color=accent)
    ax.bar_label(bars, fmt="{:,.0f}", padding=4, color="white", fontsize=9)
    ax.set_title("Top 15 Patent-Holding Companies", fontsize=14, pad=12)
    ax.set_xlabel("Patent Count")
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:,.0f}"))
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "top_companies.png", dpi=150)
    plt.close()

    # Chart 3: Top countries (pie chart)
    fig, ax = plt.subplots(figsize=(9, 9))
    tc = data["top_countries"].head(10)
    colors = [accent, gold, "#ff6b6b", "#51cf66", "#339af0",
              "#f06595", "#74c0fc", "#a9e34b", "#ffa94d", "#da77f2"]
    wedges, texts, autotexts = ax.pie(
        tc["patent_count"],
        labels=tc["country"],
        autopct="%1.1f%%",
        colors=colors,
        startangle=140,
    )
    for t in texts + autotexts:
        t.set_color("white")
    ax.set_title("Patent Share by Country (Top 10)", fontsize=14, pad=14)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "country_share.png", dpi=150)
    plt.close()

    # Chart 4: Top 20 inventors
    fig, ax = plt.subplots(figsize=(12, 8))
    top20 = data["top_inventors"].head(20).sort_values("patent_count")
    bars = ax.barh(top20["inventor_name"], top20["patent_count"], color=gold)
    ax.bar_label(bars, fmt="{:,.0f}", padding=4, color="white", fontsize=8)
    ax.set_title("Top 20 Inventors by Patent Count", fontsize=14, pad=12)
    ax.set_xlabel("Patent Count")
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "top_inventors.png", dpi=150)
    plt.close()

    print(f"📊  Charts saved to {CHARTS_DIR}/")


# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 55)
    print("Patent Report Generator")
    print("=" * 55)

    print("\n[Running SQL queries ...]")
    data = {name: q(sql) for name, sql in QUERIES.items()}
    print("  ✓ All queries complete.")

    console_report(data)
    save_csvs(data)
    save_json(data)
    save_charts(data)

    print("\n✅ All reports generated in reports/")
