package io.github.madshinee.daamclerk.config;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

import org.springframework.core.convert.converter.Converter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;

/**
 * Extracts roles from a Clerk session token.
 *
 * <p>Clerk has no "realm roles" like Keycloak. Roles are stored in the user's
 * {@code publicMetadata} (e.g. {@code {"roles": ["user", "admin"]}}) and copied into the
 * session token through a custom claim configured in the Clerk dashboard
 * (Configure &rarr; Sessions &rarr; Customize session token):</p>
 *
 * <pre>{ "roles": "{{user.public_metadata.roles}}" }</pre>
 *
 * <p>Roles are mapped to {@code ROLE_<role>}, so {@code hasRole("user")} works as usual.</p>
 */
public class ClerkJwtRolesConverter implements Converter<Jwt, Collection<GrantedAuthority>> {

  public static final String PREFIX_ROLE = "ROLE_";

  private static final String CLAIM_ROLES = "roles";

  @Override
  public Collection<GrantedAuthority> convert(Jwt jwt) {
    Collection<GrantedAuthority> authorities = new ArrayList<>();
    Object claim = jwt.getClaims().get(CLAIM_ROLES);

    // Accept a list (["user","admin"]) or a single string ("user"); ignore anything else so a
    // malformed claim yields no authorities (clean 403) instead of an exception (500).
    List<?> roles;
    if (claim instanceof Collection<?> collection) {
      roles = new ArrayList<>(collection);
    } else if (claim instanceof String single) {
      roles = List.of(single);
    } else {
      return authorities;
    }

    for (Object role : roles) {
      if (role instanceof String name && !name.isBlank()) {
        authorities.add(new SimpleGrantedAuthority(PREFIX_ROLE + name.trim()));
      }
    }
    return authorities;
  }
}
