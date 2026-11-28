-- Q15.2 expected answers: open violations per residential unit for a building. Independent of the graph.
-- hpd_violations, hpd_registrations, pluto_latest 26v1 (`watchline` database recorded in data/README.md (data through 2026-10-30), re-derived 2026-11-28).
-- Rules (decision 2026-11-18): numerator = open violations of the BIN whose own BBL is HPD-registered (the Q15.1 load scope); denominator = PLUTO unitsres of each lot the BIN is registered on
-- (lot-wide, not the building's own units). A BIN on several lots gets one row per lot, never a sum. unitsres 0 or absent (lot not in PLUTO)
-- gives "rate unavailable", never 0 or infinity. rate = open / unitsres, shown as recorded arithmetic.
-- Expected for BIN 3013901: lot 3008070024, 32 units, 20 open, rate 0.625. BIN 1000881: lot 1000390038, 0 units, 2 open, unavailable.
-- BIN 3343256: lot 3042719001 not in PLUTO, 1 open in scope (76 more open carry unregistered BBL 3042710001, excluded by scope), unavailable. BIN 1075468: two lots (1019140006 and 1019400107, 3 units and 19 open each).
SELECT l.bbl::text AS bbl, p.unitsres,
       (SELECT count(*) FROM hpd_violations v WHERE v.bin = %(bin)s AND v.violationstatus = 'Open'
         AND v.bbl IN (SELECT bbl FROM hpd_registrations WHERE bbl IS NOT NULL)) AS open_violations
FROM (SELECT DISTINCT bbl FROM hpd_registrations WHERE bin = %(bin)s AND bbl IS NOT NULL) l
LEFT JOIN pluto_latest p ON p.bbl = l.bbl
ORDER BY l.bbl;
