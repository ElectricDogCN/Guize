package com.guize.assetcatalog;

import com.guize.assetcatalog.LocalAssetCatalog.Command;
import com.guize.assetcatalog.LocalAssetCatalog.Content;
import com.guize.assetcatalog.LocalAssetCatalog.Issued;
import com.guize.assetcatalog.LocalAssetCatalog.OwnedVersion;
import com.guize.assetcatalog.LocalAssetCatalog.PlaybackRequest;
import com.guize.assetcatalog.LocalAssetCatalog.Version;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.List;
import java.util.function.Supplier;
import javax.sql.DataSource;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

final class PostgresAssetState implements AssetState {
    private static final String GRANT_QUERY = """
            SELECT v.*, p.id AS grant_id, p.actor_id, p.idempotency_key, p.expires_at,
                   p.codecs, p.protocols, p.allow_temporary, p.revoked
            FROM asset.playback_plans p
            JOIN asset.asset_versions v ON p.asset_id = v.asset_id AND p.version_id = v.id
            """;

    private final JdbcClient jdbc;
    private final TransactionTemplate transaction;

    PostgresAssetState(DataSource dataSource) {
        jdbc = JdbcClient.create(dataSource);
        transaction = new TransactionTemplate(new DataSourceTransactionManager(dataSource));
    }

    @Override
    public <T> T write(Supplier<T> command) {
        return transaction.execute(status -> {
            // Serialize the bounded local catalog's read/modify/write decisions across connections.
            jdbc.sql("LOCK TABLE asset.asset_versions, asset.playback_plans IN SHARE ROW EXCLUSIVE MODE").update();
            return command.get();
        });
    }

    @Override
    public OwnedVersion latestForObject(String sourceObjectId) {
        return jdbc.sql("""
                SELECT * FROM asset.asset_versions WHERE source_object_id = :id
                ORDER BY version_number DESC LIMIT 1
                """).param("id", sourceObjectId).query(PostgresAssetState::ownedVersion).optional().orElse(null);
    }

    @Override
    public OwnedVersion latestForSource(String sourceId) {
        return jdbc.sql("""
                SELECT * FROM asset.asset_versions WHERE source_id = :id
                ORDER BY observed_order DESC LIMIT 1
                """).param("id", sourceId).query(PostgresAssetState::ownedVersion).optional().orElse(null);
    }

    @Override
    public String owner(String assetId) {
        return jdbc.sql("""
                SELECT owner_id FROM asset.asset_versions WHERE asset_id = :id ORDER BY version_number LIMIT 1
                """).param("id", assetId).query(String.class).optional().orElse(null);
    }

    @Override
    public List<Version> versions(String assetId) {
        return jdbc.sql("SELECT * FROM asset.asset_versions WHERE asset_id = :id ORDER BY version_number")
                .param("id", assetId).query(PostgresAssetState::version).list();
    }

    @Override
    public void saveVersion(OwnedVersion owned) {
        Version version = owned.version();
        Content content = version.content();
        jdbc.sql("""
                INSERT INTO asset.asset_versions
                    (id, asset_id, source_object_id, version_number, created_at, owner_id, rendition_id,
                     source_id, locator, content_length, etag, header_sha256)
                VALUES
                    (:id, :asset, :object, :number, :created, :owner, :rendition,
                     :source, :locator, :length, :etag, :hash)
                """)
                .param("id", version.id()).param("asset", version.assetId()).param("object", version.sourceObjectId())
                .param("number", version.number()).param("created", version.createdAt().atOffset(ZoneOffset.UTC))
                .param("owner", owned.owner()).param("rendition", version.renditionId())
                .param("source", content.sourceId()).param("locator", content.locator())
                .param("length", content.length()).param("etag", content.etag()).param("hash", content.headerSha256())
                .update();
    }

    @Override
    public Issued issued(Command command) {
        return jdbc.sql(GRANT_QUERY + """
                WHERE p.actor_id = :actor AND p.asset_id = :asset AND p.idempotency_key = :key
                """).param("actor", command.actor()).param("asset", command.assetId()).param("key", command.key())
                .query(PostgresAssetState::issued).optional().orElse(null);
    }

    @Override
    public Issued grant(String grantId) {
        return jdbc.sql(GRANT_QUERY + "WHERE p.id = :id").param("id", grantId)
                .query(PostgresAssetState::issued).optional().orElse(null);
    }

    @Override
    public long grantCount() {
        return jdbc.sql("SELECT count(*) FROM asset.playback_plans").query(Long.class).single();
    }

    @Override
    public void saveGrant(Issued issued) {
        jdbc.sql("""
                INSERT INTO asset.playback_plans
                    (id, actor_id, asset_id, version_id, idempotency_key, expires_at, codecs, protocols, allow_temporary)
                VALUES (:id, :actor, :asset, :version, :key, :expiry, :codecs, :protocols, :temporary)
                """)
                .param("id", issued.id()).param("actor", issued.command().actor())
                .param("asset", issued.command().assetId()).param("version", issued.version().id())
                .param("key", issued.command().key()).param("expiry", issued.expiresAt().atOffset(ZoneOffset.UTC))
                .param("codecs", issued.request().codecs().toArray(String[]::new), Types.ARRAY)
                .param("protocols", issued.request().protocols().toArray(String[]::new), Types.ARRAY)
                .param("temporary", issued.request().temporary()).update();
    }

    @Override
    public void revoke(Issued issued) {
        jdbc.sql("UPDATE asset.playback_plans SET revoked = true WHERE id = :id")
                .param("id", issued.id()).update();
    }

    private static OwnedVersion ownedVersion(ResultSet row, int index) throws SQLException {
        return new OwnedVersion(row.getString("owner_id"), version(row, index));
    }

    private static Version version(ResultSet row, int index) throws SQLException {
        Content content = new Content(row.getString("source_id"), row.getString("locator"),
                row.getLong("content_length"), row.getString("etag"), row.getString("header_sha256"));
        return new Version(row.getString("id"), row.getString("asset_id"), row.getString("source_object_id"),
                row.getInt("version_number"), row.getObject("created_at", OffsetDateTime.class).toInstant(),
                row.getString("rendition_id"), content);
    }

    private static Issued issued(ResultSet row, int index) throws SQLException {
        Version version = version(row, index);
        Command command = new Command(row.getString("actor_id"), version.assetId(), row.getString("idempotency_key"));
        PlaybackRequest request = new PlaybackRequest(version.id(), List.of((String[]) row.getArray("codecs").getArray()),
                List.of((String[]) row.getArray("protocols").getArray()), row.getBoolean("allow_temporary"));
        return new Issued(row.getString("grant_id"), command, row.getObject("expires_at", OffsetDateTime.class).toInstant(),
                version, request, row.getBoolean("revoked"));
    }
}
