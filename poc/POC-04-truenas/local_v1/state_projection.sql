WITH fixture AS (
SELECT jsonb_build_object(
    'observedAt', clock_timestamp(),
    'assets', COALESCE((
        SELECT jsonb_agg(jsonb_build_object(
            'assetId', a.id, 'versionId', v.id, 'metadata',
            jsonb_build_object('title', a.canonical_title, 'mediaType', v.mime_type)
        ) ORDER BY a.id)
        FROM asset.asset a JOIN asset.version v ON v.id = a.current_version_id
        WHERE a.id = 'ast_poc004'
    ), '[]'),
    'sourceMappings', COALESCE((
        SELECT jsonb_agg(jsonb_build_object(
            'sourceId', o.data_source_id, 'objectId', o.id, 'assetId', o.asset_id, 'versionId', v.id
        ) ORDER BY o.id)
        FROM asset.version v JOIN source.object o ON o.id = v.origin_source_object_id
        WHERE v.id = 'ver_poc004'
    ), '[]'),
    'retention', COALESCE((
        SELECT jsonb_agg(jsonb_build_object(
            'assetId', h.asset_id, 'policyId', h.policy_version_id, 'state',
            CASE WHEN h.released_at IS NULL THEN 'retained' ELSE 'released' END
        ) ORDER BY h.id)
        FROM storage.retention_hold h
        WHERE h.id = 'hold_poc004'
    ), '[]'),
    'replicas', COALESCE((
        SELECT jsonb_agg(jsonb_build_object(
            'replicaId', r.id, 'assetId', v.asset_id, 'versionId', v.id,
            'state', r.status, 'verifiedHash', r.readback_sha256
        ) ORDER BY r.id)
        FROM storage.replica r
        JOIN media.rendition m ON m.id = r.rendition_id
        JOIN asset.version v ON v.id = m.asset_version_id
        WHERE m.kind = 'ORIGINAL' AND v.id = 'ver_poc004' AND r.status IN ('COPYING', 'VERIFIED')
    ), '[]'),
    'caches', COALESCE((
        SELECT jsonb_agg(jsonb_build_object(
            'cacheId', c.id, 'assetId', v.asset_id, 'versionId', v.id,
            'state', 'COMPLETE', 'verifiedHash', c.verification_sha256_or_blake3
        ) ORDER BY c.id)
        FROM storage.cache_entry c JOIN asset.version v ON v.id = c.asset_version_id
        WHERE v.id = 'ver_poc004' AND c.state IN ('COMPLETE_CACHE', 'PINNED_CACHE')
    ), '[]')
) AS state
)
SELECT jsonb_build_object(
    'identity', jsonb_build_object(
        'catalog', current_database(),
        'catalogOid', (SELECT oid::text FROM pg_database WHERE datname = current_database()),
        'clusterIdentifier', (SELECT system_identifier::text FROM pg_control_system()),
        'postmasterStartedAt', pg_postmaster_start_time(),
        'tcpListenAddresses', current_setting('listen_addresses')
    ),
    'projection', fixture.state,
    'cacheHistory', COALESCE((
        SELECT jsonb_agg(jsonb_build_object(
            'id', c.id, 'state', c.state, 'revision', c.revision, 'objectKey', c.object_key,
            'assetVersionId', c.asset_version_id, 'verifiedBytes', c.verified_size_bytes,
            'verifiedHash', c.verification_sha256_or_blake3, 'verifiedAt', c.verified_at
        ) ORDER BY c.id)
        FROM storage.cache_entry c WHERE c.id = 'cache_poc004'
    ), '[]')
)
FROM fixture;
