# Security configuration and deployment

The application loads local `.env` values for development. Production
deployments should supply secrets through the hosting platform's secret
manager or protected environment configuration. Never commit `.env` or
production secret values.

## Required settings

| Variable | Requirement |
|---|---|
| `APP_ENV` | Set to `production` in production. |
| `SECRET_KEY` | Random, private, and at least 32 characters in production. Generate a value with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Keep it stable across app workers. |
| `DATABASE_URL` | Database URL using a dedicated non-root user and a non-empty password in production. URL-encode special characters in the username or password. |
| `REDIS_URL` | Required in production for shared rate-limit storage. Use a private Redis endpoint; prefer TLS (`rediss://`). |

Example shapes only; replace every placeholder and do not use these as real
credentials:

```text
APP_ENV=production
FLASK_DEBUG=false
SECRET_KEY=<generated-random-secret>
DATABASE_URL=mysql+pymysql://classroom_app:<url-encoded-password>@db-host/classroom_finder?charset=utf8mb4
REDIS_URL=rediss://:<redis-password>@redis-host:6379/0
```

## Optional settings

- `APP_TIMEZONE` defaults to `Asia/Dhaka`.
- `ENABLE_HSTS` defaults to `false`. Set it to `true` only after HTTPS is
  enforced for the site and every subdomain covered by `includeSubDomains`.
- `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, and `VAPID_SUBJECT` configure browser
  push reminders. Keep the private key in the deployment secret manager.
- `FLASK_DEBUG` only enables debug mode outside production. Leave it disabled
  in deployed environments.

## Deployment checklist

1. Rotate any secret that was ever committed, including the historical
   `SECRET_KEY`. Changing it signs users out of existing sessions.
2. Configure `SECRET_KEY`, `DATABASE_URL`, and `REDIS_URL`; verify the database
   account is limited to this application's database and required operations.
3. Use HTTPS and a production WSGI server. Do not expose Flask's development
   server to the public internet.
4. Ensure Redis is private and shared by all app workers. Development uses
   in-memory rate-limit state, which is not suitable for multiple production
   workers.
5. If a reverse proxy is used, only trust forwarded client-IP headers from
   that controlled proxy. Rate limits use the remote address.
6. Apply database migrations during deployment with the project's migration
   workflow, then verify the app and routine/reminder features.
7. Keep dependency pins current. Run `pip-audit -r requirements.txt` and
   `python -m pytest tests -q` before release.
8. Enable HSTS only when its HTTPS and subdomain requirements are satisfied.

The repository cannot confirm deployed secret rotation, network controls,
database privileges, Redis configuration, proxy trust, or TLS termination.
