package com.guize.assetcatalog;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.function.BiPredicate;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

/** Asset versions and private direct-play grants for the isolated M1 application. */
public final class LocalAssetCatalog {
    private static final int MAX_VERSIONS_PER_OBJECT = 100;
    private static final int MAX_GRANTS = 1024;

    private final Map<String, Asset> assets = new HashMap<>();
    private final Map<String, Asset> bySourceObject = new HashMap<>();
    private final Map<String, Issued> grants = new HashMap<>();
    private final Map<Command, Issued> issuedByCommand = new HashMap<>();
    private final byte[] signingKey = new SecureRandom().generateSeed(32);
    private final Clock clock;
    private final Duration grantLifetime;
    private final BiPredicate<String, String> privateAssetAcl;

    public LocalAssetCatalog(Clock clock, Duration grantLifetime, BiPredicate<String, String> privateAssetAcl) {
        if (grantLifetime.isNegative() || grantLifetime.isZero() || grantLifetime.compareTo(Duration.ofMinutes(5)) > 0) {
            throw new IllegalArgumentException("Invalid grant lifetime");
        }
        this.clock = clock;
        this.grantLifetime = grantLifetime;
        this.privateAssetAcl = privateAssetAcl;
    }

    public synchronized Version observe(String sourceObjectId, String owner, Content content) {
        Asset asset = bySourceObject.get(sourceObjectId);
        if (asset == null) {
            asset = new Asset(id("ast_"), owner);
            bySourceObject.put(sourceObjectId, asset);
            assets.put(asset.id(), asset);
        }
        List<Version> versions = asset.versions();
        if (!versions.isEmpty()) {
            Version previous = versions.get(versions.size() - 1);
            if (previous.content().equals(content)) {
                return previous;
            }
        }
        if (versions.size() >= MAX_VERSIONS_PER_OBJECT) {
            throw new Rejected(Reason.CAPACITY);
        }
        Version next = new Version(id("ver_"), asset.id(), sourceObjectId, versions.size() + 1,
                clock.instant(), id("rnd_"), content);
        versions.add(next);
        return next;
    }

    public synchronized List<Version> versions(String actor, String assetId) {
        return List.copyOf(authorizedAsset(actor, assetId).versions());
    }

    public synchronized PlaybackPlan issue(String actor, String assetId, PlaybackRequest request, String key) {
        Asset asset = authorizedAsset(actor, assetId);
        Version version = asset.versions().stream().filter(v -> v.id().equals(request.versionId())).findFirst()
                .orElseThrow(() -> new Rejected(Reason.NOT_FOUND));
        if (!version.equals(asset.versions().get(asset.versions().size() - 1))
                || !request.protocols().contains("RANGE") || !request.codecs().contains("H264")) {
            throw new Rejected(Reason.UNSUPPORTED);
        }
        Command command = new Command(actor, assetId, key);
        Issued previous = issuedByCommand.get(command);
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
            return plan(previous);
        }
        if (grants.size() >= MAX_GRANTS) {
            throw new Rejected(Reason.CAPACITY);
        }
        String grantId = id("grt_");
        Issued issued = new Issued(grantId, command, clock.instant().plus(grantLifetime), version, request, false);
        grants.put(grantId, issued);
        issuedByCommand.put(command, issued);
        return plan(issued);
    }

    public synchronized void revoke(String actor, String grantId) {
        Issued issued = grants.get(grantId);
        if (issued == null) {
            throw new Rejected(Reason.NOT_FOUND);
        }
        if (!issued.command().actor().equals(actor)) {
            throw new Rejected(Reason.DENIED);
        }
        Issued revoked = new Issued(grantId, issued.command(), issued.expiresAt(), issued.version(),
                issued.request(), true);
        grants.put(grantId, revoked);
        issuedByCommand.put(issued.command(), revoked);
    }

    public synchronized Version authorizeRange(String actor, String grantId, String renditionId, String presented) {
        Issued issued = grants.get(grantId);
        if (issued == null || issued.revoked() || !issued.command().actor().equals(actor)
                || !issued.version().renditionId().equals(renditionId) || presented == null
                || !MessageDigest.isEqual(signature(issued).getBytes(StandardCharsets.US_ASCII),
                                           presented.getBytes(StandardCharsets.UTF_8))) {
            throw new Rejected(Reason.DENIED);
        }
        if (!clock.instant().isBefore(issued.expiresAt())) {
            throw new Rejected(Reason.EXPIRED);
        }
        authorizedAsset(actor, issued.version().assetId());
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
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signingKey, "HmacSHA256"));
            return Base64.getUrlEncoder().withoutPadding().encodeToString(
                    mac.doFinal(payload.getBytes(StandardCharsets.US_ASCII)));
        } catch (GeneralSecurityException unavailable) {
            throw new IllegalStateException("Playback signing unavailable", unavailable);
        }
    }

    private Asset authorizedAsset(String actor, String assetId) {
        Asset asset = assets.get(assetId);
        if (asset == null) {
            throw new Rejected(Reason.NOT_FOUND);
        }
        if (!privateAssetAcl.test(actor, asset.owner())) {
            throw new Rejected(Reason.DENIED);
        }
        return asset;
    }

    private static String id(String prefix) {
        return prefix + UUID.randomUUID().toString().replace("-", "");
    }

    private record Asset(String id, String owner, List<Version> versions) {
        Asset(String id, String owner) {
            this(id, owner, new ArrayList<>());
        }
    }

    private record Command(String actor, String assetId, String key) {
    }

    private record Issued(String id, Command command, Instant expiresAt, Version version,
                          PlaybackRequest request, boolean revoked) {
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
