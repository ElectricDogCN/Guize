package com.guize.assetcatalog;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.function.BiPredicate;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import javax.sql.DataSource;

/** Asset versions and private direct-play grants for the isolated M1 application. */
public final class LocalAssetCatalog {
    private static final int MAX_VERSIONS_PER_OBJECT = 100;
    private static final int MAX_GRANTS = 1024;

    private final AssetState state;
    private final Map<String, Instant> signedAt = new HashMap<>();
    private final byte[] signingKey;
    private final Clock clock;
    private final Duration grantLifetime;
    private final BiPredicate<String, String> privateAssetAcl;

    public LocalAssetCatalog(Clock clock, Duration grantLifetime, BiPredicate<String, String> privateAssetAcl) {
        this(clock, grantLifetime, privateAssetAcl, new MemoryAssetState(), new SecureRandom().generateSeed(32));
    }

    public static LocalAssetCatalog postgres(Clock clock, Duration grantLifetime,
                                              BiPredicate<String, String> privateAssetAcl,
                                              DataSource dataSource, byte[] signingKey) {
        return new LocalAssetCatalog(clock, grantLifetime, privateAssetAcl, new PostgresAssetState(dataSource),
                signingKey);
    }

    private LocalAssetCatalog(Clock clock, Duration grantLifetime, BiPredicate<String, String> privateAssetAcl,
                              AssetState state, byte[] signingKey) {
        if (grantLifetime.isNegative() || grantLifetime.isZero() || grantLifetime.compareTo(Duration.ofMinutes(5)) > 0) {
            throw new IllegalArgumentException("Invalid grant lifetime");
        }
        if (signingKey.length != 32) {
            throw new IllegalArgumentException("Expected 32 bytes of playback signing material");
        }
        this.signingKey = signingKey.clone();
        this.state = state;
        this.clock = clock;
        this.grantLifetime = grantLifetime;
        this.privateAssetAcl = privateAssetAcl;
    }

    public synchronized Version observe(String sourceObjectId, String owner, Content content) {
        return state.write(() -> observeVersion(sourceObjectId, owner, content, state.latestForObject(sourceObjectId)));
    }

    public synchronized Version observeSource(String owner, Content content) {
        return state.write(() -> {
            OwnedVersion previous = state.latestForSource(content.sourceId());
            if (previous != null && previous.version().content().locator().equals(content.locator())) {
                return observeVersion(previous.version().sourceObjectId(), owner, content, previous);
            }
            return observeVersion(id("sob_"), owner, content, null);
        });
    }

    public synchronized Version latestForSource(String actor, String sourceId) {
        OwnedVersion latest = state.latestForSource(sourceId);
        if (latest == null) {
            return null;
        }
        requireAccess(actor, latest.owner());
        return latest.version();
    }

    private Version observeVersion(String sourceObjectId, String owner, Content content, OwnedVersion latest) {
        String assetId = id("ast_");
        int number = 1;
        if (latest != null) {
            Version previous = latest.version();
            requireAccess(owner, latest.owner());
            if (!content.sourceId().equals(previous.content().sourceId())) {
                throw new Rejected(Reason.DENIED);
            }
            if (previous.content().equals(content)) {
                return previous;
            }
            assetId = previous.assetId();
            number = previous.number() + 1;
        }
        if (number > MAX_VERSIONS_PER_OBJECT) {
            throw new Rejected(Reason.CAPACITY);
        }
        Version next = new Version(id("ver_"), assetId, sourceObjectId, number,
                clock.instant().truncatedTo(ChronoUnit.MICROS), id("rnd_"), content);
        state.saveVersion(new OwnedVersion(owner, next));
        return next;
    }

    public synchronized List<Version> versions(String actor, String assetId) {
        authorizeAsset(actor, assetId);
        return state.versions(assetId);
    }

    public synchronized PlaybackPlan issue(String actor, String assetId, PlaybackRequest request, String key) {
        Issuance result = state.write(() -> issuePlan(actor, assetId, request, key));
        if (result.signedAt() != null) {
            signedAt.put(result.plan().grantId(), result.signedAt());
        }
        return result.plan();
    }

    public synchronized GrantStatus grantStatus(String actor, String assetId, String grantId) {
        authorizeAsset(actor, assetId);
        Issued issued = state.grant(grantId);
        if (issued == null || !issued.command().actor().equals(actor) || !issued.command().assetId().equals(assetId)) {
            throw new Rejected(Reason.NOT_FOUND);
        }
        boolean playable = !issued.revoked() && clock.instant().isBefore(issued.expiresAt());
        return new GrantStatus(playable, issued.expiresAt(), signedAt.get(grantId));
    }

    private Issuance issuePlan(String actor, String assetId, PlaybackRequest request, String key) {
        authorizeAsset(actor, assetId);
        List<Version> versions = state.versions(assetId);
        Version version = versions.stream().filter(v -> v.id().equals(request.versionId())).findFirst()
                .orElseThrow(() -> new Rejected(Reason.NOT_FOUND));
        if (!version.equals(versions.get(versions.size() - 1))
                || !request.protocols().contains("RANGE") || !request.codecs().contains("H264")) {
            throw new Rejected(Reason.UNSUPPORTED);
        }
        Command command = new Command(actor, assetId, key);
        Issued previous = state.issued(command);
        if (previous != null) {
            if (!previous.request().equals(request)) {
                throw new Rejected(Reason.CONFLICT);
            }
            if (previous.revoked()) {
                throw new Rejected(Reason.DENIED);
            }
            if (!clock.instant().isBefore(previous.expiresAt())) {
                throw new Rejected(Reason.EXPIRED);
            }
            return new Issuance(plan(previous), null);
        }
        if (state.grantCount() >= MAX_GRANTS) {
            throw new Rejected(Reason.CAPACITY);
        }
        String grantId = id("grt_");
        Instant now = clock.instant();
        Issued issued = new Issued(grantId, command, now.plus(grantLifetime).truncatedTo(ChronoUnit.MICROS),
                version, request, false);
        state.saveGrant(issued);
        return new Issuance(plan(issued), now);
    }

    public synchronized void revoke(String actor, String grantId) {
        state.write(() -> {
            Issued issued = state.grant(grantId);
            if (issued == null) {
                throw new Rejected(Reason.NOT_FOUND);
            }
            if (!issued.command().actor().equals(actor)) {
                throw new Rejected(Reason.DENIED);
            }
            state.revoke(issued);
            return null;
        });
    }

    public synchronized Version authorizeRange(String actor, String grantId, String renditionId, String presented) {
        Issued issued = state.grant(grantId);
        if (issued == null || issued.revoked() || !issued.command().actor().equals(actor)
                || !issued.version().renditionId().equals(renditionId) || presented == null
                || !MessageDigest.isEqual(signature(issued).getBytes(StandardCharsets.US_ASCII),
                                           presented.getBytes(StandardCharsets.UTF_8))) {
            throw new Rejected(Reason.DENIED);
        }
        if (!clock.instant().isBefore(issued.expiresAt())) {
            throw new Rejected(Reason.EXPIRED);
        }
        authorizeAsset(actor, issued.version().assetId());
        return issued.version();
    }

    private PlaybackPlan plan(Issued issued) {
        Version version = issued.version();
        return new PlaybackPlan(issued.id(), version.id(), version.renditionId(), "RANGE",
                "/media/v1/" + issued.id() + "/" + version.renditionId(), issued.expiresAt(),
                1, "BOUNDED", signature(issued));
    }

    private String signature(Issued issued) {
        String payload = String.join("|", issued.id(), issued.command().actor(), issued.version().id(),
                issued.version().renditionId(), issued.expiresAt().toString(), "play", "1", "BOUNDED");
        return sign(payload);
    }

    /** Scope the input reference to its subject and version without creating a playback grant. */
    public String inputHandle(String actor, Version version, String sha256) {
        return "inp_" + sign(String.join("|", "m1-input-v1", actor, version.assetId(), version.id(), sha256));
    }

    private String sign(String payload) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signingKey, "HmacSHA256"));
            return Base64.getUrlEncoder().withoutPadding().encodeToString(
                    mac.doFinal(payload.getBytes(StandardCharsets.US_ASCII)));
        } catch (GeneralSecurityException unavailable) {
            throw new IllegalStateException("Playback signing unavailable", unavailable);
        }
    }

    private void authorizeAsset(String actor, String assetId) {
        String owner = state.owner(assetId);
        if (owner == null) {
            throw new Rejected(Reason.NOT_FOUND);
        }
        requireAccess(actor, owner);
    }

    private void requireAccess(String actor, String owner) {
        if (!privateAssetAcl.test(actor, owner)) {
            throw new Rejected(Reason.DENIED);
        }
    }

    private static String id(String prefix) {
        return prefix + UUID.randomUUID().toString().replace("-", "");
    }

    record OwnedVersion(String owner, Version version) {
    }

    record Command(String actor, String assetId, String key) {
    }

    record Issued(String id, Command command, Instant expiresAt, Version version,
                  PlaybackRequest request, boolean revoked) {
    }

    private record Issuance(PlaybackPlan plan, Instant signedAt) {
    }

    public record GrantStatus(boolean playable, Instant expiresAt, Instant signedAt) {
    }

    public record Content(String sourceId, String locator, long length, String etag, String headerSha256) {
    }

    public record Version(String id, String assetId, String sourceObjectId, int number,
                          Instant createdAt, String renditionId, Content content) {
    }

    public record PlaybackRequest(String versionId, List<String> codecs, List<String> protocols, boolean temporary) {
    }

    public record PlaybackPlan(String grantId, String assetVersionId, String renditionId, String protocol,
                               String mediaPath, Instant expiresAt, int authorizationScopeVersion,
                               String rangePolicy, String grant) {
    }

    public enum Reason {
        NOT_FOUND, DENIED, EXPIRED, UNSUPPORTED, CONFLICT, CAPACITY
    }

    public static final class Rejected extends RuntimeException {
        private final Reason reason;

        public Rejected(Reason reason) {
            this.reason = reason;
        }

        public Reason reason() {
            return reason;
        }
    }
}
