package com.zenika.bzhcamp.keycloak.config;

import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;

/**
 * Checks the {@code azp} (authorized party) claim of a Clerk session token.
 *
 * <p>This replaces the Keycloak {@code AudienceValidator}. Clerk session tokens carry no
 * {@code aud} claim; instead {@code azp} holds the origin of the frontend that requested the
 * token (e.g. {@code http://localhost:3000}). Clerk recommends checking it against an allow-list
 * so a token obtained by another site using the same Clerk instance cannot be replayed here.</p>
 *
 * <p>Tokens without {@code azp} are accepted (Clerk omits it for some server-side tokens).</p>
 */
public class AuthorizedPartyValidator implements OAuth2TokenValidator<Jwt> {

    private final Collection<String> authorizedParties;

    public AuthorizedPartyValidator(Collection<String> authorizedParties) {
        this.authorizedParties = authorizedParties;
    }

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        String azp = jwt.getClaimAsString("azp");
        if (azp == null || authorizedParties.contains(azp)) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(new OAuth2Error(
                "invalid_token",
                "The token's authorized party (azp=" + azp + ") is not allowed",
                null));
    }
}
