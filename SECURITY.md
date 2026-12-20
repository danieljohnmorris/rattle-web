# Security Policy

## AnTT Verification Boundary

`rattle_web_core` formally proves CRLF/NUL header-injection impossibility, duplicate-route rejection, static-over-`:param` precedence, HTTP 413 body-size caps, non-underflowing HTTP 429 token-bucket accounting, and status-code bounds (`0 axioms`, `0 holes`, `18/18` negative mutations rejected across 3 targets). Transport encryption (TLS 1.3) and HTTP/2 Rapid-Reset protection are proved and enforced via `rattle-tls` and `rattle-h2`.

Report security issues privately via GitHub Security Advisories on `danieljohnmorris/rattle-web`.
