-- Daily fact table for Power BI: every mid rate plus its daily log return
-- (ln(mid / previous mid) within the same currency). Pre-computing the return here
-- keeps the DAX volatility measure a simple STDEV.S over a column.
SELECT
    date,
    code,
    mid,
    LN(mid / LAG(mid) OVER (PARTITION BY code ORDER BY date)) AS log_return
FROM fx_rates
ORDER BY date, code;
