-- Monthly OHLC-style summary per currency plus realised volatility.
-- annualized_volatility = stddev of daily log returns * sqrt(252 trading days).
WITH daily AS (
    SELECT
        code,
        date,
        mid,
        LN(mid / LAG(mid) OVER (PARTITION BY code ORDER BY date)) AS log_return
    FROM fx_rates
),
monthly AS (
    SELECT
        code,
        CAST(date_trunc('month', date) AS DATE)  AS month,
        COUNT(*)                                 AS trading_days,
        arg_min(mid, date)                       AS open_mid,
        arg_max(mid, date)                       AS close_mid,
        MIN(mid)                                 AS low_mid,
        MAX(mid)                                 AS high_mid,
        AVG(mid)                                 AS avg_mid,
        STDDEV_SAMP(log_return) * SQRT(252)      AS annualized_volatility
    FROM daily
    GROUP BY code, month
)
SELECT
    *,
    close_mid / LAG(close_mid) OVER (PARTITION BY code ORDER BY month) - 1 AS change_mom
FROM monthly
ORDER BY code, month;
