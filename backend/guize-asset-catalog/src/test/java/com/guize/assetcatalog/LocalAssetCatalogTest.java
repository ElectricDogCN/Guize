package com.guize.assetcatalog;

import com.guize.assetcatalog.LocalAssetCatalog.Content;
import com.guize.assetcatalog.LocalAssetCatalog.PlaybackRequest;
import com.guize.assetcatalog.LocalAssetCatalog.Reason;
import com.guize.assetcatalog.LocalAssetCatalog.Rejected;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatExceptionOfType;

class LocalAssetCatalogTest {
    @Test
    void versionReplayAndGrantLifecycleUseCurrentPrivateAcl() {
        AtomicBoolean acl = new AtomicBoolean(true);
        Clock clock = Clock.fixed(Instant.parse("2026-12-11T00:00:00Z"), ZoneOffset.UTC);
        LocalAssetCatalog catalog = new LocalAssetCatalog(clock, Duration.ofMinutes(2),
                (actor, owner) -> acl.get() && owner.equals(actor));
        Content content = new Content("src_m1", "media/sample.mp4", 20, "\"v1\"", "sample");
        var version = catalog.observe("sob_m1", "usr_owner", content);
        assertThat(catalog.observe("sob_m1", "usr_owner", content)).isEqualTo(version);

        var request = new PlaybackRequest(version.id(), List.of("H264"), List.of("RANGE"), false);
        assertThatExceptionOfType(Rejected.class).isThrownBy(() -> catalog.issue("usr_other",
                version.assetId(), request, "request1")).matches(error -> error.reason() == Reason.DENIED);
        var plan = catalog.issue("usr_owner", version.assetId(), request, "request1");
        assertThat(plan.expiresAt()).isEqualTo(clock.instant().plusSeconds(120));
        assertThat(catalog.issue("usr_owner", version.assetId(), request, "request1")).isEqualTo(plan);
        assertThat(catalog.authorizeRange("usr_owner", plan.grantId(), plan.renditionId(), plan.grant()))
                .isEqualTo(version);

        acl.set(false);
        assertThatExceptionOfType(Rejected.class).isThrownBy(() ->
                catalog.authorizeRange("usr_owner", plan.grantId(), plan.renditionId(), plan.grant()))
                .matches(error -> error.reason() == Reason.DENIED);
        acl.set(true);

        assertThat(catalog.observe("sob_m1", "usr_owner",
                new Content("src_m1", content.locator(), 20, "\"v2\"", "sample")).number()).isEqualTo(2);
        assertThatExceptionOfType(Rejected.class)
                .isThrownBy(() -> catalog.issue("usr_owner", version.assetId(), request, "request2"))
                .matches(error -> error.reason() == Reason.UNSUPPORTED);
        catalog.revoke("usr_owner", plan.grantId());
        assertThatExceptionOfType(Rejected.class).isThrownBy(() ->
                catalog.authorizeRange("usr_owner", plan.grantId(), plan.renditionId(), plan.grant()))
                .matches(error -> error.reason() == Reason.DENIED);
    }
}
