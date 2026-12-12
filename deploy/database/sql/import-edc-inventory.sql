-- Run as the local PostgreSQL administrator after 0.12.3 initializes public.
-- Never activate old agreements, negotiations, tokens, leases or transfers.
\set ON_ERROR_STOP on
BEGIN;
SET LOCAL search_path = pg_catalog;
DO $$
DECLARE
    relation text;
    differences boolean;
BEGIN
    IF (SELECT version FROM public.flyway_schema_history ORDER BY installed_rank DESC LIMIT 1)
            IS DISTINCT FROM '1.6.2' OR
       EXISTS (SELECT FROM public.flyway_schema_history WHERE NOT success) OR
       to_regclass('public.edc_federated_catalog') IS NULL THEN
        RAISE EXCEPTION 'Missing EDC 0.12.3 migrations';
    END IF;
    FOREACH relation IN ARRAY ARRAY['edc_business_partner_group','edc_asset',
                                    'edc_policydefinitions','edc_contract_definitions']
    LOOP
        EXECUTE format('LOCK TABLE public.%I IN EXCLUSIVE MODE', relation);
        EXECUTE format('SELECT EXISTS (SELECT FROM public.%I)', relation) INTO differences;
        IF differences THEN
            RAISE EXCEPTION 'Expected an empty destination for %', relation;
        END IF;
        EXECUTE format('INSERT INTO public.%I SELECT * FROM txb_054.%I', relation, relation);
        EXECUTE format('SELECT EXISTS (
            SELECT to_jsonb(src) FROM txb_054.%I src EXCEPT ALL
            SELECT to_jsonb(dst) FROM public.%I dst)', relation, relation) INTO differences;
        IF differences THEN
            RAISE EXCEPTION 'Inventory mismatch in %', relation;
        END IF;
    END LOOP;
END $$;
COMMIT;
