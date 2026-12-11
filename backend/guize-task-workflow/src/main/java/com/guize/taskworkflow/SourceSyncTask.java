package com.guize.taskworkflow;

import java.util.UUID;

/** Local source task state. The input is absent until an earlier version exists. */
public final class SourceSyncTask {
    private final String id = "tsk_" + UUID.randomUUID();
    private final String ownerId;
    private final String inputVersionId;
    private Snapshot snapshot;

    public SourceSyncTask(String ownerId, String inputVersionId) {
        this.ownerId = ownerId;
        this.inputVersionId = inputVersionId;
        snapshot = new Snapshot(id, ownerId, inputVersionId, Status.QUEUED, 0, 1);
    }

    public String id() {
        return id;
    }

    public synchronized void start() {
        advance(Status.QUEUED, Status.RUNNING, 0);
    }

    public synchronized void finish(boolean succeeded) {
        advance(Status.RUNNING, succeeded ? Status.SUCCEEDED : Status.FAILED, succeeded ? 100 : 0);
    }

    public synchronized Snapshot snapshot() {
        return snapshot;
    }

    private void advance(Status expected, Status next, int progress) {
        if (snapshot.status() != expected) {
            throw new IllegalStateException("Invalid source sync task transition");
        }
        snapshot = new Snapshot(id, ownerId, inputVersionId, next, progress, snapshot.revision() + 1);
    }

    public enum Status {
        QUEUED, RUNNING, SUCCEEDED, FAILED
    }

    public record Snapshot(String id, String ownerId, String inputVersionId,
                           Status status, int progress, int revision) {
    }
}
