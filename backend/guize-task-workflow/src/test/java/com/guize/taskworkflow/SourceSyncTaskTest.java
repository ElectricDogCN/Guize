package com.guize.taskworkflow;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatIllegalStateException;

class SourceSyncTaskTest {
    @Test
    void firstSyncKeepsAbsentInputThroughFailureAndCannotAccidentallySucceed() {
        SourceSyncTask task = new SourceSyncTask("usr_owner", null);

        assertThat(task.snapshot().status()).isEqualTo(SourceSyncTask.Status.QUEUED);
        assertThat(task.snapshot().inputVersionId()).isNull();
        assertThatIllegalStateException().isThrownBy(() -> task.finish(null));
        task.start();
        task.finish(SourceSyncTask.Failure.SOURCE_UNAVAILABLE);
        assertThat(task.snapshot().status()).isEqualTo(SourceSyncTask.Status.FAILED);
        assertThat(task.snapshot().revision()).isEqualTo(3);
        assertThat(task.snapshot().inputVersionId()).isNull();
        assertThatIllegalStateException().isThrownBy(() -> task.finish(null));
    }

    @Test
    void retryKeepsTaskAndInputVersionAndCountsCompletedAttempts() {
        SourceSyncTask task = new SourceSyncTask("usr_owner", "ver_input");
        task.start();
        task.finish(SourceSyncTask.Failure.SOURCE_UNAVAILABLE);

        assertThat(task.canRetry()).isTrue();
        task.retry();
        assertThat(task.snapshot().status()).isEqualTo(SourceSyncTask.Status.QUEUED);
        assertThat(task.snapshot().failure()).isNull();
        assertThat(task.snapshot().attempts()).isEqualTo(1);
        task.start();
        task.finish(null);

        assertThat(task.snapshot().status()).isEqualTo(SourceSyncTask.Status.SUCCEEDED);
        assertThat(task.snapshot().id()).isEqualTo(task.id());
        assertThat(task.snapshot().inputVersionId()).isEqualTo("ver_input");
        assertThat(task.snapshot().revision()).isEqualTo(6);
        assertThat(task.snapshot().attempts()).isEqualTo(2);
        assertThatIllegalStateException().isThrownBy(task::retry);
    }

    @Test
    void internalFailureDoesNotRetryOnReplay() {
        SourceSyncTask task = new SourceSyncTask("usr_owner", null);
        task.start();
        task.finish(SourceSyncTask.Failure.INTERNAL_ERROR);
        assertThat(task.canRetry()).isFalse();
        assertThatIllegalStateException().isThrownBy(task::retry);
    }
}
