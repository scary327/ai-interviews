package tech.aiinterviews.core.auth;

import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;
import tech.aiinterviews.core.auth.dto.LoginRequest;
import tech.aiinterviews.core.auth.dto.RegisterRequest;
import tech.aiinterviews.core.auth.jwt.JwtService;
import tech.aiinterviews.core.auth.refresh.InvalidRefreshTokenException;
import tech.aiinterviews.core.auth.refresh.RefreshTokenService;
import tech.aiinterviews.core.user.User;
import tech.aiinterviews.core.user.UserRepository;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Locale;

@Service
public class AuthService {

    private static final int BCRYPT_MAX_BYTES = 72;
    private static final String CONSENT_VERSION = "2026-12-19";

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;
    private final JwtService jwtService;
    private final RefreshTokenService refreshTokenService;

    public AuthService(UserRepository userRepository, PasswordEncoder passwordEncoder,
                       JwtService jwtService, RefreshTokenService refreshTokenService) {
        this.userRepository = userRepository;
        this.passwordEncoder = passwordEncoder;
        this.jwtService = jwtService;
        this.refreshTokenService = refreshTokenService;
    }

    @Transactional
    public AuthResult register(RegisterRequest request) {
        String email = normalize(request.email());
        if (userRepository.existsByEmail(email)) {
            throw new EmailAlreadyUsedException();
        }
        if (request.password().getBytes(StandardCharsets.UTF_8).length > BCRYPT_MAX_BYTES) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Пароль слишком длинный");
        }
        String passwordHash = passwordEncoder.encode(request.password());
        User user = userRepository.save(
                new User(email, passwordHash, request.name(), Instant.now(), CONSENT_VERSION));
        return issueTokens(user);
    }

    @Transactional
    public AuthResult login(LoginRequest request) {
        User user = userRepository.findByEmail(normalize(request.email()))
                .filter(found -> passwordEncoder.matches(request.password(), found.getPassword()))
                .orElseThrow(InvalidCredentialsException::new);
        return issueTokens(user);
    }

    @Transactional
    public AuthResult refresh(String refreshToken) {
        RefreshTokenService.Rotation rotation = refreshTokenService.rotate(refreshToken);
        User user = userRepository.findById(rotation.userId())
                .orElseThrow(InvalidRefreshTokenException::new);
        return new AuthResult(jwtService.issueAccessToken(user), rotation.token());
    }

    public void logout(String refreshToken) {
        refreshTokenService.revoke(refreshToken);
    }

    private AuthResult issueTokens(User user) {
        return new AuthResult(jwtService.issueAccessToken(user), refreshTokenService.issue(user.getId()));
    }

    private static String normalize(String email) {
        return email.trim().toLowerCase(Locale.ROOT);
    }
}