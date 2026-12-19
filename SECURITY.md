# Security policy

*Nederlands hieronder.*

Please report vulnerabilities privately through GitHub's "Report a vulnerability" (Security tab)
instead of a public issue. You get an answer within a week.

Design notes: sessions are server-side (HttpOnly, SameSite=Lax cookies), state-changing API calls
need a custom header (CSRF), passwords use scrypt, admin actions need TOTP MFA, strict CSP and the
other security headers are sent by the app itself (HSTS optional with `LAI_HSTS=1`), no inline
scripts, the service runs unprivileged with systemd sandboxing, sessions are stored hashed, TOTP codes
cannot be replayed, and there is no telemetry. Only two outbound calls exist: the update check (GitHub API,
off with `LAI_UPDATE_REPO=`) and the model size check (`registry.ollama.ai`) when an admin asks for it.

## Beveiligingsbeleid

Meld kwetsbaarheden privé via "Report a vulnerability" op GitHub (tab Security), niet in een
publieke issue. Je krijgt binnen een week antwoord.

Ontwerp: sessies staan op de server (HttpOnly-, SameSite=Lax-cookies), API-aanroepen die iets
wijzigen vragen een eigen header (CSRF), wachtwoorden gebruiken scrypt, beheeracties vragen TOTP-MFA,
de app stuurt zelf een strikte CSP en de andere security-headers mee (HSTS optioneel met
`LAI_HSTS=1`), geen inline scripts, de dienst draait zonder rechten met systemd-sandboxing, sessies worden
gehasht opgeslagen, TOTP-codes zijn niet opnieuw te gebruiken en er is geen telemetrie. Er zijn maar twee uitgaande verbindingen: de updatecheck (GitHub-API, uit met
`LAI_UPDATE_REPO=`) en de groottecheck van modellen (`registry.ollama.ai`) als een beheerder erom vraagt.
