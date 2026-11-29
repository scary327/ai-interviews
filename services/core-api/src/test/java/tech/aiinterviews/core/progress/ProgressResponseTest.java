package tech.aiinterviews.core.progress;

import org.junit.jupiter.api.Test;
import tech.aiinterviews.core.interview.InterviewLevel;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

class ProgressResponseTest {

    @Test
    void emptyHistoryHasNoStatistics() {
        ProgressResponse response = ProgressResponse.of(List.of());

        assertThat(response.points()).isEmpty();
        assertThat(response.averageScore()).isNull();
        assertThat(response.bestScore()).isNull();
        assertThat(response.delta()).isNull();
    }

    @Test
    void singleInterviewHasNoDelta() {
        ProgressResponse response = ProgressResponse.of(List.of(point(70)));

        assertThat(response.averageScore()).isEqualTo(70);
        assertThat(response.bestScore()).isEqualTo(70);
        assertThat(response.delta()).isNull();
    }

    @Test
    void deltaIsLastMinusPrevious() {
        ProgressResponse response = ProgressResponse.of(List.of(point(50), point(60), point(75)));

        assertThat(response.averageScore()).isEqualTo(62);
        assertThat(response.bestScore()).isEqualTo(75);
        assertThat(response.delta()).isEqualTo(15);
    }

    @Test
    void deltaCanBeNegative() {
        ProgressResponse response = ProgressResponse.of(List.of(point(80), point(60)));

        assertThat(response.delta()).isEqualTo(-20);
    }

    private static ProgressPoint point(int score) {
        return new ProgressPoint(UUID.randomUUID(), "Java Backend Developer", InterviewLevel.JUNIOR,
                Instant.now(), score);
    }
}