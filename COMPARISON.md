# Keycloak (DAAM) vs Clerk: same demo, two identity providers

The Keycloak version lives in `G:\DAAM\demo` (realm `bzhcamp`).
This folder rebuilds the same demo with Clerk:

| Piece | DAAM (Keycloak) | This repo (Clerk) |
|---|---|---|
| Identity provider | Keycloak in Docker + Postgres + SMTP | Clerk (hosted SaaS), nothing to run |
| Frontend | Angular + `keycloak-angular` / Spring MVC + FreeMarker | Next.js 16 + `@clerk/nextjs` (`web/`) |
| API | `service-springboot-rest` (port 8091) | Same service, copied into `api/` (port 8091) |

## What changed in the API

The API's code is the same. Only these files changed:

| File | Change | Why |
|---|---|---|
| `application.yml` | `issuer-uri` / `jwk-set-uri` now point at the Clerk instance (`CLERK_ISSUER`), JWKS at `/.well-known/jwks.json` | Different token issuer |
| `KeycloakJwtRolesConverter` → `ClerkJwtRolesConverter` | Reads a flat `roles` claim instead of `realm_access.roles` / `resource_access.<client>.roles` | Clerk has no realms/clients; roles come from user metadata |
| `AudienceValidator` → `AuthorizedPartyValidator` | Checks `azp` (frontend origin) instead of `aud` | Clerk session tokens have no `aud`; `azp` is Clerk's recommended check |
| `SecurityConfig` | `/planets` now needs `ROLE_user` (was `ROLE_realm_user`); CORS allows `http://localhost:3000` | New role mapping, new frontend port |
| `OpenApiConfig` | Swagger uses a plain bearer token instead of the Keycloak OAuth2 flow | Clerk is not exposed as an OAuth2 auth server for this app |
| `PlanetsServiceController` | Removed `logger.info(request.getHeader("Authorization"))` | It logged full bearer tokens (a security bug in the original) |
| `pom.xml` | Spring Boot 4.2, JaCoCo 0.8.14 | Tests failed on JDK 25 (the original project has the same issue) |
| Java package | `com.zenika.bzhcamp.keycloak` → `io.github.madshinee.daamclerk` (artifact `daam-clerk-api`) | The old name pointed to Keycloak and to the original author's company |

**The key point:** the resource server only trusts *a signed JWT from a known issuer*. Switching identity provider = changing the issuer, the JWKS URL and how roles are read. Signature checking, the filter chain, the controllers and the tests stay the same.

## Side-by-side

| Topic | Keycloak | Clerk |
|---|---|---|
| Hosting | Self-hosted (Docker, Java, DB to run, patch, back up) | SaaS, managed by Clerk |
| Data ownership | Everything in your Postgres | User data on Clerk's servers |
| Offline / air-gapped | Yes | No (needs Internet and a Clerk account) |
| Setup for this demo | Compose file, realm export, clients, roles, SMTP, theme | Create an app in the dashboard, 2 env keys |
| Login UI | Redirect to Keycloak; customise with FreeMarker theme (`themes/bzhcamp`) | Embedded React components (`<SignIn />`, `<UserButton />`); customise with `appearance` prop |
| Login flow | OIDC authorization code (+PKCE) redirect | Clerk's own session (cookie + short-lived session JWT, ~60 s, refreshed by the SDK) |
| Roles | Realm roles, client roles, groups, composite roles, all built in | No built-in RBAC for users: `publicMetadata` + custom session claim; or Organizations with org roles/permissions |
| Token to the API | Access token (`aud`, `realm_access`, `resource_access`) | Session token (`azp`, `sid`, custom claims) or a JWT template |
| Standards | OIDC, OAuth2, SAML, LDAP/AD federation, token exchange | OIDC/OAuth social sign-in, can act as an OAuth/OIDC provider; enterprise SSO (SAML/OIDC) on paid plans |
| Admin | Keycloak admin console (+ REST admin API) | Clerk dashboard (+ Backend API) |
| Email/SMS | Your own SMTP (the `smtp` container) | Sent by Clerk |
| Frontend SDKs | Official JS adapter; community Angular lib | Official Next.js, React, Expo, Astro, Vue, … ; **no official Angular SDK** |
| Cost | Free software; you pay for infra and time | Free tier, then per active user (check clerk.com/pricing) |
| Lock-in | Low (standard protocols, you own the server) | Higher (proprietary session model and SDKs) |

## When to pick which

- **Keycloak:** enterprise/on-premise, data must stay in-house, SAML/LDAP/AD, many apps in different stacks sharing one login, fine-grained RBAC, no per-user cost.
- **Clerk:** a JS/TS product (especially Next.js) that needs good-looking auth fast, small team, no wish to operate an identity server, OK with SaaS and per-user pricing.

## End-to-end tests: what carried over

| Keycloak (`DAAM/tests-selenium`) | Clerk (`tests-selenium/test_e2e_clerk.py`) |
|---|---|
| A1 login journey, tokens, logout | A1 same journey; token is in the `__session` cookie (60 s), not in JS memory |
| C1 wrong password | C1 wrong verification code (passwordless sign-in) |
| C2 session closed after logout | C2 same; checked through the Clerk Backend API |
| C3 API without token: 401 | C3 same |
| D1 unregistered `redirect_uri` | Not applicable: Clerk's sign-in does not use the OAuth authorization-code flow |
| D2 authorization code replay | Not applicable (same reason) |
| D3 refresh token revoked at logout | **D4: revoked session, but an already issued JWT stays valid until it expires (60 s max)** |
| D4 wrong PKCE `code_verifier` | Not applicable (same reason) |
| | D1 role required (200 with role, 403 without) |
| | D2 tampered payload: 401; D3 `alg=none`: 401; D5 expired token: 401 |

**Key lesson:** with Keycloak the tests focused on the OAuth2/OIDC protocol, because Keycloak runs it.
With Clerk the protocol is hidden, so what matters is how the API validates the JWT (signature, issuer,
expiry, role). Revocation is the main trade-off: Keycloak can revoke instantly, while Clerk relies on
very short-lived tokens because the API never calls Clerk to check them.

## Things that did not carry over

- `realm-export.json` (no import format; configure in the dashboard or via the Backend API)
- The `bzhcamp` FreeMarker login theme (replaced by Clerk's `appearance` styling)
- The Postgres and SMTP containers for Keycloak
- The Angular app (replaced by Next.js, which has an official Clerk SDK)
- The OAuth2/PKCE protocol tests (D1, D2, D4 of the Keycloak suite)
- The Keycloak OAuth2 flow in Swagger UI (replaced by "paste a bearer token")
