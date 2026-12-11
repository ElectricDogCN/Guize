CREATE SCHEMA IF NOT EXISTS source;
CREATE SCHEMA IF NOT EXISTS asset;

CREATE TABLE source.data_sources (
    id varchar(80) PRIMARY KEY,
    owner_id varchar(80) NOT NULL,
    registration_key varchar(128) NOT NULL,
    name varchar(256) NOT NULL,
    kind text NOT NULL CHECK (kind = 'WEBDAV'),
    endpoint varchar(2048) NOT NULL,
    root_path varchar(2048) NOT NULL,
    visibility text NOT NULL CHECK (visibility = 'PRIVATE'),
    credential_reference varchar(256) NOT NULL,
    UNIQUE (owner_id, registration_key)
);

CREATE TABLE asset.asset_versions (
    id varchar(80) PRIMARY KEY,
    asset_id varchar(80) NOT NULL,
    source_object_id varchar(80) NOT NULL,
    version_number integer NOT NULL CHECK (version_number > 0),
    observed_order bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
    created_at timestamptz NOT NULL,
    owner_id varchar(80) NOT NULL,
    rendition_id varchar(80) NOT NULL UNIQUE,
    source_id varchar(80) NOT NULL REFERENCES source.data_sources (id),
    locator text NOT NULL,
    content_length bigint NOT NULL CHECK (content_length >= 0),
    etag text NOT NULL,
    header_sha256 text NOT NULL CHECK (header_sha256 ~ '^[0-9a-f]{64}$'),
    UNIQUE (asset_id, id),
    UNIQUE (asset_id, version_number),
    UNIQUE (source_object_id, version_number)
);

CREATE INDEX m1_asset_versions_source_latest_idx
    ON asset.asset_versions (source_id, observed_order DESC);

CREATE TABLE asset.playback_plans (
    id varchar(80) PRIMARY KEY,
    actor_id varchar(80) NOT NULL,
    asset_id varchar(80) NOT NULL,
    version_id varchar(80) NOT NULL,
    idempotency_key varchar(128) NOT NULL,
    expires_at timestamptz NOT NULL,
    codecs text[] NOT NULL,
    protocols text[] NOT NULL,
    allow_temporary boolean NOT NULL,
    revoked boolean NOT NULL DEFAULT false,
    FOREIGN KEY (asset_id, version_id) REFERENCES asset.asset_versions (asset_id, id),
    UNIQUE (actor_id, asset_id, idempotency_key)
);
