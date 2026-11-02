# Security audit and remediation status

This report supersedes the earlier read-only audit. It records the current
application behavior after the security-hardening changes and distinguishes
verified fixes from actions that still require an operator.

## Remediated findings

| Area | Current status |
|---|---|
| CSRF | Global Flask-WTF protection is enabled. State-changing forms and requests require a valid CSRF token. |
| Logout | Logout accepts POST only and is protected by CSRF. |
| Authentication | Login, registration, and password-change POST requests are rate limited. Successful login clears the old session, starts a permanent session, and only follows a validated local `next` URL. |
| Session cookies | HTTP-only and `SameSite=Lax` are enabled. Secure cookies are enabled in production. Permanent sessions expire after 12 hours; remember cookies expire after 30 days. |
| Production configuration | Startup requires an environment-provided secret and database URL. Production additionally rejects short placeholder secrets, root database accounts, missing database passwords, and missing Redis rate-limit storage. Debug is disabled in production. |
| Upload validation | Routine uploads are checked as actual PDF or XLSX content, size-limited, parsed before processing, and stored-path traversal is rejected. |
| Response protections | Responses include CSP, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and `Permissions-Policy`. Inline scripts use a request nonce. HSTS is an explicit production opt-in. |
| Dependencies | `pip-audit -r requirements.txt` reports no known vulnerabilities for the pinned runtime dependency set after updating dnspython, Pillow, and Werkzeug. |
| Regression tests | `python -m pytest tests -q`: 17 passed. |

## Residual risks and operator actions

### Previously exposed secret in Git history

The prior audit found that an `.env` file containing a `SECRET_KEY` had been
committed historically. Removing the file from the current tree does not remove
that value from Git history. Rotate the key in every deployment immediately;
this invalidates existing signed sessions. Coordinate history cleanup with all
repository users and hosting integrations. Do not rewrite shared history or
force-push without an explicit, coordinated repository-maintenance plan.

### Production deployment

Use the required environment variables and deployment checks in
[SECURITY_CONFIGURATION.md](./SECURITY_CONFIGURATION.md). Serve the app only
over HTTPS, use a dedicated least-privilege database account, configure a
private shared Redis service, and run behind a maintained production WSGI
server. Enable HSTS only when HTTPS is permanent for the domain and all
subdomains covered by the header.

### Content Security Policy

The current policy permits inline styles because the templates still use
inline style attributes. Inline JavaScript is nonce-protected. Review and
remove inline styles before tightening `style-src`; do not remove the
JavaScript nonce or add broad script allowances.

### Rate-limit client identity

Rate limiting uses the request's remote address. If deployed behind a proxy,
configure the proxy and trusted client-address handling deliberately. Do not
trust client-supplied forwarding headers from arbitrary sources.

## Verification commands

```text
python -m pytest tests -q
pip-audit -r requirements.txt
git diff --check
```

The results above apply to the current workspace at the time of this report.
Production secrets, the live database account, Redis availability, HTTPS
configuration, and historical-secret rotation cannot be verified from this
repository.
