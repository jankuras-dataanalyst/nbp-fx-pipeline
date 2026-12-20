-- Calendar-year performance of each currency against PLN (year-end close vs
-- previous year-end close). Positive = the currency strengthened, PLN weakened.
-- The current year is year-to-date (is_complete_year = false).
WITH yearly AS (
    SELECT
        code,
        YEAR(date)          AS year,
        arg_max(mid, date)  AS close_mid,
        MAX(date)           AS last_date
    FROM fx_rates
    GROUP BY code, year
)
SELECT
    code,
    year,
    close_mid,
    close_mid / LAG(close_mid) OVER (PARTITION BY code ORDER BY year) - 1 AS change_yoy,
    year < YEAR((SELECT MAX(date) FROM fx_rates))                           AS is_complete_year
FROM yearly
ORDER BY code, year;
