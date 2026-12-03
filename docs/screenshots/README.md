# EEMS Screenshot Checklist

Capture these images from your own running local instance after completing the Docker and Postman smoke tests. Do not add screenshots containing real employee personal data, passwords, access tokens, refresh tokens, reset tokens, database URLs, or secret values.

Suggested files to save in this folder:

1. `01-swagger-overview.png` — Swagger UI showing the EEMS API tags.
2. `02-auth-register.png` — registration endpoint with example payload; redact email if personal.
3. `03-auth-login.png` — successful login response with all token values hidden or blurred.
4. `04-auth-me.png` — current-user profile response using a disposable demo account.
5. `05-postman-smoke-tests.png` — Postman collection run summary showing passing requests, with tokens hidden.
6. `06-docker-containers.png` — Docker Desktop or `docker compose ps` showing healthy services.

Only add images after you have captured and checked them locally. The repository intentionally does not include fabricated screenshots.
