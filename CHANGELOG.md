# Changelog

## [0.1.0] - 2026-12-20

### Added
- **`rattle_web_core` (`413 LOC`, zero OS deps, `#![total]` AnTT-proved):** CRLF/NUL header-splitting impossibility, deterministic duplicate-route rejection & static-before-`:param` precedence, bounded body limit (`413`), token-bucket rate limiter (`429`), status bounds (`100..=599`), and zero-`unsafe` HTTP/1.1 codec (`0 axioms`, `0 holes`, `18/18` negative mutations rejected across 3 targets).
- **`rattle_web` (`573 LOC`):** `Router`, `Request`/`Response`, CORS/body/rate-limit middleware, `ServerCliConfig` (`rattle-cli`), and unified `serve_http1_conn` (with RFC 6455 WebSocket upgrade), `serve_h2_conn`, and `serve_tls_conn` (ALPN `h2` over `rattle-tls v0.2.0`).
- **Verified Interop & Benchmarks:** 5/5 live `curl --http2 --tlsv1.3` + HTTP/1.1 + `413` + `429` pass; `10,526 req/s` (`-O3`, 95 ms / 1,000 loopback keep-alive reqs).
