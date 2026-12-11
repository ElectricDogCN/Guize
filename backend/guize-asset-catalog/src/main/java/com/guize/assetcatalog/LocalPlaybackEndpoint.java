package com.guize.assetcatalog;

import com.guize.assetcatalog.LocalAssetCatalog.PlaybackRequest;
import com.guize.identityaccess.LocalPlaybackIdentity;
import java.util.List;
import java.util.Set;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
public final class LocalPlaybackEndpoint {
    private static final String AUTHORIZATION = HttpHeaders.AUTHORIZATION;
    private static final String IDEMPOTENCY = "Idempotency-Key";
    private static final Set<String> CODECS = Set.of("AV1", "H264", "H265", "VP9", "AAC", "OPUS");
    private static final Set<String> PROTOCOLS = Set.of("RANGE", "HLS", "DASH");

    private final LocalPlaybackIdentity identity;
    private final LocalAssetCatalog assets;

    public LocalPlaybackEndpoint(LocalPlaybackIdentity identity, LocalAssetCatalog assets) {
        this.identity = identity;
        this.assets = assets;
    }

    @PostMapping("/api/v1/assets/{assetId}/playback-plans")
    ResponseEntity<?> plan(@RequestHeader(value = AUTHORIZATION, required = false) String auth,
                           @RequestHeader(value = IDEMPOTENCY, required = false) String key,
                           @PathVariable String assetId, @RequestBody PlanRequest request) {
        String actor = M1Response.actor(identity, auth);
        if (!validChoices(request.supportedCodecs(), CODECS) || !validChoices(request.protocols(), PROTOCOLS)
                || request.allowTemporaryTranscode() == null) {
            throw M1Response.invalid();
        }
        return M1Response.ok(201, assets.issue(actor, M1Response.resourceId(assetId),
                new PlaybackRequest(M1Response.resourceId(request.assetVersionId()), request.supportedCodecs(),
                        request.protocols(), request.allowTemporaryTranscode()), M1Response.key(key)));
    }

    private static boolean validChoices(List<String> values, Set<String> allowed) {
        return values != null && values.size() <= allowed.size()
                && values.stream().allMatch(value -> value != null && allowed.contains(value));
    }

    record PlanRequest(String assetVersionId, List<String> supportedCodecs, List<String> protocols,
                       Boolean allowTemporaryTranscode) {
    }
}
