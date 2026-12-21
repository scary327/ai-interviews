package tech.aiinterviews.core.interview;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import tech.aiinterviews.core.resume.ResumeAnonymizer;
import tech.aiinterviews.core.user.UserRepository;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class InterviewServiceTest {

    private final InterviewRepository interviewRepository = mock(InterviewRepository.class);
    private final InterviewResultRepository resultRepository = mock(InterviewResultRepository.class);
    private final UserRepository userRepository = mock(UserRepository.class);
    private final ResumeAnonymizer anonymizer = mock(ResumeAnonymizer.class);

    private final InterviewService service =
            new InterviewService(interviewRepository, resultRepository, userRepository, anonymizer);

    @Test
    void deleteResumeClearsTextOfOwnInterview() {
        UUID userId = UUID.randomUUID();
        UUID id = UUID.randomUUID();
        Interview interview = interviewWithResume();
        when(interviewRepository.findByIdAndUserId(id, userId)).thenReturn(Optional.of(interview));

        service.deleteResume(userId, id);

        assertThat(interview.getResumeText()).isNull();
    }

    @Test
    void deleteResumeOfForeignInterviewIsNotFound() {
        UUID userId = UUID.randomUUID();
        UUID id = UUID.randomUUID();
        when(interviewRepository.findByIdAndUserId(id, userId)).thenReturn(Optional.empty());

        assertThatThrownBy(() -> service.deleteResume(userId, id))
                .isInstanceOfSatisfying(ResponseStatusException.class,
                        e -> assertThat(e.getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND));
    }

    @Test
    void savingResultClearsResume() {
        UUID id = UUID.randomUUID();
        Interview interview = interviewWithResume();
        interview.setStatus(InterviewStatus.IN_PROGRESS);
        when(interviewRepository.findLockedById(id)).thenReturn(Optional.of(interview));
        when(resultRepository.save(any(InterviewResult.class))).thenAnswer(call -> call.getArgument(0));

        service.saveResult(id, resultDto());

        assertThat(interview.getStatus()).isEqualTo(InterviewStatus.FINISHED);
        assertThat(interview.getResumeText()).isNull();
    }

    private static Interview interviewWithResume() {
        return new Interview(null, "Java Backend Developer", InterviewLevel.JUNIOR, List.of(),
                "2 years of Java", "vacancy text");
    }

    private static InterviewResultDto resultDto() {
        List<CriterionScore> criteria = List.of(
                new CriterionScore("technical_knowledge", 70, "ok"),
                new CriterionScore("practical_depth", 70, "ok"),
                new CriterionScore("communication", 70, "ok"),
                new CriterionScore("problem_solving", 70, "ok"));
        return new InterviewResultDto(70, "summary", List.of("a"), List.of("b"), criteria, List.of("c"));
    }
}