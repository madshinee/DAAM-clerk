package io.github.madshinee.daamclerk.config;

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
 * <p>Tokens without {@code azp} (only minted server-side with the Clerk secret key, e.g. by the
 * E2E tests) are accepted unless {@code requireAzp} is true, which is the case in production.</p>
 */
public class AuthorizedPartyValidator implements OAuth2TokenValidator<Jwt> {

    private final Collection<String> authorizedParties;
    private final boolean requireAzp;

    public AuthorizedPartyValidator(Collection<String> authorizedParties) {
        this(authorizedParties, false);
    }

    public AuthorizedPartyValidator(Collection<String> authorizedParties, boolean requireAzp) {
        this.authorizedParties = authorizedParties;
        this.requireAzp = requireAzp;
    }

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        String azp = jwt.getClaimAsString("azp");
        if (azp == null) {
            return requireAzp
                    ? failure("The token has no authorized party (azp), which is required")
                    : OAuth2TokenValidatorResult.success();
        }
        if (authorizedParties.contains(azp)) {
            return OAuth2TokenValidatorResult.success();
        }
        return failure("The token's authorized party (azp=" + azp + ") is not allowed");
    }

    private static OAuth2TokenValidatorResult failure(String message) {
        return OAuth2TokenValidatorResult.failure(new OAuth2Error("invalid_token", message, null));
    }
}
