-- Run with psql against the IssuerService database while issuance is paused.
-- Only change the standard tx-bootstrap endpoint for the specified issuer.
\set ON_ERROR_STOP on
BEGIN;

SELECT did, participant_context_id, did_document->'service' AS services
FROM public.did_resources
WHERE did = :'issuer_did' AND participant_context_id = :'issuer_context'
FOR UPDATE;

WITH target AS (
    SELECT d.did, (s.pos - 1)::text AS idx
    FROM public.did_resources d
    CROSS JOIN LATERAL json_array_elements(d.did_document->'service')
        WITH ORDINALITY AS s(item, pos)
    WHERE d.did = :'issuer_did'
      AND d.participant_context_id = :'issuer_context'
      AND s.item->>'id' = d.did || '#credential-service'
      AND s.item->>'type' = 'IssuerService'
      AND s.item->>'serviceEndpoint' = :'issuance_url' || '/v1alpha/participants/' || d.participant_context_id
)
UPDATE public.did_resources d
SET did_document = jsonb_set(
    d.did_document::jsonb,
    ARRAY['service', target.idx, 'serviceEndpoint'],
    to_jsonb(:'issuance_url' || '/v1beta/participants/' || d.participant_context_id),
    false
)::json
FROM target
WHERE d.did = target.did AND (SELECT count(*) FROM target) = 1
RETURNING d.did, d.did_document->'service' AS updated_services;

COMMIT;
