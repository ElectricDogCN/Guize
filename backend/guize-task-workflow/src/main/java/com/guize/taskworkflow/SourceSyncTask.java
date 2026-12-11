package com.guize.taskworkflow;

import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

/** Local source task state. The input is absent until an earlier version exists. */
public final class SourceSyncTask {
    private static final int MAX_ATTEMPTS = 100;

    private final String id = "tsk_" + UUID.randomUUID();
    private final String ownerId;
    private final String inputVersionId;
    private final Clock clock;
    private Snapshot snapshot;

    public SourceSyncTask(String ownerId, String inputVersionId) {
        this(ownerId, inputVersionId, Clock.systemUTC());
    }

    SourceSyncTask(String ownerId, String inputVersionId, Clock clock) {
        this.clock = clock;
        this.ownerId = ownerId;
        this.inputVersionId = inputVersionId;
        Instant now = clock.instant();
        snapshot = new Snapshot(id, ownerId, inputVersionId, Status.QUEUED, 0, 1, 0, null, now, now);
    }

    public String id() {
        return id;
    }

    public synchronized void start() {
        advance(Status.QUEUED, Status.RUNNING, 0, snapshot.attempts(), null);
    }

    public synchronized void finish(Failure failure) {
        boolean succeeded = failure == null;
        advance(Status.RUNNING, succeeded ? Status.SUCCEEDED : Status.FAILED, succeeded ? 100 : 0,
                snapshot.attempts() + 1, failure);
    }

    public synchronized boolean canRetry() {
        return snapshot.failure() == Failure.SOURCE_UNAVAILABLE && snapshot.attempts() < MAX_ATTEMPTS;
    }

    public synchronized void retry() {
        if (!canRetry()) {
            throw new IllegalStateException("Source sync task cannot be retried");
        }
        advance(Status.FAILED, Status.QUEUED, 0, snapshot.attempts(), null);
    }

    public synchronized Snapshot snapshot() {
        return snapshot;
    }

    private void advance(Status expected, Status next, int progress, int attempts, Failure failure) {
        if (snapshot.status() != expected) {
            throw new IllegalStateException("Invalid source sync task transition");
        }
        snapshot = new Snapshot(id, ownerId, inputVersionId, next, progress, snapshot.revision() + 1, attempts,
                failure, snapshot.createdAt(), clock.instant());
    }

    public enum Status {
        QUEUED, RUNNING, SUCCEEDED, FAILED
    }

    public enum Failure {
        SOURCE_UNAVAILABLE, INTERNAL_ERROR
    }

    public record Snapshot(String id, String ownerId, String inputVersionId,
                           Status status, int progress, int revision, int attempts, Failure failure,
                           Instant createdAt, Instant updatedAt) {
    }
}
