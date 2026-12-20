-- 30-trading-day rolling volatility (annualised) of the major currencies vs PLN.
-- Rows are returned only once a full 30-day window of returns is available.
WITH daily AS (
    SELECT
        code,
        date,
        LN(mid / LAG(mid) OVER (PARTITION BY code ORDER BY date)) AS log_return
    FROM fx_rates
    WHERE code IN (SELECT code FROM major_currencies)
)
SELECT
    date,
    code,
    STDDEV_SAMP(log_return) OVER w * SQRT(252) AS volatility_30d
FROM daily
WINDOW w AS (PARTITION BY code ORDER BY date ROWS BETWEEN 29 PRECEDING AND CURRENT ROW)
QUALIFY COUNT(log_return) OVER w = 30
ORDER BY date, code;
