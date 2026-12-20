-- Latest mid rate of every currency quoted in the newest table A, with its change
-- versus the previous table, one month ago and one year ago.
-- ASOF JOIN picks the last available quote on or before the target date, so
-- weekends and public holidays are handled without a calendar table.
WITH with_previous AS (
    SELECT
        date,
        code,
        mid,
        LAG(mid) OVER (PARTITION BY code ORDER BY date) AS previous_mid
    FROM fx_rates
),
latest AS (
    SELECT *
    FROM with_previous
    WHERE date = (SELECT MAX(date) FROM fx_rates)
)
SELECT
    l.code,
    d.name_en,
    l.date,
    l.mid,
    l.mid / l.previous_mid - 1  AS change_1d,
    l.mid / m.mid - 1           AS change_1m,
    l.mid / y.mid - 1           AS change_1y
FROM latest AS l
LEFT JOIN currencies AS d USING (code)
ASOF LEFT JOIN fx_rates AS m
    ON l.code = m.code AND CAST(l.date - INTERVAL 1 MONTH AS DATE) >= m.date
ASOF LEFT JOIN fx_rates AS y
    ON l.code = y.code AND CAST(l.date - INTERVAL 1 YEAR AS DATE) >= y.date
ORDER BY (l.code IN (SELECT code FROM major_currencies)) DESC, l.code;
