# CLAUDE.md: nostrkey

## What this is
Nostr identity SDK for OpenClaw AI agents: generate keys, sign events, encrypt data, request signatures from a NIP-46 bunker (client only). Part of the open-source OpenClaw Nostr toolkit. MIT licensed.

## Install
```
pip install nostrkey
```

## Develop
```
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
python -m pytest -q                      # tests
pip install build && python -m build     # sdist + wheel
```

## Layout
- `src/nostrkey/`: package source
- `tests/`: pytest suite
- `clawhub/`: ClawHub skill (SKILL.md, metadata.json, examples)
- `support_skills/`: workspace files for OpenClaw deployments without `clawhub install`
- `examples/`: runnable SDK examples

## Conventions
- Python + pyproject (hatchling). Schnorr (BIP-340) and NIP-44 ChaCha20 are pure Python; ECDH, key generation and file AEAD use `cryptography` wheels. No C compiler needed.
- Public, MIT-licensed, open source.
- Version must be bumped in 5 places: `pyproject.toml`, `src/nostrkey/__init__.py`, `clawhub/SKILL.md`, `clawhub/metadata.json`, `support_skills/nostrkey-SKILL.md`. `tests/test_doc_versions.py` checks the skill files.
