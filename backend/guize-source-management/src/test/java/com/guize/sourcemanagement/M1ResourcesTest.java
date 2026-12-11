package com.guize.sourcemanagement;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class M1ResourcesTest {
    @Test
    void singleRangesAreClampedAndInvalidOrOversizedRangesFailClosed() {
        assertThat(M1Resources.ByteRange.parse("bytes=2-50", 8))
                .isEqualTo(new M1Resources.ByteRange(2, 7));
        assertThat(M1Resources.ByteRange.parse("bytes=-3", 8))
                .isEqualTo(new M1Resources.ByteRange(5, 7));
        assertThat(M1Resources.ByteRange.parse("bytes=8-", 8)).isNull();
        assertThat(M1Resources.ByteRange.parse("bytes=0-1,4-5", 8)).isNull();
        assertThat(M1Resources.ByteRange.parse("bytes=0-", WebDavBridge.RANGE_LIMIT + 1L)).isNull();
        assertThat(M1Resources.ByteRange.parse("bytes=9999999999999999999-", 8)).isNull();
    }
}
