# Changelog

## [0.3.9] - 2026-12-16

Docs, docstring and metadata corrections. No behaviour change.

### Changed

- `BunkerClient` docstrings now say NIP-44 only. The package has no NIP-04 code.
- `Identity.load` docstring now matches the code: it reads version 2 and version 3 files and rejects version 1.
- `_chacha20` module docstring describes it as the ChaCha20 implementation NIP-44 uses, not a fallback.
- Package metadata: Homepage is https://nostrkey.com/python.html and Documentation is https://nse.dev/python-agents.html.
- Docs, examples, the ClawHub bundle and support skills describe the package for AI agents in general instead of one agent framework. ClawHub frontmatter keys and workspace paths are unchanged.

## [0.3.8] - 2026-12-16

### Security

Two of these change default behaviour. Read them before upgrading.

- **`RelayClient.subscribe` verifies events by default.** Every event from a relay is now checked with `verify_event` (id and signature), and events that fail are dropped. Malformed relay messages are skipped and no longer raise. Pass `verify=False` only if you verify events yourself.
- **Plaintext `ws://` relay URLs are rejected by default.** `validate_relay_url` and `RelayClient` accept `wss://` only, unless you pass `allow_insecure=True`. `BunkerClient.connect` has no opt-out and needs a `wss://` relay.
- `RelayClient.publish` waits for the `OK` message whose event id matches the published event and ignores unrelated messages. The overall wait is still 30 seconds.
- `BunkerClient.sign_event` verifies the event the remote signer returns and checks that its kind, content, tags and created_at equal the request. It raises `ValueError` otherwise. The event pubkey is not constrained, because in NIP-46 the user key may differ from the signer's transport key.
- `BunkerClient` skips malformed relay messages while it waits for a response, and ignores a response wrapper that fails `verify_event` or is not a JSON object once decrypted. These used to raise from inside the wait.
- `Identity.save` creates the identity file with mode 0600 and tightens an existing file to 0600. The mode is set on the open file descriptor. The reveal audit log is 0600, and its directory is 0700 when the library creates it.
- Identity file paths: the old path traversal check never rejected anything and is gone. `save` and `load` now reject an empty path, a NUL byte, an existing directory and a symlink. There is no sandbox directory; the caller chooses where identity files live.
- BIP-340: `schnorr_verify` returns False unless the public key is 32 bytes with x below the field prime, the message is 32 bytes and the signature is 64 bytes. `schnorr_sign` verifies its own signature before returning. `ecdh` rejects a public key that is not 32 bytes or has x at or above the field prime.
- NIP-44 `decrypt` uses strict base64, rejects payloads above the v2 maximum (65603 bytes decoded), and raises a plain `ValueError` on bad base64.
- Documented that the pure-Python Schnorr arithmetic is not constant-time (module docstring and SECURITY.md).

### Changed

- Widened the dependency pin to `cryptography>=48.0.1,<52.0`. Tests pass on `cryptography` 51.

### Added

- `nostrkey.events.event_from_dict` builds a `NostrEvent` from untrusted JSON and returns None if a field is missing or has the wrong type.

## [0.3.7] - 2026-12-16

### Changed

- Adopted the shared open source repo standard: SECURITY.md with private GitHub reporting, CONTRIBUTING.md, CODE_OF_CONDUCT.md, issue and pull request templates, and a Support section in the README. All contact goes through GitHub.
- Punctuation cleanup across docs, comments and messages. No behavior change.

## [0.3.6] - 2026-12-16

### Fixed

- Replaced a retired relay URL in the `RelayClient` docstring and a security test fixture with `wss://relay.nostrkey.com`, the NIP-46 bunker relay (kind 24133). Added a test that fails if a shipped file names the retired relay.

## [0.3.5] - 2026-07-21

### Security

- **Lifted the `cryptography` ceiling to clear four transitive CVEs.** The
  dependency was capped at `cryptography<45.0`, which pinned consumers to
  `cryptography` 44.0.3, a release carrying four advisories (PYSEC-2026-35,
  PYSEC-2026-2141, GHSA-537c-gmf6-5ccf, and a related OpenSSL fix). Because
  every OpenClaw package that depends on `nostrkey` inherited this cap, the
  vulnerable `cryptography` shipped across the whole family. The pin is now
  `cryptography>=48.0.1,<50.0` (resolves 49.0.0), which is the first line that
  clears all four advisories. The full red-teamed test suite and
  `pip-audit` are green on `cryptography` 49; no source changes were required
  (the SDK uses only stable `cryptography` primitives).

## [0.3.4] - 2026-07-17

### Security
- **Relay SSRF guard now checks resolved DNS addresses, not just IP
  literals.** `validate_relay_url` previously only blocked hostnames that
  literally parsed as private/loopback/link-local/reserved IPs, so a DNS
  name resolving to an internal address (e.g. `169.254.169.254` cloud
  metadata, `127.0.0.1`) bypassed the guard entirely. Hostnames are now
  resolved via `getaddrinfo` and EVERY resolved address is checked against
  the block list (loopback, private, link-local, reserved, multicast,
  unspecified; with IPv4-mapped IPv6 unwrapped). Unresolvable hostnames
  fail closed with `ValueError`. IPv6 unspecified (`[::]`) literals are now
  also rejected. Note: validation resolves at check time; full DNS-rebinding
  protection would additionally require pinning the vetted IP for the dial.

## [0.3.3] - 2026-07-17

### Fixed
- **NIP-46 bunker `connect()` sent the wrong params.** It sent the client's own
  pubkey and dropped the bunker URL's `secret` query parameter. It now sends
  `[remote-signer-pubkey, secret]` per NIP-46, reads the signer's response,
  and raises `RuntimeError` if the signer rejects the connection.
- **npub-form bunker URLs never worked.** `bunker://npub1...` URLs stored the
  npub raw, so the relay `authors` filter, the `p` tag, and the response
  pubkey check (all hex-based) matched nothing and the client hung forever.
  The remote signer pubkey is now normalized to hex on connect and validated;
  malformed netlocs raise `ValueError`. Hex-form URLs are unchanged.
- **Bunker requests can no longer hang forever.** `connect()` and all NIP-46
  requests now time out (default 60s, tunable via `connect(..., timeout=)`)
  and raise `TimeoutError` if the remote signer never responds.
- **NIP-44 unpad now rejects inconsistent padding.** Previously a declared
  plaintext length of zero was accepted (returning an empty message the spec
  forbids) and the total padded length was never checked against
  `calc_padded_len`, so non-canonical padding was silently accepted.
  Unpad now enforces the NIP-44 v2 rules and raises `ValueError`.

### Added
- Official NIP-06 known-answer test vectors (mnemonic -> private key hex ->
  nsec/npub) locking the cross-implementation contract.
- First bunker test suite: connect param correctness, npub normalization,
  secret handling, error responses, and timeout behavior.
