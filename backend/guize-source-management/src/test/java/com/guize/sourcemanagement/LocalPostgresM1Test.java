package com.guize.sourcemanagement;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.guize.assetcatalog.LocalAssetCatalog;
import com.guize.assetcatalog.LocalAssetCatalog.Content;
import com.guize.assetcatalog.LocalAssetCatalog.PlaybackRequest;
import com.guize.assetcatalog.LocalAssetCatalog.Reason;
import com.guize.assetcatalog.LocalAssetCatalog.Rejected;
import com.guize.identityaccess.LocalPlaybackIdentity;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.jdbc.core.simple.JdbcClient;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatExceptionOfType;

@EnabledIfEnvironmentVariable(named = "GUIZE_M1_PG_TEST_URL", matches = ".+")
class LocalPostgresM1Test {
    private static final String OWNER = LocalPlaybackIdentity.OWNER;
    private static final String VIEWER = LocalPlaybackIdentity.VIEWER;
    private static final Duration LIFETIME = Duration.ofSeconds(30);
    private static final Clock CLOCK = Clock.fixed(Instant.parse("2026-12-12T00:00:00.123456789Z"), ZoneOffset.UTC);
    private static final byte[] SIGNING_KEY = new SecureRandom().generateSeed(32);
    private static final LocalSourceSync.Draft DRAFT = new LocalSourceSync.Draft("M1 PG sample", "WEBDAV",
            "http://127.0.0.1:8920/dav/", "secretref_m1_test", "media", "PRIVATE");
    private static DataSource database;

    @BeforeAll
    static void migrate() throws Exception {
        database = LocalPostgresConfiguration.migratedDataSource(System.getenv("GUIZE_M1_PG_TEST_URL"),
                System.getenv("GUIZE_M1_PG_USER"),
                Files.readString(Path.of(System.getenv("GUIZE_M1_PG_PASSWORD_FILE"))).stripTrailing());
    }

    @Test
    void registrationsAndObservationsReplayAcrossConnectionAndApplicationInstances() throws Exception {
        LocalAssetCatalog first = catalog(CLOCK);
        LocalAssetCatalog second = catalog(CLOCK);
        String registrationKey = UUID.randomUUID().toString();
        var workers = Executors.newFixedThreadPool(2);
        try (LocalSourceSync original = sourceSync(first); LocalSourceSync reopened = sourceSync(second)) {
            var registration = workers.submit(() -> original.register(OWNER, registrationKey, DRAFT));
            var replay = workers.submit(() -> reopened.register(OWNER, registrationKey, DRAFT));
            String sourceId = registration.get(10, TimeUnit.SECONDS).id();
            assertThat(replay.get(10, TimeUnit.SECONDS).id()).isEqualTo(sourceId);
            var changedDraft = new LocalSourceSync.Draft("Changed name", DRAFT.kind(), DRAFT.endpoint(),
                    DRAFT.credentialReference(), DRAFT.root(), DRAFT.visibility());
            assertThatExceptionOfType(LocalSourceSync.Rejected.class)
                    .isThrownBy(() -> reopened.register(OWNER, registrationKey, changedDraft))
                    .matches(error -> error.reason() == LocalSourceSync.Reason.COMMAND_CONFLICT);

            Content originalContent = content(sourceId, "\"v1\"");
            var observation = workers.submit(() -> first.observeSource(OWNER, originalContent));
            var repetition = workers.submit(() -> second.observeSource(OWNER, originalContent));
            var version = observation.get(10, TimeUnit.SECONDS);
            assertThat(repetition.get(10, TimeUnit.SECONDS)).isEqualTo(version);
            assertThat(reopened.latest(OWNER, sourceId)).isEqualTo(version);
            assertThatExceptionOfType(LocalSourceSync.Rejected.class)
                    .isThrownBy(() -> reopened.latest(VIEWER, sourceId))
                    .matches(error -> error.reason() == LocalSourceSync.Reason.DENIED);

            var changedVersion = second.observeSource(OWNER, content(sourceId, "\"v2\""));
            assertThat(changedVersion.number()).isEqualTo(2);
            assertThat(changedVersion.assetId()).isEqualTo(version.assetId());
            assertThat(first.versions(OWNER, version.assetId())).containsExactly(version, changedVersion);
            assertThat(JdbcClient.create(database).sql("SELECT count(*) FROM asset.asset_versions WHERE source_id = :id")
                    .param("id", sourceId).query(Long.class).single()).isEqualTo(2);
        } finally {
            workers.shutdownNow();
        }
    }

    @Test
    void playbackPlanRetainsSignatureIdempotencyExpiryAndRevocationAfterReopen() throws Exception {
        LocalAssetCatalog first = catalog(CLOCK);
        String sourceId;
        try (LocalSourceSync sources = sourceSync(first)) {
            sourceId = sources.register(OWNER, UUID.randomUUID().toString(), DRAFT).id();
        }
        var version = first.observeSource(OWNER, content(sourceId, "\"v1\""));
        String asset = version.assetId();
        PlaybackRequest request = new PlaybackRequest(version.id(), List.of("H264", "AV1"), List.of("RANGE"), false);
        LocalAssetCatalog reopened = catalog(CLOCK);
        var workers = Executors.newFixedThreadPool(2);
        LocalAssetCatalog.PlaybackPlan plan;
        try {
            var issued = workers.submit(() -> first.issue(OWNER, asset, request, "same_plan_command"));
            var replay = workers.submit(() -> reopened.issue(OWNER, asset, request, "same_plan_command"));
            plan = issued.get(10, TimeUnit.SECONDS);
            assertThat(replay.get(10, TimeUnit.SECONDS)).isEqualTo(plan);
        } finally {
            workers.shutdownNow();
        }
        assertThat(reopened.authorizeRange(OWNER, plan.grantId(), plan.renditionId(), plan.grant())).isEqualTo(version);
        assertThatExceptionOfType(Rejected.class).isThrownBy(() ->
                reopened.authorizeRange(VIEWER, plan.grantId(), plan.renditionId(), plan.grant()))
                .matches(error -> error.reason() == Reason.DENIED);
        assertThatExceptionOfType(Rejected.class).isThrownBy(() -> reopened.revoke(VIEWER, plan.grantId()))
                .matches(error -> error.reason() == Reason.DENIED);
        PlaybackRequest changed = new PlaybackRequest(version.id(), List.of("H264"), List.of("RANGE"), false);
        assertThatExceptionOfType(Rejected.class)
                .isThrownBy(() -> reopened.issue(OWNER, asset, changed, "same_plan_command"))
                .matches(error -> error.reason() == Reason.CONFLICT);
        assertThat(catalog(Clock.fixed(plan.expiresAt().minusNanos(1), ZoneOffset.UTC))
                .authorizeRange(OWNER, plan.grantId(), plan.renditionId(), plan.grant())).isEqualTo(version);
        LocalAssetCatalog expired = catalog(Clock.fixed(plan.expiresAt(), ZoneOffset.UTC));
        assertThatExceptionOfType(Rejected.class)
                .isThrownBy(() -> expired.authorizeRange(OWNER, plan.grantId(), plan.renditionId(), plan.grant()))
                .matches(error -> error.reason() == Reason.EXPIRED);
        assertThatExceptionOfType(Rejected.class)
                .isThrownBy(() -> expired.issue(OWNER, asset, request, "same_plan_command"))
                .matches(error -> error.reason() == Reason.EXPIRED);

        reopened.revoke(OWNER, plan.grantId());
        first.revoke(OWNER, plan.grantId());
        assertThatExceptionOfType(Rejected.class)
                .isThrownBy(() -> first.authorizeRange(OWNER, plan.grantId(), plan.renditionId(), plan.grant()))
                .matches(error -> error.reason() == Reason.DENIED);
        assertThatExceptionOfType(Rejected.class)
                .isThrownBy(() -> first.issue(OWNER, asset, request, "same_plan_command"))
                .matches(error -> error.reason() == Reason.DENIED);
        assertThat(JdbcClient.create(database).sql("SELECT revoked FROM asset.playback_plans WHERE asset_id = :asset")
                .param("asset", asset).query(Boolean.class).single()).isTrue();
    }

    private static Content content(String sourceId, String etag) {
        return new Content(sourceId, "media/sample.mp4", 1664, etag, "ab".repeat(32));
    }

    private static LocalAssetCatalog catalog(Clock clock) {
        return LocalAssetCatalog.postgres(clock, LIFETIME, (actor, owner) -> owner.equals(actor), database, SIGNING_KEY);
    }

    private static LocalSourceSync sourceSync(LocalAssetCatalog catalog) {
        WebDavBridge bridge = new WebDavBridge(new ObjectMapper(), Path.of("../../plugins/connectors/webdav/package"),
                DRAFT.endpoint(), DRAFT.root(), DRAFT.credentialReference());
        return new LocalSourceSync(catalog, bridge, new PostgresSourceRegistry(database));
    }
}
