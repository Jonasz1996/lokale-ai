# Security policy

*Nederlands hieronder.*

Please report vulnerabilities privately through GitHub's "Report a vulnerability" (Security tab)
instead of a public issue. You get an answer within a week.

Design notes: sessions are server-side (HttpOnly, SameSite=Lax cookies), state-changing API calls
need a custom header (CSRF), passwords use scrypt, admin actions need TOTP MFA, strict CSP and the
other security headers are sent by the app itself (HSTS optional with `LAI_HSTS=1`), no inline
scripts, the service runs unprivileged with systemd sandboxing, and nothing calls home.

## Beveiligingsbeleid

Meld kwetsbaarheden privé via "Report a vulnerability" op GitHub (tab Security), niet in een
publieke issue. Je krijgt binnen een week antwoord.

Ontwerp: sessies staan op de server (HttpOnly-, SameSite=Lax-cookies), API-aanroepen die iets
wijzigen vragen een eigen header (CSRF), wachtwoorden gebruiken scrypt, beheeracties vragen TOTP-MFA,
de app stuurt zelf een strikte CSP en de andere security-headers mee (HSTS optioneel met
`LAI_HSTS=1`), geen inline scripts, de dienst draait zonder rechten met systemd-sandboxing, en er
wordt niets naar buiten gestuurd.
