package tech.aiinterviews.core.progress;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.aiinterviews.core.interview.Interview;
import tech.aiinterviews.core.interview.InterviewRepository;

import java.util.Comparator;
import java.util.List;
import java.util.UUID;

@Service
public class ProgressService {

    private final InterviewRepository interviewRepository;

    public ProgressService(InterviewRepository interviewRepository) {
        this.interviewRepository = interviewRepository;
    }

    @Transactional(readOnly = true)
    public ProgressResponse getProgress(UUID userId) {
        List<ProgressPoint> points = interviewRepository.findAllByUserIdOrderByCreatedAtDesc(userId).stream()
                .filter(interview -> interview.getResult() != null)
                .sorted(Comparator.comparing(Interview::getCreatedAt))
                .map(ProgressPoint::from)
                .toList();
        return ProgressResponse.of(points);
    }
}