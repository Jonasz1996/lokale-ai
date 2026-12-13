# Security policy

Please report vulnerabilities privately through GitHub's "Report a vulnerability" (Security tab)
instead of a public issue. You get an answer within a week.

Design notes: sessions are server-side (HttpOnly, SameSite=Lax cookies), state-changing API calls
need a custom header (CSRF), passwords use scrypt, admin actions need TOTP MFA, strict CSP, no
inline scripts, the service runs unprivileged with systemd sandboxing, and nothing calls home.
