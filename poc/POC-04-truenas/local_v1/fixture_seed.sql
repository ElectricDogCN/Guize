BEGIN;
INSERT INTO source.data_source (id, name, kind, owner_id, status, endpoint, root_path)
VALUES ('src_poc004', 'Synthetic storage input', 'LOCAL', 'usr_poc004', 'ACTIVE', 'mount:fixture', 'fixture');

INSERT INTO asset.asset (id, canonical_title, asset_type, lifecycle_status)
VALUES ('ast_poc004', 'Synthetic original', 'OTHER', 'ACTIVE');

INSERT INTO source.object (id, data_source_id, asset_id, provider_object_id, current_path,
                           current_filename, size_bytes, etag, last_seen_at, sync_status, availability_status)
VALUES ('obj_poc004', 'src_poc004', 'ast_poc004', 'fixture-original', '/read.bin', 'read.bin',
        :sample_size, 'fixture-original-v1', CURRENT_TIMESTAMP, 'SYNCED', 'AVAILABLE');

INSERT INTO asset.version (id, asset_id, version_number, origin_source_object_id, content_length,
                           mime_type, hash_status, created_reason)
VALUES ('ver_poc004', 'ast_poc004', 1, 'obj_poc004', :sample_size, 'application/octet-stream',
        'FULL_VERIFIED', 'INITIAL');
UPDATE asset.asset SET current_version_id = 'ver_poc004' WHERE id = 'ast_poc004';

INSERT INTO asset.content_hash (asset_version_id, algorithm, hash_value, scope, verified_at)
VALUES ('ver_poc004', 'SHA256', :'sample_sha', 'FULL', CURRENT_TIMESTAMP);

INSERT INTO media.profile (id, profile_key, version, parameters, parameters_sha256, approved_at)
VALUES ('prof_poc004', 'profile_original', 1, '{}',
        encode(sha256(convert_to('{}', 'UTF8')), 'hex'), CURRENT_TIMESTAMP);

INSERT INTO media.rendition (id, asset_version_id, kind, codec, container, tool_version, profile_version_id,
                             input_sha256, output_sha256, size_bytes, quality_status, publication_status)
VALUES ('rend_poc004', 'ver_poc004', 'ORIGINAL', 'original', 'raw', 'fixture-v1', 'prof_poc004',
        :'sample_sha', :'sample_sha', :sample_size, 'PENDING', 'DRAFT');
INSERT INTO media.quality_result (rendition_id, evaluation_revision, status, evidence_id, evaluated_at)
VALUES ('rend_poc004', 1, 'PASS', 'evid_poc004_quality', CURRENT_TIMESTAMP);
UPDATE media.rendition SET quality_status = 'PASS', quality_revision = 1, publication_status = 'PUBLISHED'
WHERE id = 'rend_poc004';

INSERT INTO storage.backend (id, purpose, failure_domain_id, target_ref, connector_kind, storage_class)
VALUES ('stg_poc004_cache', 'CACHE', 'fd_poc004_cache', 'target_poc004_cache', 'LOCAL', 'HOT'),
       ('stg_poc004_formal', 'FORMAL', 'fd_poc004_formal', 'target_poc004_formal', 'LOCAL', 'HOT');

INSERT INTO storage.retention_policy (id, policy_key, version, minimum_retention_seconds, created_at)
VALUES ('pol_poc004', 'policy_poc004', 1, 86400, CURRENT_TIMESTAMP);
INSERT INTO storage.retention_hold (id, asset_id, policy_version_id, reason, created_at)
VALUES ('hold_poc004', 'ast_poc004', 'pol_poc004', 'Synthetic retention fixture', CURRENT_TIMESTAMP);

INSERT INTO storage.cache_entry (id, asset_version_id, backend_id, object_key, cache_class, state, size_bytes, expires_at)
VALUES ('cache_poc004', 'ver_poc004', 'stg_poc004_cache', 'fixture/cache', 'FULL_FILE', 'VALIDATING', 0,
        CURRENT_TIMESTAMP - interval '1 minute');
UPDATE storage.cache_entry
SET state = 'COMPLETE_CACHE', size_bytes = :sample_size, verified_size_bytes = :sample_size,
    verification_algorithm = 'SHA256', verification_sha256_or_blake3 = :'sample_sha',
    verification_evidence_id = 'evid_poc004_cache', verified_at = clock_timestamp(),
    verification_trace_id = 'trace-poc004-cache', revision = revision + 1
WHERE id = 'cache_poc004';

INSERT INTO storage.replica (id, rendition_id, backend_id, failure_domain_id, object_key, replica_class,
                             status, size_bytes, expected_sha256)
VALUES ('rep_poc004', 'rend_poc004', 'stg_poc004_formal', 'fd_poc004_formal', 'fixture/formal', 'HOT_FORMAL',
        'PLANNED', :sample_size, :'sample_sha');
UPDATE storage.replica SET status = 'VERIFYING', revision = revision + 1 WHERE id = 'rep_poc004';
UPDATE storage.replica
SET status = 'VERIFIED', readback_size_bytes = :sample_size, readback_sha256 = :'sample_sha',
    verification_evidence_id = 'evid_poc004_formal', verified_at = clock_timestamp(),
    verification_trace_id = 'trace-poc004-formal', revision = revision + 1
WHERE id = 'rep_poc004';
COMMIT;
