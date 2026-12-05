package tech.aiinterviews.core.progress;

import tech.aiinterviews.core.interview.Interview;
import tech.aiinterviews.core.interview.InterviewLevel;

import java.time.Instant;
import java.util.UUID;

public record ProgressPoint(UUID interviewId, String position, InterviewLevel level, Instant createdAt, int score) {

    public static ProgressPoint from(Interview interview) {
        return new ProgressPoint(
                interview.getId(),
                interview.getPosition(),
                interview.getLevel(),
                interview.getCreatedAt(),
                interview.getResult().getScore());
    }
}