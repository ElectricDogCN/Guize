package com.guize.sourcemanagement;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.guize.assetcatalog.LocalAssetCatalog;
import com.guize.assetcatalog.LocalAssetCatalog.PlaybackRequest;
import com.guize.identityaccess.LocalPlaybackIdentity;
import com.guize.taskworkflow.SourceSyncTask;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.clearInvocations;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class M1HandoffContractTest {
    private static final String OWNER_SESSION = "o".repeat(32);
    private static final String VIEWER_SESSION = "v".repeat(32);
    private static final String OWNER_AUTH = "Bearer " + OWNER_SESSION;
    private static final String VIEWER_AUTH = "Bearer " + VIEWER_SESSION;
    private static final String OWNER = LocalPlaybackIdentity.OWNER;
    private static final String CREDENTIAL_REF = "secretref_fixture";
    private static final String LOCATOR = "media/sample.mp4";
    private static final String ETAG = "\"test-etag\"";
    private static final String HEADER_HASH = "12".repeat(32);
    private static final String CONTENT_HASH = "34".repeat(32);
    private static final Instant ISSUED_AT = Instant.parse("2026-12-12T10:00:00Z");

    private final Clock clock = mock(Clock.class);
    private final WebDavBridge dav = mock(WebDavBridge.class);
    private final LocalPlaybackIdentity identity = new LocalPlaybackIdentity(
            OWNER_SESSION, VIEWER_SESSION, "proof_" + "p".repeat(32));
    private final LocalAssetCatalog assets = new LocalAssetCatalog(clock, Duration.ofSeconds(30),
            identity::canAccessPrivateAsset);
    private final LocalSourceSync sources = new LocalSourceSync(assets, dav, new SourceRegistry.Memory());
    private final M1Handoff handoff = new M1Handoff(identity, assets, sources, dav);
    private String sourceId;

    @BeforeEach
    void register() {
        when(clock.instant()).thenReturn(ISSUED_AT);
        String endpoint = "http://127.0.0.1:8920/dav/";
        when(dav.matches(endpoint, "media", CREDENTIAL_REF)).thenReturn(true);
        sourceId = sources.register(OWNER, "register_source", new LocalSourceSync.Draft("Test", "WEBDAV",
                endpoint, CREDENTIAL_REF, "media", "PRIVATE")).id();
    }

    @AfterEach
    void close() {
        sources.close();
    }

    @Test
    void referenceContainsOnlyIdentityDigestAndHandleAndCannotBeUsedAsAnAuthorization() throws Exception {
        var version = observe();
        when(dav.sha256(LOCATOR, 1664, ETAG, HEADER_HASH)).thenReturn(CONTENT_HASH);
        var metadata = handoff.version(OWNER_AUTH, version.assetId(), version.id()).orElseThrow();
        assertThat(metadata).isEqualTo(new M1Handoff.AssetVersion(version.id(), version.assetId(), sourceId,
                version.sourceObjectId(), version.renditionId(), 1664, CONTENT_HASH, LOCATOR));

        var reference = handoff.input(OWNER_AUTH, version.assetId(), version.id()).orElseThrow();
        assertThat(reference.id()).isEqualTo(version.id());
        assertThat(reference.sha256()).isEqualTo(CONTENT_HASH).isNotEqualTo(HEADER_HASH);
        assertThat(reference.opaqueHandle()).matches("inp_[A-Za-z0-9_-]{43}");
        var objectMapper = new ObjectMapper();
        assertThat(objectMapper.valueToTree(reference).properties()).hasSize(3);
        assertThat(objectMapper.writeValueAsString(reference))
                .doesNotContain(CREDENTIAL_REF, LOCATOR, ETAG, OWNER_SESSION, sourceId, version.renditionId());

        clearInvocations(dav);
        assertThat(handoff.version("Bearer " + reference.opaqueHandle(), version.assetId(), reference.id())).isEmpty();
        assertThat(handoff.input(OWNER_AUTH, version.assetId(), reference.opaqueHandle())).isEmpty();
        assertThat(handoff.playbackAcl(OWNER_AUTH, version.assetId(), reference.opaqueHandle()).playable()).isFalse();
        assertThat(handoff.signingTask(OWNER_AUTH, version.assetId(), reference.opaqueHandle())).isEmpty();
        assertThat(handoff.version(VIEWER_AUTH, version.assetId(), reference.id())).isEmpty();
        assertThat(handoff.input(VIEWER_AUTH, version.assetId(), reference.id())).isEmpty();
        assertThat(handoff.version(null, version.assetId(), reference.id())).isEmpty();
        verifyNoInteractions(dav);

        when(dav.sha256(LOCATOR, 1664, ETAG, HEADER_HASH)).thenThrow(new WebDavBridge.Unavailable());
        assertThat(handoff.input(OWNER_AUTH, version.assetId(), version.id())).isEmpty();
    }

    @Test
    void aclAndSigningAreScopedAndKeepTheOriginalExpiryAndTimestamp() {
        var version = observe();
        var command = new PlaybackRequest(version.id(), List.of("H264"), List.of("RANGE"), false);
        var plan = assets.issue(OWNER, version.assetId(), command, "playback_command");
        assertThat(handoff.playbackAcl(OWNER_AUTH, version.assetId(), plan.grantId()))
                .isEqualTo(new M1Handoff.PlaybackAcl(true, plan.expiresAt()));
        assertThat(handoff.playbackAcl(VIEWER_AUTH, version.assetId(), plan.grantId()))
                .isEqualTo(new M1Handoff.PlaybackAcl(false, null));
        assertThat(handoff.signingTask(VIEWER_AUTH, version.assetId(), plan.grantId())).isEmpty();
        assertThat(handoff.signingTask(OWNER_AUTH, "ast_unknown", plan.grantId())).isEmpty();
        assertThat(handoff.signingTask(OWNER_AUTH, version.assetId(), plan.grantId())).contains(
                new M1Handoff.TaskStatus(plan.grantId(), SourceSyncTask.Status.SUCCEEDED, null, ISSUED_AT, ISSUED_AT));

        when(clock.instant()).thenReturn(ISSUED_AT.plusSeconds(1));
        assertThat(assets.issue(OWNER, version.assetId(), command, "playback_command")).isEqualTo(plan);
        assertThat(handoff.signingTask(OWNER_AUTH, version.assetId(), plan.grantId()).orElseThrow().createdAt())
                .isEqualTo(ISSUED_AT);
        var revoked = assets.issue(OWNER, version.assetId(), command, "second_playback_command");
        assets.revoke(OWNER, revoked.grantId());
        assertThat(handoff.playbackAcl(OWNER_AUTH, version.assetId(), revoked.grantId()))
                .isEqualTo(new M1Handoff.PlaybackAcl(false, revoked.expiresAt()));

        when(clock.instant()).thenReturn(plan.expiresAt());
        assertThat(handoff.playbackAcl(OWNER_AUTH, version.assetId(), plan.grantId()))
                .isEqualTo(new M1Handoff.PlaybackAcl(false, plan.expiresAt()));
    }

    @Test
    void syncFailureExposesReasonAndTimestampsToTheOwnerOnly() throws Exception {
        when(dav.discover()).thenThrow(new WebDavBridge.Unavailable());
        var task = sources.enqueue(OWNER, sourceId, "sync_command", "INCREMENTAL");
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(3);
        while (task.snapshot().status() != SourceSyncTask.Status.FAILED && System.nanoTime() < deadline) {
            Thread.sleep(10);
        }
        assertThat(handoff.syncTask(OWNER_AUTH, task.id())).contains(new M1Handoff.TaskStatus(task.id(),
                SourceSyncTask.Status.FAILED, "SOURCE_UNAVAILABLE", task.snapshot().createdAt(),
                task.snapshot().updatedAt()));
        assertThat(task.snapshot().updatedAt()).isAfterOrEqualTo(task.snapshot().createdAt());
        assertThat(handoff.syncTask(VIEWER_AUTH, task.id())).isEmpty();
        assertThat(handoff.syncTask(OWNER_AUTH, "tsk_unknown")).isEmpty();
    }

    private LocalAssetCatalog.Version observe() {
        return assets.observeSource(OWNER, new LocalAssetCatalog.Content(sourceId, LOCATOR, 1664, ETAG, HEADER_HASH));
    }
}
