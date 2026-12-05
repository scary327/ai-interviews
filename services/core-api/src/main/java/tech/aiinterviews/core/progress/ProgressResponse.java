package tech.aiinterviews.core.progress;

import java.util.IntSummaryStatistics;
import java.util.List;

public record ProgressResponse(List<ProgressPoint> points, Integer averageScore, Integer bestScore, Integer delta) {

    public static ProgressResponse of(List<ProgressPoint> points) {
        if (points.isEmpty()) {
            return new ProgressResponse(points, null, null, null);
        }
        IntSummaryStatistics stats = points.stream().mapToInt(ProgressPoint::score).summaryStatistics();
        Integer delta = null;
        if (points.size() >= 2) {
            delta = points.get(points.size() - 1).score() - points.get(points.size() - 2).score();
        }
        return new ProgressResponse(points, (int) Math.round(stats.getAverage()), stats.getMax(), delta);
    }
}