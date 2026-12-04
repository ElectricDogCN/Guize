BEGIN;
UPDATE storage.replica SET status = 'VERIFYING', revision = revision + 1
WHERE id = 'rep_poc004_candidate' AND status = 'COPYING'
RETURNING id \gset

UPDATE storage.replica
SET status = 'VERIFIED', readback_size_bytes = :readback_size, readback_sha256 = :'readback_sha',
    verification_evidence_id = 'evid_poc004_candidate', verified_at = clock_timestamp(),
    verification_trace_id = 'trace-poc004-candidate', revision = revision + 1
WHERE id = :'id' AND status = 'VERIFYING' AND expected_sha256 = :'readback_sha' AND size_bytes = :readback_size
RETURNING id \gset

UPDATE storage.migration SET status = 'SUCCEEDED'
WHERE id = 'mig_poc004_candidate' AND to_replica_id = :'id' AND status = 'RUNNING'
RETURNING id \gset
COMMIT;
