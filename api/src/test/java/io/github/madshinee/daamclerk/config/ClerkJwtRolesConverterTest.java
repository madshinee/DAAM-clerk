package io.github.madshinee.daamclerk.config;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;

import java.time.Instant;
import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

class ClerkJwtRolesConverterTest {

    private final ClerkJwtRolesConverter converter = new ClerkJwtRolesConverter();

    @Test
    void convert_shouldMapRoleList() {
        assertThat(converter.convert(jwt(Map.of("roles", List.of("admin", "user")))))
                .extracting(GrantedAuthority::getAuthority)
                .containsExactlyInAnyOrder("ROLE_admin", "ROLE_user");
    }

    @Test
    void convert_shouldMapSingleStringRole() {
        assertThat(converter.convert(jwt(Map.of("roles", "user"))))
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly("ROLE_user");
    }

    @Test
    void convert_shouldReturnEmpty_whenNoRolesClaim() {
        assertThat(converter.convert(jwt(Map.of()))).isEmpty();
    }

    @Test
    void convert_shouldIgnoreMalformedClaim() {
        assertThat(converter.convert(jwt(Map.of("roles", Map.of("x", "y"))))).isEmpty();
        assertThat(converter.convert(jwt(Map.of("roles", List.of(42, " ", "user")))))
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly("ROLE_user");
    }

    private Jwt jwt(Map<String, Object> claims) {
        Jwt.Builder builder = Jwt.withTokenValue("token")
                .header("alg", "RS256")
                .subject("user_123")
                .issuedAt(Instant.now())
                .expiresAt(Instant.now().plusSeconds(60));
        claims.forEach(builder::claim);
        return builder.build();
    }
}
