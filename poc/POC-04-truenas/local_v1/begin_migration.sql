BEGIN;
INSERT INTO storage.backend (id, purpose, failure_domain_id, target_ref, connector_kind, storage_class)
VALUES ('stg_poc004_candidate', 'FORMAL', 'fd_poc004_candidate', 'target_poc004_candidate', 'LOCAL', 'HOT');

INSERT INTO storage.replica (id, rendition_id, backend_id, failure_domain_id, object_key, replica_class,
                             status, size_bytes, expected_sha256)
SELECT 'rep_poc004_candidate', rendition_id, 'stg_poc004_candidate', 'fd_poc004_candidate',
       'fixture/candidate', 'HOT_FORMAL', 'PLANNED', size_bytes, expected_sha256
FROM storage.replica WHERE id = 'rep_poc004' AND status = 'VERIFIED'
RETURNING id \gset

INSERT INTO storage.migration (id, rendition_id, from_replica_id, to_replica_id, status, requested_at)
SELECT 'mig_poc004_candidate', rendition_id, 'rep_poc004', :'id', 'RUNNING', clock_timestamp()
FROM storage.replica WHERE id = :'id';

UPDATE storage.replica SET status = 'COPYING', revision = revision + 1 WHERE id = :'id';
COMMIT;
