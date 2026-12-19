package tech.aiinterviews.core.user;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import tech.aiinterviews.core.internal.AiServiceClient;
import tech.aiinterviews.core.interview.InterviewRepository;

import java.util.List;
import java.util.UUID;

@Service
public class UserService {

    private final UserRepository userRepository;
    private final InterviewRepository interviewRepository;
    private final AiServiceClient aiServiceClient;

    public UserService(UserRepository userRepository, InterviewRepository interviewRepository,
                       AiServiceClient aiServiceClient) {
        this.userRepository = userRepository;
        this.interviewRepository = interviewRepository;
        this.aiServiceClient = aiServiceClient;
    }

    public User getById(UUID id) {
        return userRepository.findById(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Пользователь не найден"));
    }

    public void delete(UUID id) {
        List<UUID> interviewIds = interviewRepository.findIdsByUserId(id);
        if (!interviewIds.isEmpty()) {
            aiServiceClient.deleteInterviews(interviewIds);
        }
        userRepository.deleteUserById(id);
    }
}
