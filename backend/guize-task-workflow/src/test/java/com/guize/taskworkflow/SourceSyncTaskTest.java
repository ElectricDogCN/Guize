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
        assertThatIllegalStateException().isThrownBy(() -> task.finish(true));
        task.start();
        task.finish(false);
        assertThat(task.snapshot().status()).isEqualTo(SourceSyncTask.Status.FAILED);
        assertThat(task.snapshot().revision()).isEqualTo(3);
        assertThat(task.snapshot().inputVersionId()).isNull();
        assertThatIllegalStateException().isThrownBy(() -> task.finish(true));
    }
}
