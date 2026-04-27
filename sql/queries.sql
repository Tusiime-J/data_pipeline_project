-- ============================================================
-- queries.sql  –  Analytical SQL Queries (7 required)
-- Run against: patents.db  (SQLite)
-- ============================================================


-- ── Q1: Top Inventors (most patents) ─────────────────────────
-- Who has filed the most patents?

SELECT
    i.inventor_id,
    i.name                              AS inventor_name,
    i.country,
    COUNT(DISTINCT r.patent_id)         AS patent_count
FROM inventors i
JOIN relationships r ON i.inventor_id = r.inventor_id
GROUP BY i.inventor_id, i.name, i.country
ORDER BY patent_count DESC
LIMIT 20;


-- ── Q2: Top Companies (most patents) ─────────────────────────
-- Which companies own the most patents?

SELECT
    c.company_id,
    c.name                              AS company_name,
    c.country,
    COUNT(DISTINCT r.patent_id)         AS patent_count
FROM companies c
JOIN relationships r ON c.company_id = r.company_id
GROUP BY c.company_id, c.name, c.country
ORDER BY patent_count DESC
LIMIT 20;


-- ── Q3: Countries (most patents) ─────────────────────────────
-- Which countries produce the most patents?
-- Uses the inventor's country as the country of origin.

SELECT
    i.country,
    COUNT(DISTINCT r.patent_id)         AS patent_count,
    ROUND(
        COUNT(DISTINCT r.patent_id) * 100.0 /
        (SELECT COUNT(DISTINCT patent_id) FROM relationships),
        2
    )                                   AS pct_share
FROM inventors i
JOIN relationships r ON i.inventor_id = r.inventor_id
WHERE i.country IS NOT NULL
GROUP BY i.country
ORDER BY patent_count DESC
LIMIT 20;


-- ── Q4: Trends Over Time ─────────────────────────────────────
-- How many patents are granted each year?

SELECT
    year,
    COUNT(*)                            AS patents_granted
FROM patents
WHERE year IS NOT NULL
  AND year BETWEEN 1976 AND 2025
GROUP BY year
ORDER BY year;


-- ── Q5: JOIN Query ────────────────────────────────────────────
-- Combine patents with inventors AND companies in one result set.

SELECT
    p.patent_id,
    p.title,
    p.year,
    i.name                              AS inventor_name,
    i.country                           AS inventor_country,
    c.name                              AS company_name
FROM patents p
JOIN relationships r  ON p.patent_id   = r.patent_id
JOIN inventors i      ON r.inventor_id = i.inventor_id
LEFT JOIN companies c ON r.company_id  = c.company_id
ORDER BY p.year DESC, p.patent_id
LIMIT 1000;


-- ── Q6: CTE Query ────────────────────────────────────────────
-- Use a WITH clause to find inventors whose patents are
-- overwhelmingly owned by a single company (top collaborators).

WITH inventor_company_counts AS (
    -- Step 1: count patents per inventor–company pair
    SELECT
        r.inventor_id,
        r.company_id,
        COUNT(DISTINCT r.patent_id)     AS shared_patents
    FROM relationships r
    WHERE r.company_id IS NOT NULL
    GROUP BY r.inventor_id, r.company_id
),
inventor_totals AS (
    -- Step 2: total patents per inventor
    SELECT
        inventor_id,
        COUNT(DISTINCT patent_id)       AS total_patents
    FROM relationships
    GROUP BY inventor_id
),
top_pairs AS (
    -- Step 3: find the dominant company for each inventor
    SELECT
        ic.inventor_id,
        ic.company_id,
        ic.shared_patents,
        it.total_patents,
        ROUND(ic.shared_patents * 100.0 / it.total_patents, 1) AS pct_with_company
    FROM inventor_company_counts ic
    JOIN inventor_totals it ON ic.inventor_id = it.inventor_id
)
-- Step 4: join with names and filter prolific inventors
SELECT
    i.name                              AS inventor_name,
    i.country,
    c.name                              AS primary_company,
    tp.shared_patents,
    tp.total_patents,
    tp.pct_with_company
FROM top_pairs tp
JOIN inventors  i ON tp.inventor_id = i.inventor_id
JOIN companies  c ON tp.company_id  = c.company_id
WHERE tp.total_patents >= 5
ORDER BY tp.total_patents DESC, tp.pct_with_company DESC
LIMIT 50;


-- ── Q7: Ranking Query ────────────────────────────────────────
-- Rank inventors by patent count using window functions,
-- partitioned by country so we get national rankings.

SELECT
    i.country,
    i.name                              AS inventor_name,
    COUNT(DISTINCT r.patent_id)         AS patent_count,
    RANK() OVER (
        PARTITION BY i.country
        ORDER BY COUNT(DISTINCT r.patent_id) DESC
    )                                   AS country_rank,
    RANK() OVER (
        ORDER BY COUNT(DISTINCT r.patent_id) DESC
    )                                   AS global_rank
FROM inventors i
JOIN relationships r ON i.inventor_id = r.inventor_id
WHERE i.country IS NOT NULL
GROUP BY i.inventor_id, i.name, i.country
HAVING patent_count >= 3
ORDER BY patent_count DESC
LIMIT 100;
