# Planets demo: Clerk edition

The Keycloak demo, rebuilt with [Clerk](https://clerk.com).
See [COMPARISON.md](COMPARISON.md) for what changed and Keycloak vs Clerk.

```
clerk/
├── api/   Spring Boot resource server (copied from DAAM service-springboot-rest), port 8091
└── web/   Next.js 16 + @clerk/nextjs, port 3000
```

## 1. Clerk dashboard (once)

1. Create an account at clerk.com → **Create application** (enable Email + e.g. Google).
2. **Configure → API keys**: copy the *Publishable key*, *Secret key* and *Frontend API URL*.
3. **Configure → Sessions → Customize session token**, add:
   ```json
   { "roles": "{{user.public_metadata.roles}}" }
   ```
4. After you sign up in the app: **Users → your user → Metadata → Public**, set:
   ```json
   { "roles": ["user"] }
   ```
   (Keycloak equivalent: assigning the realm role `user` in realm `bzhcamp`.)
   Then sign out and back in so the token picks it up.

## 2. Run the API

```powershell
cd api
$env:CLERK_ISSUER = "https://<your-instance>.clerk.accounts.dev"   # the Frontend API URL
mvn spring-boot:run
```

`mvn` is not on PATH on this PC; either run it from IntelliJ or use
`& "$HOME\.m2\wrapper\dists\apache-maven-3.8.5-bin\5i5jha092a3i37g0paqnfr15e0\apache-maven-3.8.5\bin\mvn.cmd" spring-boot:run`.

Tests: `mvn test` (14 tests). Swagger (dev only): http://localhost:8091/swagger-ui.html (paste a token in *Authorize*).

## 3. Run the web app

```powershell
cd web
copy .env.example .env.local   # then put your keys in .env.local
npm run dev
```

Production build: `npm run build` then `npm start` (same port 3000).

Open http://localhost:3000 → sign up → **Protected page**.

| What you see on /planets | Meaning |
|---|---|
| List of planets | Token valid and has role `user` |
| Error 403 | Signed in but no `user` role → step 1.3 / 1.4 |
| Error 401 | API doesn't trust the token → check `CLERK_ISSUER` |
| API unreachable | API not running on 8091 |

## 4. End-to-end tests (Selenium)

Port of `G:\DAAM\tests-selenium`. Needs the API and the web app running, Chrome, and the keys in `web/.env.local`.

```powershell
cd tests-selenium
pip install -r requirements.txt
python test_e2e_clerk.py            # demo mode: banner + pauses so a human can follow
python test_e2e_clerk.py --fast     # no pauses
python test_e2e_clerk.py --slow     # also D5 (token expiry, ~2 min wait)
python test_e2e_clerk.py --only D   # one group: A, C, H or D
```

Groups: **A** login journey, **C** app security, **H** security headers / CSP / CORS,
**D** token validation and JWT attacks (role, tampering, `alg=none`, HS256 confusion, `kid`/`jwk`, `azp`, revocation, expiry).

The script creates (or reuses) two test users in the Clerk **development** instance:
`nacho+clerk_test@example.com` (role `user`) and `rouhou+clerk_test@example.com` (no role).
`+clerk_test` addresses receive no email; the verification code is always `424242`.
Screenshots go to `tests-selenium/captures/`.
