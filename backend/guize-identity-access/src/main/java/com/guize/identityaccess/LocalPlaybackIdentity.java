package com.guize.identityaccess;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

/** Identifies the two provisioned actors of an isolated M1 instance. */
public final class LocalPlaybackIdentity {
    public static final String OWNER = "usr_m1_owner";
    public static final String VIEWER = "usr_m1_viewer";

    private final String ownerSession;
    private final String viewerSession;
    private final String ownerProof;

    public LocalPlaybackIdentity(String ownerSession, String viewerSession, String ownerProof) {
        if (!sessionShape(ownerSession) || !sessionShape(viewerSession)
                || ownerSession.equals(viewerSession)
                || ownerProof == null || !ownerProof.matches("proof_[A-Za-z0-9_-]{32,64}")
                || ownerProof.equals(ownerSession) || ownerProof.equals(viewerSession)) {
            throw new IllegalArgumentException("Independent local session and step-up values required");
        }
        this.ownerSession = ownerSession;
        this.viewerSession = viewerSession;
        this.ownerProof = ownerProof;
    }

    public String identify(String authorization) {
        if (authorization == null || !authorization.startsWith("Bearer ")) {
            return null;
        }
        String candidate = authorization.substring(7);
        if (equal(ownerSession, candidate)) {
            return OWNER;
        }
        return equal(viewerSession, candidate) ? VIEWER : null;
    }

    public boolean canRegister(String actor) {
        return OWNER.equals(actor);
    }

    public boolean hasStepUp(String actor, String proof) {
        return OWNER.equals(actor) && equal(ownerProof, proof);
    }

    public boolean canAccessPrivateAsset(String actor, String owner) {
        return actor != null && actor.equals(owner);
    }

    private static boolean sessionShape(String value) {
        return value != null && value.matches("[A-Za-z0-9_-]{32,128}");
    }

    private static boolean equal(String expected, String candidate) {
        return candidate != null && MessageDigest.isEqual(expected.getBytes(StandardCharsets.US_ASCII),
                candidate.getBytes(StandardCharsets.UTF_8));
    }
}
