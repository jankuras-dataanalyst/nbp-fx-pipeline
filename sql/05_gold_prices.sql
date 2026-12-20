-- Gold price expressed in PLN, EUR and USD.
-- Separates the "gold got more expensive" effect from the "zloty got weaker" effect:
-- if the PLN price rises faster than the USD price, part of the move is the currency.
WITH eur AS (SELECT date, mid FROM fx_rates WHERE code = 'EUR'),
     usd AS (SELECT date, mid FROM fx_rates WHERE code = 'USD')
SELECT
    g.date,
    g.price_pln_per_g,
    g.price_pln_per_g / e.mid                 AS price_eur_per_g,
    g.price_pln_per_g / u.mid                 AS price_usd_per_g,
    g.price_pln_per_g / u.mid * 31.1034768    AS price_usd_per_troy_oz
FROM gold AS g
ASOF LEFT JOIN eur AS e ON g.date >= e.date
ASOF LEFT JOIN usd AS u ON g.date >= u.date
ORDER BY g.date;
