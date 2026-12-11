package com.guize.sourcemanagement;

import com.guize.assetcatalog.LocalAssetCatalog;
import com.guize.assetcatalog.LocalAssetCatalog.Content;
import com.guize.assetcatalog.LocalAssetCatalog.GrantStatus;
import com.guize.assetcatalog.LocalAssetCatalog.Version;
import com.guize.identityaccess.LocalPlaybackIdentity;
import com.guize.taskworkflow.SourceSyncTask;
import java.time.Instant;
import java.util.Optional;

/** Read-only Java entry point for downstream M1 consumers in the control plane. */
public final class M1Handoff {
    private final LocalPlaybackIdentity identity;
    private final LocalAssetCatalog assets;
    private final LocalSourceSync sources;
    private final WebDavBridge dav;

    M1Handoff(LocalPlaybackIdentity identity, LocalAssetCatalog assets, LocalSourceSync sources, WebDavBridge dav) {
        this.identity = identity;
        this.assets = assets;
        this.sources = sources;
        this.dav = dav;
    }

    public Optional<AssetVersion> version(String authorization, String assetId, String versionId) {
        return verifiedVersion(authorization, assetId, versionId).map(verified -> {
            Version version = verified.version();
            Content content = version.content();
            return new AssetVersion(version.id(), version.assetId(), content.sourceId(), version.sourceObjectId(),
                    version.renditionId(), content.length(), verified.sha256(), content.locator());
        });
    }

    /** The handle binds the subject, version and digest and conveys no retrieval authority. */
    public Optional<InputReference> input(String authorization, String assetId, String versionId) {
        return verifiedVersion(authorization, assetId, versionId).map(verified -> new InputReference(
                verified.version().id(), verified.sha256(),
                assets.inputHandle(verified.actor(), verified.version(), verified.sha256())));
    }

    /** An existing grant's effective ACL, evaluated without issuing or returning a grant. */
    public PlaybackAcl playbackAcl(String authorization, String assetId, String grantId) {
        return grantStatus(authorization, assetId, grantId)
                .map(status -> new PlaybackAcl(status.playable(), status.expiresAt()))
                .orElseGet(() -> new PlaybackAcl(false, null));
    }

    public Optional<TaskStatus> syncTask(String authorization, String taskId) {
        String actor = identity.identify(authorization);
        if (actor == null) {
            return Optional.empty();
        }
        try {
            var task = sources.status(actor, taskId);
            return Optional.of(new TaskStatus(task.id(), task.status(),
                    task.failure() == null ? null : task.failure().name(), task.createdAt(), task.updatedAt()));
        } catch (LocalSourceSync.Rejected unavailable) {
            return Optional.empty();
        }
    }

    /** The synchronous signing operation has a receipt only where its issuance was observed. */
    public Optional<TaskStatus> signingTask(String authorization, String assetId, String grantId) {
        return grantStatus(authorization, assetId, grantId).map(GrantStatus::signedAt).map(signedAt ->
                new TaskStatus(grantId, SourceSyncTask.Status.SUCCEEDED, null, signedAt, signedAt));
    }

    private Optional<GrantStatus> grantStatus(String authorization, String assetId, String grantId) {
        String actor = identity.identify(authorization);
        if (actor == null || assetId == null || grantId == null) {
            return Optional.empty();
        }
        try {
            return Optional.of(assets.grantStatus(actor, assetId, grantId));
        } catch (LocalAssetCatalog.Rejected unavailable) {
            return Optional.empty();
        }
    }

    private Optional<VerifiedVersion> verifiedVersion(String authorization, String assetId, String versionId) {
        String actor = identity.identify(authorization);
        if (actor == null || assetId == null || versionId == null) {
            return Optional.empty();
        }
        try {
            Version version = findVersion(actor, assetId, versionId);
            if (version == null) {
                return Optional.empty();
            }
            Content content = version.content();
            sources.authorizeVersionSource(actor, content);
            String sha256 = dav.sha256(content.locator(), content.length(), content.etag(), content.headerSha256());
            sources.authorizeVersionSource(actor, content);
            return version.equals(findVersion(actor, assetId, versionId))
                    ? Optional.of(new VerifiedVersion(actor, version, sha256)) : Optional.empty();
        } catch (LocalAssetCatalog.Rejected | LocalSourceSync.Rejected | WebDavBridge.Unavailable unavailable) {
            return Optional.empty();
        }
    }

    private Version findVersion(String actor, String assetId, String versionId) {
        return assets.versions(actor, assetId).stream().filter(version -> version.id().equals(versionId))
                .findFirst().orElse(null);
    }

    private record VerifiedVersion(String actor, Version version, String sha256) {
    }

    public record AssetVersion(String id, String assetId, String sourceId, String sourceObjectId, String renditionId,
                               long contentLength, String sha256, String sourceObjectPath) {
    }

    public record InputReference(String id, String sha256, String opaqueHandle) {
    }

    public record PlaybackAcl(boolean playable, Instant expiresAt) {
    }

    public record TaskStatus(String id, SourceSyncTask.Status status, String reasonCode,
                             Instant createdAt, Instant updatedAt) {
    }
}
