package tech.aiinterviews.core.auth;

import tech.aiinterviews.core.auth.dto.TokenResponse;

public record AuthResult(TokenResponse tokens, String refreshToken) {
}