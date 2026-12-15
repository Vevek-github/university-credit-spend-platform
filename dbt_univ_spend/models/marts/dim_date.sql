WITH date_spine AS (
    SELECT
        DATEADD('DAY', SEQ4(), '2026-10-01'::DATE) AS date_day
    FROM TABLE(GENERATOR(ROWCOUNT => 180))
)
SELECT
    date_day,
    YEAR(date_day) AS calendar_year,
    MONTH(date_day) AS calendar_month,
    TO_CHAR(date_day, 'YYYY-MM') AS year_month,
    DAYNAME(date_day) AS day_name,
    CASE WHEN DAYOFWEEKISO(date_day) IN (6, 7) THEN TRUE ELSE FALSE END AS is_weekend,
    -- University Fiscal Year (July 1 – June 30)
    CASE WHEN MONTH(date_day) >= 7 THEN YEAR(date_day) + 1 ELSE YEAR(date_day) END AS fiscal_year
FROM date_spine
