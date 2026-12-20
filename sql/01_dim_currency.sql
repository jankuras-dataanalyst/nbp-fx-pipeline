-- Currency dimension enriched with coverage statistics.
-- is_active: the currency is quoted in the newest table A.
SELECT
    c.code,
    c.name_en,
    c.name_pl,
    MIN(f.date)                                          AS first_date,
    MAX(f.date)                                          AS last_date,
    COUNT(f.date)                                        AS observations,
    MAX(f.date) = (SELECT MAX(date) FROM fx_rates)       AS is_active,
    c.code IN (SELECT code FROM major_currencies)        AS is_major
FROM currencies AS c
LEFT JOIN fx_rates AS f USING (code)
GROUP BY c.code, c.name_en, c.name_pl
ORDER BY c.code;
