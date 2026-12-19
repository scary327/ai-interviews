package tech.aiinterviews.core.internal;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.server.ResponseStatusException;

import java.net.http.HttpClient;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@Component
public class AiServiceClient {

	private static final Logger log = LoggerFactory.getLogger(AiServiceClient.class);

	private final RestClient http;

	public AiServiceClient(AiServiceProperties aiService, InternalProperties internal) {
		JdkClientHttpRequestFactory requestFactory = new JdkClientHttpRequestFactory(
				HttpClient.newBuilder()
						.version(HttpClient.Version.HTTP_1_1)
						.connectTimeout(Duration.ofSeconds(2))
						.build());
		requestFactory.setReadTimeout(Duration.ofSeconds(10));
		this.http = RestClient.builder()
				.baseUrl(aiService.url())
				.requestFactory(requestFactory)
				.defaultHeader(InternalTokenFilter.HEADER, internal.apiToken())
				.build();
	}

	public void deleteInterviews(List<UUID> interviewIds) {
		HttpStatusCode status;
		try {
			status = http.post()
					.uri("/internal/interviews/delete")
					.contentType(MediaType.APPLICATION_JSON)
					.body(Map.of("interviewIds", interviewIds))
					.exchange((request, response) -> response.getStatusCode());
		} catch (RestClientException e) {
			log.warn("ai-service POST /internal/interviews/delete failed: {}", e.getClass().getSimpleName());
			throw unavailable();
		}
		if (status.value() == HttpStatus.CONFLICT.value()) {
			throw new ResponseStatusException(HttpStatus.CONFLICT,
					"Дождитесь окончания текущего действия в собеседовании");
		}
		if (status.value() != HttpStatus.NO_CONTENT.value()) {
			log.warn("ai-service POST /internal/interviews/delete responded with {}", status.value());
			throw unavailable();
		}
	}

	private static ResponseStatusException unavailable() {
		return new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,
				"Не удалось удалить данные — попробуйте позже");
	}

}
