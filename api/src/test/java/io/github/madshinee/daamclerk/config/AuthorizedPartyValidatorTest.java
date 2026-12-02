package io.github.madshinee.daamclerk.config;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;

import java.time.Instant;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

class AuthorizedPartyValidatorTest {

    private final AuthorizedPartyValidator validator =
            new AuthorizedPartyValidator(List.of("http://localhost:3000"));

    @Test
    void acceptsAllowedOrigin() {
        assertThat(validator.validate(jwt("http://localhost:3000")).hasErrors()).isFalse();
    }

    @Test
    void rejectsOtherOrigin() {
        assertThat(validator.validate(jwt("https://evil.example")).hasErrors()).isTrue();
    }

    @Test
    void acceptsTokenWithoutAzp() {
        assertThat(validator.validate(jwt(null)).hasErrors()).isFalse();
    }

    @Test
    void strictMode_rejectsTokenWithoutAzp() {
        AuthorizedPartyValidator strict = new AuthorizedPartyValidator(List.of("http://localhost:3000"), true);
        assertThat(strict.validate(jwt(null)).hasErrors()).isTrue();
        assertThat(strict.validate(jwt("http://localhost:3000")).hasErrors()).isFalse();
    }

    private Jwt jwt(String azp) {
        Jwt.Builder builder = Jwt.withTokenValue("token")
                .header("alg", "RS256")
                .subject("user_123")
                .issuedAt(Instant.now())
                .expiresAt(Instant.now().plusSeconds(60));
        if (azp != null) {
            builder.claim("azp", azp);
        }
        return builder.build();
    }
}
