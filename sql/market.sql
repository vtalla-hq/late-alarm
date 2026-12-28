-- Market data validation, option volatility, join, and gap compounding.
-- Expects temp views `treasury_raw` and `french_raw` created from raw CSVs by data.load().

CREATE OR REPLACE TEMP VIEW treasury_parsed AS
SELECT
    source_file,
    row_num,
    raw_date,
    COALESCE(
        TRY_STRPTIME(raw_date, '%m/%d/%Y'),
        TRY_STRPTIME(raw_date, '%Y-%m-%d')
    )::DATE AS date,
    y3m AS raw_y3m,
    y6m AS raw_y6m,
    y1 AS raw_y1,
    y2 AS raw_y2,
    y3 AS raw_y3,
    y5 AS raw_y5,
    y7 AS raw_y7,
    y10 AS raw_y10,
    TRY_CAST(NULLIF(y3m, '') AS DOUBLE) AS y3m_pct,
    TRY_CAST(NULLIF(y6m, '') AS DOUBLE) AS y6m_pct,
    TRY_CAST(NULLIF(y1, '') AS DOUBLE) AS y1_pct,
    TRY_CAST(NULLIF(y2, '') AS DOUBLE) AS y2_pct,
    TRY_CAST(NULLIF(y3, '') AS DOUBLE) AS y3_pct,
    TRY_CAST(NULLIF(y5, '') AS DOUBLE) AS y5_pct,
    TRY_CAST(NULLIF(y7, '') AS DOUBLE) AS y7_pct,
    TRY_CAST(NULLIF(y10, '') AS DOUBLE) AS y10_pct
FROM treasury_raw
WHERE COALESCE(raw_date, '') <> ''
   OR COALESCE(y3m, '') <> ''
   OR COALESCE(y6m, '') <> ''
   OR COALESCE(y1, '') <> ''
   OR COALESCE(y2, '') <> ''
   OR COALESCE(y3, '') <> ''
   OR COALESCE(y5, '') <> ''
   OR COALESCE(y7, '') <> ''
   OR COALESCE(y10, '') <> '';

CREATE OR REPLACE TEMP VIEW french_parsed AS
SELECT
    source_file,
    row_num,
    raw_date,
    CASE
        WHEN LENGTH(raw_date) = 8 THEN TRY_STRPTIME(raw_date, '%Y%m%d')::DATE
        ELSE NULL
    END AS date,
    mkt_rf AS raw_mkt_rf,
    rf AS raw_rf,
    TRY_CAST(NULLIF(mkt_rf, '') AS DOUBLE) AS mkt_rf_pct,
    TRY_CAST(NULLIF(rf, '') AS DOUBLE) AS rf_pct
FROM french_raw
WHERE COALESCE(raw_date, '') <> ''
   OR COALESCE(mkt_rf, '') <> ''
   OR COALESCE(rf, '') <> '';

CREATE OR REPLACE TEMP VIEW validation_errors AS
-- Treasury invalid date
SELECT source_file, row_num, 'invalid Treasury date: ' || COALESCE(raw_date, '') AS message
FROM treasury_parsed
WHERE date IS NULL

UNION ALL
-- Treasury non-numeric yield cell
SELECT source_file, row_num, 'non-numeric yield value' AS message
FROM treasury_parsed
WHERE (COALESCE(raw_y3m, '') <> '' AND y3m_pct IS NULL)
   OR (COALESCE(raw_y6m, '') <> '' AND y6m_pct IS NULL)
   OR (COALESCE(raw_y1, '') <> '' AND y1_pct IS NULL)
   OR (COALESCE(raw_y2, '') <> '' AND y2_pct IS NULL)
   OR (COALESCE(raw_y3, '') <> '' AND y3_pct IS NULL)
   OR (COALESCE(raw_y5, '') <> '' AND y5_pct IS NULL)
   OR (COALESCE(raw_y7, '') <> '' AND y7_pct IS NULL)
   OR (COALESCE(raw_y10, '') <> '' AND y10_pct IS NULL)

UNION ALL
-- Treasury yield outside -5% to 25%
SELECT source_file, row_num, 'yield outside [-5%, 25%]' AS message
FROM treasury_parsed
WHERE (y3m_pct IS NOT NULL AND (y3m_pct < -5.0 OR y3m_pct > 25.0))
   OR (y6m_pct IS NOT NULL AND (y6m_pct < -5.0 OR y6m_pct > 25.0))
   OR (y1_pct IS NOT NULL AND (y1_pct < -5.0 OR y1_pct > 25.0))
   OR (y2_pct IS NOT NULL AND (y2_pct < -5.0 OR y2_pct > 25.0))
   OR (y3_pct IS NOT NULL AND (y3_pct < -5.0 OR y3_pct > 25.0))
   OR (y5_pct IS NOT NULL AND (y5_pct < -5.0 OR y5_pct > 25.0))
   OR (y7_pct IS NOT NULL AND (y7_pct < -5.0 OR y7_pct > 25.0))
   OR (y10_pct IS NOT NULL AND (y10_pct < -5.0 OR y10_pct > 25.0))

UNION ALL
-- Treasury duplicate date
SELECT source_file, row_num, 'duplicate Treasury date: ' || CAST(date AS VARCHAR) AS message
FROM (
    SELECT
        source_file,
        row_num,
        date,
        ROW_NUMBER() OVER (PARTITION BY date ORDER BY source_file, row_num) AS rn
    FROM treasury_parsed
    WHERE date IS NOT NULL
)
WHERE rn > 1

UNION ALL
-- French invalid date
SELECT source_file, row_num, 'invalid French date: ' || COALESCE(raw_date, '') AS message
FROM french_parsed
WHERE date IS NULL

UNION ALL
-- French missing or non-numeric return cell
SELECT source_file, row_num, 'missing or non-numeric French return' AS message
FROM french_parsed
WHERE mkt_rf_pct IS NULL OR rf_pct IS NULL

UNION ALL
-- French missing-value sentinel code (e.g. -99.99 or -999)
SELECT source_file, row_num, 'French missing-value code (<= -99%)' AS message
FROM french_parsed
WHERE mkt_rf_pct <= -99.0 OR rf_pct <= -99.0

UNION ALL
-- French duplicate date
SELECT source_file, row_num, 'duplicate French date: ' || CAST(date AS VARCHAR) AS message
FROM (
    SELECT
        source_file,
        row_num,
        date,
        ROW_NUMBER() OVER (PARTITION BY date ORDER BY source_file, row_num) AS rn
    FROM french_parsed
    WHERE date IS NOT NULL
)
WHERE rn > 1

UNION ALL
-- French must include 1989 rows to initialize option volatility
SELECT
    COALESCE(MIN(source_file), 'french') AS source_file,
    0 AS row_num,
    'no 1989 French rows to initialize option volatility' AS message
FROM french_parsed
HAVING COUNT(*) FILTER (WHERE date >= DATE '1989-01-01' AND date <= DATE '1989-12-31') = 0;

CREATE OR REPLACE TEMP VIEW market_daily AS
WITH RECURSIVE
init_1989 AS (
    SELECT AVG(POWER((mkt_rf_pct + rf_pct) / 100.0, 2)) AS v0
    FROM french_parsed
    WHERE date >= DATE '1989-01-01' AND date <= DATE '1989-12-31'
),
french_sample AS (
    SELECT
        date,
        (mkt_rf_pct + rf_pct) / 100.0 AS ret,
        ROW_NUMBER() OVER (ORDER BY date) AS seq
    FROM french_parsed
    WHERE date >= DATE '1990-01-01' AND date <= DATE '2026-10-30'
),
ewma_var AS (
    SELECT
        f.seq,
        f.date,
        f.ret,
        0.97 * i.v0 + 0.03 * POWER(f.ret, 2) AS var_daily
    FROM french_sample f
    CROSS JOIN init_1989 i
    WHERE f.seq = 1
    UNION ALL
    SELECT
        f.seq,
        f.date,
        f.ret,
        0.97 * e.var_daily + 0.03 * POWER(f.ret, 2) AS var_daily
    FROM ewma_var e
    JOIN french_sample f ON f.seq = e.seq + 1
),
french_vol AS (
    SELECT
        date,
        ret,
        SQRT(252.0 * var_daily) AS vol
    FROM ewma_var
),
treasury_valid AS (
    SELECT
        date,
        y3m_pct / 100.0 AS y3m,
        y6m_pct / 100.0 AS y6m,
        y1_pct / 100.0 AS y1,
        y2_pct / 100.0 AS y2,
        y3_pct / 100.0 AS y3,
        y5_pct / 100.0 AS y5,
        y7_pct / 100.0 AS y7,
        y10_pct / 100.0 AS y10
    FROM treasury_parsed
    WHERE date >= DATE '1990-01-01' AND date <= DATE '2026-10-30'
      AND y3m_pct IS NOT NULL AND y6m_pct IS NOT NULL
      AND y1_pct IS NOT NULL AND y2_pct IS NOT NULL
      AND y3_pct IS NOT NULL AND y5_pct IS NOT NULL
      AND y7_pct IS NOT NULL AND y10_pct IS NOT NULL
),
first_shared AS (
    SELECT MIN(f.date) AS min_date
    FROM french_vol f
    INNER JOIN treasury_valid t ON f.date = t.date
),
joined AS (
    SELECT
        f.date,
        f.ret,
        f.vol,
        SUM(CASE WHEN t.date IS NOT NULL THEN 1 ELSE 0 END) OVER (
            ORDER BY f.date DESC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS grp
    FROM french_vol f
    LEFT JOIN treasury_valid t ON f.date = t.date
    CROSS JOIN first_shared fs
    WHERE f.date >= fs.min_date
),
compounded AS (
    SELECT
        grp,
        MAX(date) AS date,
        PRODUCT(1.0 + ret) - 1.0 AS ret
    FROM joined
    WHERE grp > 0
    GROUP BY grp
)
SELECT
    c.date,
    c.ret,
    f.vol,
    t.y3m,
    t.y6m,
    t.y1,
    t.y2,
    t.y3,
    t.y5,
    t.y7,
    t.y10
FROM compounded c
INNER JOIN french_vol f ON f.date = c.date
INNER JOIN treasury_valid t ON t.date = c.date
ORDER BY c.date ASC;
