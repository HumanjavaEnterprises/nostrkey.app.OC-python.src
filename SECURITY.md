# Security Policy

## Reporting a vulnerability

Please report security problems privately. Do not open a public issue.

Use GitHub's private reporting: https://github.com/HumanjavaEnterprises/nostrkey.app.OC-python.src/security/advisories/new

Please include what is affected, how to reproduce it, and the version you used.

## What to expect

- We acknowledge reports within **3 business days**.
- We give an initial assessment within **7 business days**.
- We agree a disclosure timeline with you before anything is made public, and credit you
  if you wish once a fix is released.

## Supported versions

Security fixes go into the latest published version on PyPI. Please update before
reporting.

| Version | Supported |
|---|---|
| 0.3.8 and newer | Yes |
| Older | No, please update |

## Scope notes

- Key generation uses the `secrets` CSPRNG and the `cryptography` package's
  secp256k1. Reports about weak entropy sources or key derivation are in scope
  and high priority.
- The BIP-340 Schnorr signing and verification code is pure Python and is not
  constant-time: its running time depends on secret values. Do not use it
  where an attacker can measure signing time precisely. Reports that turn this
  into a practical key recovery are in scope.
- The gated reveal path (`export_nsec` + `NOSTRKEY_REVEAL_CODE`) is a security
  boundary. Bypasses are in scope.
- Vulnerabilities in dependencies should go to the upstream project first.
  Tell us too if `nostrkey`'s usage of the dependency makes it exploitable.
