package tech.aiinterviews.core.auth.refresh;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tech.aiinterviews.core.auth.jwt.JwtProperties;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Base64;
import java.util.HexFormat;
import java.util.UUID;

@Service
public class RefreshTokenService {

    private static final int TOKEN_BYTES = 32;

    private final RefreshTokenRepository repository;
    private final JwtProperties properties;
    private final SecureRandom secureRandom = new SecureRandom();

    public RefreshTokenService(RefreshTokenRepository repository, JwtProperties properties) {
        this.repository = repository;
        this.properties = properties;
    }

    /** Создаёт токен и возвращает его значение. В базе хранится только хеш. */
    @Transactional
    public String issue(UUID userId) {
        byte[] bytes = new byte[TOKEN_BYTES];
        secureRandom.nextBytes(bytes);
        String token = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
        Instant expiresAt = Instant.now().plus(properties.refreshTtl());
        repository.save(new RefreshToken(userId, hash(token), expiresAt));
        return token;
    }

    /** Ротация: старый токен гасится, взамен выдаётся новый. */
    @Transactional
    public Rotation rotate(String token) {
        Instant now = Instant.now();
        RefreshToken stored = repository.findByTokenHash(hash(token))
                .filter(found -> found.isActive(now))
                .orElseThrow(InvalidRefreshTokenException::new);
        stored.revoke(now);
        return new Rotation(stored.getUserId(), issue(stored.getUserId()));
    }

    @Transactional
    public void revoke(String token) {
        Instant now = Instant.now();
        repository.findByTokenHash(hash(token))
                .filter(found -> found.isActive(now))
                .ifPresent(found -> found.revoke(now));
    }

    private static String hash(String token) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            return HexFormat.of().formatHex(digest.digest(token.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    public record Rotation(UUID userId, String token) {
    }
}