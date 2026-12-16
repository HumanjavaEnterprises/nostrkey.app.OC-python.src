# TODO: NostrKey Python SDK

Open items only. Finished work is recorded in [CHANGELOG.md](CHANGELOG.md).

## ClawHub / OpenClaw Integration

- [ ] Add CI step to auto-publish skill on PyPI release (keep versions in sync)
- [ ] Set up own OpenClaw instance with Nostr channel to dogfood the skill
- [ ] Test skill discovery via ClawHub vector search (does "nostr identity for my bot" find it?)
- [ ] Submit to [awesome-openclaw-skills](https://github.com/VoltAgent/awesome-openclaw-skills) list

## SDK Features

- [ ] Replace pure-Python ChaCha20 (`_chacha20.py`) with the `cryptography` implementation
- [ ] Add NIP-05 identity verification (DNS-based `user@domain` to npub mapping)
- [ ] Add NIP-65 relay list metadata support
- [ ] Add CLI entrypoint (`nostrkey generate`, `nostrkey sign`, `nostrkey encrypt`) for direct terminal use
- [ ] Add relay pool support (publish to multiple relays simultaneously)
- [ ] Add event kind helpers (kind 0 metadata, kind 3 contact list, kind 10002 relay list)

## Testing & Quality

- [ ] Add integration tests against a local relay (e.g. `strfry` in Docker)
- [ ] Add NIP-44 v2 and BIP-340 known-answer test vectors from the official specs
- [ ] Add a ruff lint step to CI
- [ ] Add code coverage reporting

## Documentation & Distribution

- [ ] Add badges to README (PyPI version, Python versions, license, ClawHub)

## Security

- [ ] Security audit of NIP-44 encryption implementation
- [ ] Add key rotation support (generate new keypair, migrate identity)
- [ ] Add passphrase strength validation on `identity.save()`
- [ ] Consider hardware key support (YubiKey / FIDO2 for nsec storage)

## Ecosystem

- [ ] Cross-test with NostrKey browser extension (human and bot encrypted messaging)
- [ ] Build example: OpenClaw bot that manages its own Nostr profile
- [ ] Build example: two bots exchanging NIP-44 encrypted messages over a relay
