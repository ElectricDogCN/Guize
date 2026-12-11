package com.guize.sourcemanagement;

import com.guize.assetcatalog.LocalAssetCatalog;
import com.guize.assetcatalog.M1Response;
import com.guize.assetcatalog.LocalAssetCatalog.Content;
import com.guize.assetcatalog.LocalAssetCatalog.Version;
import com.guize.identityaccess.LocalPlaybackIdentity;
import com.guize.taskworkflow.SourceSyncTask;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import static com.guize.assetcatalog.M1Response.actor;
import static com.guize.assetcatalog.M1Response.key;
import static com.guize.assetcatalog.M1Response.resourceId;

@RestController
final class M1Resources {
    private static final String NO_INPUT_VERSION = "ver_00000000000000000000000000000000";
    private static final String AUTHORIZATION = HttpHeaders.AUTHORIZATION;
    private static final String IDEMPOTENCY = "Idempotency-Key";
    private static final Pattern BYTE_RANGE = Pattern.compile("bytes=([0-9]{0,19})-([0-9]{0,19})");

    private final LocalPlaybackIdentity identity;
    private final LocalSourceSync sources;
    private final LocalAssetCatalog assets;
    private final WebDavBridge dav;

    M1Resources(LocalPlaybackIdentity identity, LocalSourceSync sources, LocalAssetCatalog assets, WebDavBridge dav) {
        this.identity = identity;
        this.sources = sources;
        this.assets = assets;
        this.dav = dav;
    }

    @PostMapping("/api/v1/data-sources")
    ResponseEntity<?> register(@RequestHeader(value = AUTHORIZATION, required = false) String auth,
                               @RequestHeader(value = "X-Step-Up-Proof", required = false) String proof,
                               @RequestHeader(value = IDEMPOTENCY, required = false) String key,
                               @RequestBody LocalSourceSync.Draft draft) {
        String actor = actor(identity, auth);
        if (!identity.canRegister(actor)) {
            throw new M1Response.Failure(403, "ACCESS_DENIED");
        }
        if (!identity.hasStepUp(actor, proof)) {
            throw new M1Response.Failure(403, "AUTH_STEP_UP_REQUIRED");
        }
        if (draft.name() == null || draft.name().isBlank() || draft.name().length() > 256
                || draft.kind() == null || draft.visibility() == null || draft.endpoint() == null
                || draft.endpoint().isEmpty() || draft.endpoint().length() > 2048 || draft.root() == null
                || draft.root().isEmpty() || draft.root().length() > 2048
                || draft.credentialReference() == null
                || !draft.credentialReference().matches("secretref_[A-Za-z0-9_-]{1,64}")) {
            throw M1Response.invalid();
        }
        LocalSourceSync.Source registered = sources.register(actor, key(key), draft);
        return M1Response.ok(201, Map.of("id", registered.id(), "name", registered.name(), "kind", "WEBDAV",
                "visibility", "PRIVATE", "ownerId", registered.owner(), "status", "ACTIVE", "revision", 1));
    }

    @PostMapping("/api/v1/data-sources/{sourceId}:sync")
    ResponseEntity<?> sync(@RequestHeader(value = AUTHORIZATION, required = false) String auth,
                           @RequestHeader(value = IDEMPOTENCY, required = false) String key,
                           @PathVariable String sourceId, @RequestBody SyncRequest request) {
        String actor = actor(identity, auth);
        if ((!"INCREMENTAL".equals(request.mode()) && !"RECONCILE".equals(request.mode())) || request.cursor() != null) {
            throw M1Response.invalid();
        }
        SourceSyncTask task = sources.enqueue(actor, resourceId(sourceId), key(key), request.mode());
        return M1Response.ok(202, Map.of("taskId", task.id(), "status", "QUEUED",
                "statusUrl", "/api/v1/tasks/" + task.id()));
    }

    @GetMapping("/api/v1/tasks/{taskId}")
    ResponseEntity<?> task(@RequestHeader(value = AUTHORIZATION, required = false) String auth,
                           @PathVariable String taskId) {
        SourceSyncTask.Snapshot task = sources.status(actor(identity, auth), resourceId(taskId));
        String trace = M1Response.trace();
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("id", task.id());
        data.put("type", "source.sync.v1");
        data.put("ownerId", task.ownerId());
        data.put("status", task.status());
        data.put("priority", 4);
        data.put("progress", task.progress());
        data.put("inputVersionId", task.inputVersionId() == null ? NO_INPUT_VERSION : task.inputVersionId());
        data.put("revision", task.revision());
        data.put("traceId", trace);
        if (task.status() == SourceSyncTask.Status.FAILED) {
            data.put("failure", Map.of("code", task.failure().name(),
                    "retryable", task.failure() == SourceSyncTask.Failure.SOURCE_UNAVAILABLE,
                    "attempts", task.attempts(), "details", Map.of()));
        }
        return M1Response.ok(200, data, trace);
    }

    @GetMapping("/api/v1/data-sources/{sourceId}/objects")
    ResponseEntity<?> objects(@RequestHeader(value = AUTHORIZATION, required = false) String auth,
                              @PathVariable String sourceId, @RequestParam(required = false) String cursor,
                              @RequestParam(defaultValue = "25") int limit) {
        Version version = sources.latest(actor(identity, auth), resourceId(sourceId));
        validateLimit(limit);
        if (cursor != null) {
            throw M1Response.invalid();
        }
        if (version == null) {
            return M1Response.ok(200, new Page(List.of(), null));
        }
        Content current = version.content();
        return M1Response.ok(200, new Page(List.of(Map.of("id", version.sourceObjectId(),
                "assetId", version.assetId(), "dataSourceId", current.sourceId(), "providerObjectId", version.sourceObjectId(),
                "displayPath", current.locator(), "sizeBytes", current.length(), "etag", current.etag(),
                "availability", "AVAILABLE", "revision", version.number())), null));
    }

    @GetMapping("/api/v1/assets/{assetId}/versions")
    ResponseEntity<?> versions(@RequestHeader(value = AUTHORIZATION, required = false) String auth,
                               @PathVariable String assetId, @RequestParam(required = false) String cursor,
                               @RequestParam(defaultValue = "25") int limit) {
        List<Version> available = assets.versions(actor(identity, auth), resourceId(assetId));
        validateLimit(limit);
        int start = 0;
        if (cursor != null) {
            while (start < available.size() && !available.get(start).id().equals(cursor)) {
                start++;
            }
            if (start == available.size()) {
                throw M1Response.invalid();
            }
            start++;
        }
        int end = Math.min(start + limit, available.size());
        List<AssetVersionData> page = available.subList(start, end).stream().map(AssetVersionData::from).toList();
        return M1Response.ok(200, new Page(page, end < available.size() ? available.get(end - 1).id() : null));
    }

    @PostMapping("/api/v1/playback-grants/{grantId}:revoke")
    ResponseEntity<?> revoke(@RequestHeader(value = AUTHORIZATION, required = false) String auth,
                             @RequestHeader(value = IDEMPOTENCY, required = false) String key,
                             @PathVariable String grantId) {
        String actor = actor(identity, auth);
        key(key);
        assets.revoke(actor, resourceId(grantId));
        return M1Response.ok(200, Map.of("resourceId", grantId, "revision", 2));
    }

    @GetMapping("/media/v1/{grantId}/{renditionId}")
    ResponseEntity<?> range(@RequestHeader(value = AUTHORIZATION, required = false) String auth,
                            @RequestHeader(value = "X-Playback-Grant", required = false) String presented,
                            @RequestHeader(value = HttpHeaders.RANGE, required = false) String range,
                            @RequestHeader(value = HttpHeaders.IF_RANGE, required = false) String ifRange,
                            @PathVariable String grantId, @PathVariable String renditionId) {
        String actor = identity.identify(auth);
        Version version = assets.authorizeRange(actor, grantId, renditionId, presented);
        Content content = version.content();
        sources.authorizeVersionSource(actor, content);
        HttpHeaders headers = M1Response.headers(M1Response.trace());
        headers.set(HttpHeaders.ACCEPT_RANGES, "bytes");
        headers.setETag(content.etag());
        if (ifRange != null && !content.etag().equals(ifRange)) {
            return ResponseEntity.status(412).headers(headers).build();
        }
        ByteRange requested = ByteRange.parse(range, content.length());
        if (requested == null) {
            headers.set(HttpHeaders.CONTENT_RANGE, "bytes */" + content.length());
            return ResponseEntity.status(416).headers(headers).build();
        }
        byte[] bytes = dav.read(content.locator(), content.length(), content.etag(), requested.start(), requested.end());
        assets.authorizeRange(actor, grantId, renditionId, presented);
        headers.setContentType(MediaType.valueOf("video/mp4"));
        headers.setContentLength(bytes.length);
        headers.set(HttpHeaders.CONTENT_RANGE,
                "bytes " + requested.start() + "-" + requested.end() + "/" + content.length());
        return ResponseEntity.status(206).headers(headers).body(bytes);
    }

    private static void validateLimit(int limit) {
        if (limit < 1 || limit > 100) {
            throw M1Response.invalid();
        }
    }

    record SyncRequest(String mode, String cursor) {
    }

    record Page(List<?> items, String nextCursor) {
    }

    record AssetVersionData(String id, String assetId, int versionNumber, String originSourceObjectId,
                            long contentLength, String hashStatus, String mimeType, Instant createdAt) {
        static AssetVersionData from(Version version) {
            return new AssetVersionData(version.id(), version.assetId(), version.number(), version.sourceObjectId(),
                    version.content().length(), "SAMPLE", "video/mp4", version.createdAt());
        }
    }

    record ByteRange(long start, long end) {
        static ByteRange parse(String header, long size) {
            if (header == null) {
                return null;
            }
            Matcher matcher = BYTE_RANGE.matcher(header);
            if (!matcher.matches()) {
                return null;
            }
            try {
                if (matcher.group(1).isEmpty()) {
                    long suffix = Long.parseLong(matcher.group(2));
                    return suffix > 0 && Math.min(suffix, size) <= WebDavBridge.RANGE_LIMIT
                            ? new ByteRange(Math.max(0, size - suffix), size - 1) : null;
                }
                long start = Long.parseLong(matcher.group(1));
                long end = matcher.group(2).isEmpty() ? size - 1
                        : Math.min(Long.parseLong(matcher.group(2)), size - 1);
                return start <= end && end - start < WebDavBridge.RANGE_LIMIT ? new ByteRange(start, end) : null;
            } catch (NumberFormatException outOfRange) {
                return null;
            }
        }
    }
}
