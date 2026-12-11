package com.guize.identityaccess;

import java.util.UUID;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class LocalPlaybackIdentityTest {
    @Test
    void authenticationAndStepUpAreBoundToDifferentValuesAndTheOwner() {
        String owner = UUID.randomUUID().toString();
        String viewer = UUID.randomUUID().toString();
        String proof = "proof_" + UUID.randomUUID();
        LocalPlaybackIdentity identity = new LocalPlaybackIdentity(owner, viewer, proof);

        assertThat(identity.identify("Bearer " + owner)).isEqualTo(LocalPlaybackIdentity.OWNER);
        assertThat(identity.identify("Bearer " + proof)).isNull();
        assertThat(identity.identify("Bearer " + viewer)).isEqualTo(LocalPlaybackIdentity.VIEWER);
        assertThat(identity.hasStepUp(LocalPlaybackIdentity.OWNER, owner)).isFalse();
        assertThat(identity.hasStepUp(LocalPlaybackIdentity.VIEWER, proof)).isFalse();
        assertThat(identity.hasStepUp(LocalPlaybackIdentity.OWNER, proof)).isTrue();
        assertThat(identity.canAccessPrivateAsset(LocalPlaybackIdentity.VIEWER, LocalPlaybackIdentity.OWNER)).isFalse();
    }
}
