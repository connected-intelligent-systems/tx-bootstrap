-- Only on a stopped deployment's private copy. Preserve the entire old schema,
-- including its original Flyway history, claims, leases and transfer records.
-- Let 0.12.3 run its own migrations in the empty public schema.
\set ON_ERROR_STOP on
BEGIN;
SET LOCAL search_path = pg_catalog;
SELECT pg_get_userbyid(datdba) AS connector_role FROM pg_database
WHERE datname = current_database() \gset

DO $$
BEGIN
    IF to_regnamespace('txb_054') IS NOT NULL OR
       (SELECT array_agg(version::text ORDER BY installed_rank)
        FROM public.flyway_schema_history) IS DISTINCT FROM
        ARRAY['1.0.0','1.1.0','1.2.0','1.3.0','1.4.0','1.5.0',
              '1.6.0','1.6.1','1.6.2','1.7.0','1.8.0','1.9.0'] OR
       EXISTS (SELECT FROM public.flyway_schema_history WHERE NOT success) THEN
        RAISE EXCEPTION 'Expected an unmodified Tractus-X EDC 0.13.0 database';
    END IF;
END $$;

ALTER SCHEMA public RENAME TO txb_054;
ALTER SCHEMA txb_054 OWNER TO CURRENT_USER;
REVOKE ALL ON SCHEMA txb_054 FROM PUBLIC, :"connector_role";
CREATE SCHEMA public AUTHORIZATION :"connector_role";
REVOKE ALL ON SCHEMA public FROM PUBLIC;
DO $$
BEGIN
    IF has_schema_privilege((SELECT datdba FROM pg_database WHERE datname=current_database()),
                            'txb_054', 'USAGE') THEN
        RAISE EXCEPTION 'The connector role can still read the archive';
    END IF;
END $$;
COMMIT;
