<p align="center">
  <img src="docs/assets/banner.svg" alt="rattle-web — AnTT-verified async HTTP/1.1 + HTTPS/2 + WebSocket framework" width="100%">
</p>

<p align="center">
  <a href="https://github.com/danieljohnmorris/rattle-web/actions/workflows/ci.yml"><img src="https://github.com/danieljohnmorris/rattle-web/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://danieljohnmorris.github.io/rattle-web/"><img src="https://img.shields.io/badge/docs-rattle--web-B84A27" alt="Docs"></a>
  <a href="https://maraca.dev/#/seeds/rattle_web_core"><img src="https://maraca.dev/badge/rattle_web_core.svg" alt="rattle_web_core proof"></a>
  <a href="https://maraca.dev/#/seeds/rattle_web_core"><img src="https://maraca.dev/badge/rattle_web_core.svg?metric=score" alt="rattle_web_core score"></a>
  <a href="https://maraca.dev/#/seeds/rattle_web"><img src="https://maraca.dev/badge/rattle_web.svg" alt="rattle_web proof"></a>
  <a href="https://maraca.dev/#/seeds/rattle_web"><img src="https://maraca.dev/badge/rattle_web.svg?metric=score" alt="rattle_web score"></a>
  <img src="https://img.shields.io/badge/AnTT-0%20axioms%20%C2%B7%200%20holes-1B6B4A" alt="AnTT 0 axioms 0 holes">
  <img src="https://img.shields.io/badge/C%20code-0%20lines-15181C" alt="0 C code">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-4B525C" alt="Apache-2.0"></a>
</p>

# rattle-web

**`axum` for Rattle — a pure-Rattle, zero-C, AnTT-verified async HTTP/1.1 + HTTPS/2 (ALPN `h2`) + WebSocket framework uniting [`rattle-async`](https://github.com/danieljohnmorris/rattle-async), [`rattle-tls`](https://github.com/danieljohnmorris/rattle-tls), [`rattle-h2`](https://github.com/danieljohnmorris/rattle-h2), and [`rattle-cli`](https://github.com/danieljohnmorris/rattle-cli).**

- **Documentation:** [danieljohnmorris.github.io/rattle-web](https://danieljohnmorris.github.io/rattle-web/)
- **Registry:** `maraca add rattle_web` (or zero-OS-dep `rattle_web_core`)

---

## Why `rattle-web`?

| Property | Guarantee |
| :--- | :--- |
| **CRLF Header Splitting Impossible** | AnTT-proved `#![total]` `header_byte_safe`: rejects `\r`, `\n`, and `\0` on every outgoing HTTP header name & value. |
| **Deterministic Conflict-Free Router** | Proved `route_register_step` & `route_precedence`: duplicate `(method, pattern)` routes are strictly rejected and static segments strictly outrank `:param` wildcards. |
| **Bounded Body & Rate Limiting** | Proved `body_limit_check` (`> max_body_bytes` -> `413 Payload Too Large`) and `rate_limit_step` (non-underflowing token bucket -> `429 Too Many Requests`). |
| **Unified Multi-Protocol Server** | Serves **HTTP/1.1**, **HTTPS/1.1 + HTTPS/2 (TLS 1.3 + ALPN `h2`)**, and **RFC 6455 WebSocket** upgrades on one server binary, configured via `rattle-cli`. |
| **Measured `-O3` Performance** | **10,526 req/s** (`-O3`, 95 ms / 1,000 loopback keep-alive reqs on Apple Silicon `arm64-macos`) vs 159 req/s dev (`66×` speedup); live **5/5 `curl --http2 --tlsv1.3`** wire interop PASS. |

---

## Quickstart

```rust
use rattle_async::net::SocketAddrV4;
use rattle_async::Runtime;
use rattle_tls::{ServerConfig, TlsAcceptor};
use rattle_web::{Request, Response, Router, serve_tls_conn};

fn health(req: &Request) -> Response { Response::json_kv("protocol", req.protocol.as_str()) }
fn users_me(_req: &Request) -> Response { Response::ok_text("static-me") }
fn user_id(req: &Request) -> Response { Response::json_kv("id", req.param("id").unwrap_or("")) }

let mut router = Router::new()
    .with_max_body_bytes(65_536)
    .with_rate_limit(1_000, 0)
    .get("/health", health)?
    .get("/users/:id", user_id)?
    .get("/users/me", users_me)?; // static strictly outranks :id!

let scfg = ServerConfig::self_signed_os_random([0x88u8; 32], "localhost").with_alpn_h2();
let acceptor = TlsAcceptor::new(scfg);
// Automatically routes ALPN "h2" -> HTTP/2, otherwise HTTP/1.1 + WebSocket!
serve_tls_conn(tcp, &acceptor, &mut router, 32).await;
```

---

## Crate Budget & AnTT Proof Ledger

| Crate | LOC | OS Deps | Role |
| :--- | ---: | :--- | :--- |
| `crates/core` (`rattle_web_core`) | 413 | None | `#![total]` AnTT-proved header, status, route-precedence, body-limit & token-bucket laws + HTTP/1.1 codec |
| `crates/web` (`rattle_web`) | 573 | Full stack | `Router`, `Request`/`Response`, middleware, `ServerCliConfig` (`rattle-cli`), `serve_http1_conn`, `serve_h2_conn`, `serve_tls_conn` |

| Law (`rattle_web_core`) | Proved Property | Negative Mutation Guard | Result |
| :--- | :--- | :--- | :---: |
| `header_byte_safe` | Rejects `0`, `10` (`\n`), `13` (`\r`) | `crlf-header-allowed` | **REJECTED (3/3)** |
| `route_register_step` | Duplicate routes rejected; `count <= max` | `duplicate-route-allowed` | **REJECTED (3/3)** |
| `route_precedence` | `static (2) > :param (1)` | `param-beats-static` | **REJECTED (3/3)** |
| `body_limit_check` | `len > max -> 413`, else `200` | `body-limit-bypass` | **REJECTED (3/3)** |
| `rate_limit_step` | `next_tokens <= capacity`, zero underflow, `429` on empty | `rate-bucket-underflow` | **REJECTED (3/3)** |
| `valid_status_code` | `100 <= code <= 599` | `invalid-status-code` | **REJECTED (3/3)** |

---

## Run Locally

```bash
python3 scripts/ci_check.py
python3 scripts/prove.py --target arm64-macos --negative
python3 scripts/build.py tests/test_web_e2e.rt --o3 --target arm64-macos -o build/test_web_e2e-o3 && build/test_web_e2e-o3
bash scripts/test_web_curl.sh
```

---

## Rattle Verified Stack

| Crate | Purpose | Docs |
| :--- | :--- | :--- |
| [`rattle-async`](https://github.com/danieljohnmorris/rattle-async) | 6-mode Tokio-grade async runtime (`LocalIoUring`, `Kqueue`, `Epoll`, `SimCluster`) | [docs](https://danieljohnmorris.github.io/rattle-async/) |
| [`rattle-cli`](https://github.com/danieljohnmorris/rattle-cli) | Zero-dep AnTT-verified CLI & subcommand parser | [docs](https://danieljohnmorris.github.io/rattle-cli/) |
| [`rattle-tls`](https://github.com/danieljohnmorris/rattle-tls) | Pure-Rattle TLS 1.3 (AES-128-GCM, ChaCha20-Poly1305, ALPN, OpenSSL interop) | [docs](https://danieljohnmorris.github.io/rattle-tls/) |
| [`rattle-h2`](https://github.com/danieljohnmorris/rattle-h2) | AnTT-verified HTTP/2 (Rapid-Reset proved) + WebSocket + `curl --http2` interop | [docs](https://danieljohnmorris.github.io/rattle-h2/) |
| [`rattle-pg`](https://github.com/danieljohnmorris/rattle-pg) | AnTT-verified async PostgreSQL v3 + SCRAM-SHA-256 + TLS 1.3 driver | [docs](https://danieljohnmorris.github.io/rattle-pg/) |
| **`rattle-web`** | **AnTT-verified async HTTP/1.1 + HTTPS/2 + WebSocket web framework** | **[docs](https://danieljohnmorris.github.io/rattle-web/)** |
| [`rattle-sqlite`](https://github.com/danieljohnmorris/rattle-sqlite) | Pure-Rattle AnTT-verified SQLite3 v3 B-tree reader & writer | [docs](https://danieljohnmorris.github.io/rattle-sqlite/) |
| [`rattle-prop`](https://github.com/danieljohnmorris/rattle-prop) | AnTT-verified property testing, terminating shrinking & `SimCluster` chaos fuzzing | [docs](https://danieljohnmorris.github.io/rattle-prop/) |

Licensed under the [Apache License, Version 2.0](LICENSE).
