package io.github.madshinee.daamclerk.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.server.resource.authentication.DelegatingJwtGrantedAuthoritiesConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.ReferrerPolicyHeaderWriter.ReferrerPolicy;
import org.springframework.util.StringUtils;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

import java.util.ArrayList;
import java.util.List;

@Configuration
@EnableWebSecurity
public class SecurityConfig {

	/** Frontend origins: used both for CORS and for the token's "azp" check. */
	private final List<String> frontendOrigins;

	/** Swagger UI / OpenAPI docs: on in dev, off in the "prod" profile. */
	private final boolean apiDocsEnabled;

	public SecurityConfig(
			@Value("${clerk.authorized-parties:}") List<String> authorizedParties,
			@Value("${springdoc.api-docs.enabled:true}") boolean apiDocsEnabled) {
		this.frontendOrigins = authorizedParties.stream().filter(StringUtils::hasText).map(String::trim).toList();
		this.apiDocsEnabled = apiDocsEnabled;
	}

	@Bean
	public SecurityFilterChain clientFilterChain(HttpSecurity http) throws Exception {

		DelegatingJwtGrantedAuthoritiesConverter authoritiesConverter =
				new DelegatingJwtGrantedAuthoritiesConverter(
						new JwtGrantedAuthoritiesConverter(),
						// Clerk specific converter (reads the "roles" claim)
						new ClerkJwtRolesConverter());

		http.cors(Customizer.withDefaults());

		http.authorizeHttpRequests(authorize -> {
			authorize.requestMatchers("/public").permitAll();
			if (apiDocsEnabled) {
				authorize.requestMatchers("/swagger-ui.html", "/swagger-ui/**", "/v3/api-docs/**").permitAll();
			}
			authorize.requestMatchers("/planets").hasAuthority(ClerkJwtRolesConverter.PREFIX_ROLE + "user");
			authorize.anyRequest().authenticated();
		});

		http.oauth2ResourceServer(
				oAuth2ResourceServerConfigurer -> oAuth2ResourceServerConfigurer.jwt(
						jwtConfigurer -> jwtConfigurer.jwtAuthenticationConverter(
								jwt -> new JwtAuthenticationToken(jwt, authoritiesConverter.convert(jwt)))));

		http.sessionManagement((sessionManagement) -> sessionManagement
				.sessionCreationPolicy(SessionCreationPolicy.STATELESS));

		// Spring Security already sends X-Content-Type-Options, X-Frame-Options: DENY, Cache-Control,
		// and HSTS over HTTPS. Added here: no Referer leak and, when Swagger UI is off (prod), a CSP
		// that forbids everything (this API only returns JSON, never HTML or scripts).
		http.headers(headers -> {
			headers.referrerPolicy(referrer -> referrer.policy(ReferrerPolicy.NO_REFERRER));
			if (!apiDocsEnabled) {
				headers.contentSecurityPolicy(csp -> csp.policyDirectives("default-src 'none'; frame-ancestors 'none'"));
			}
		});

		return http.build();
	}

	/**
	 * JWT decoder: signature checked with Clerk's JWKS, RS256 only (explicit, so an "alg=HS256"
	 * or "alg=none" token can never be accepted), plus issuer, exp/nbf and the Clerk "azp" check.
	 */
	@Bean
	public JwtDecoder jwtDecoder(
			@Value("${spring.security.oauth2.resourceserver.jwt.jwk-set-uri}") String jwkSetUri,
			@Value("${spring.security.oauth2.resourceserver.jwt.issuer-uri}") String issuerUri,
			@Value("${clerk.require-azp:true}") boolean requireAzp) {

		NimbusJwtDecoder decoder = NimbusJwtDecoder.withJwkSetUri(jwkSetUri)
				.jwsAlgorithm(SignatureAlgorithm.RS256)
				.build();

		List<OAuth2TokenValidator<Jwt>> validators = new ArrayList<>();
		validators.add(JwtValidators.createDefaultWithIssuer(issuerUri));
		if (!frontendOrigins.isEmpty()) {
			validators.add(new AuthorizedPartyValidator(frontendOrigins, requireAzp));
		}
		decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(validators));
		return decoder;
	}

	@Bean
	public CorsConfigurationSource corsConfigurationSource() {
		CorsConfiguration config = new CorsConfiguration();
		config.setAllowedOrigins(frontendOrigins);
		// Least privilege: the API only exposes GET endpoints.
		config.setAllowedMethods(List.of("GET", "OPTIONS"));
		config.setAllowedHeaders(List.of("Authorization"));
		UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
		source.registerCorsConfiguration("/**", config);
		return source;
	}
}
