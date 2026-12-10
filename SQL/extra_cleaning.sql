-- Extra cleaning 
-- Delete unidentified countries
BEGIN;

DELETE FROM clickstream
WHERE LOWER(TRIM(country)) IN (
    'net (*.net)',
    'com (*.com)',
    'biz (*.biz)',
    'org (*.org)',
    'int (*.int)',
    'unidentified'
);

COMMIT;