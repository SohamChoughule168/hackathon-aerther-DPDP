# Security Policy

## AETHER '27 Citizen-First DPDP Consent Manager

This is a **hackathon prototype and reference implementation**, not a registered Consent Manager and not a security-certified system. It is not suitable for production use or for processing real personal data.

## Supported versions

| Version | Supported |
|---------|-----------|
| `main` (current prototype) | Yes — best-effort security review |

## Reporting a vulnerability

If you discover a security issue, please report it **privately** to the repository owner.

- **Do not** open a public GitHub issue that discloses secrets, credentials, or exploit details.
- Email the maintainer through GitHub's private vulnerability reporting or contact the account associated with this repository.
- Include: affected component, steps to reproduce, impact, and suggested remediation.

## What we will do

- Acknowledge receipt within 5 business days.
- Investigate and confirm the issue.
- Coordinate on a fix and disclosure timeline.

## What you should NOT do

- Do not publish exploit details or proof-of-concept code publicly before the issue is addressed.
- Do not attempt to access real corporate systems (Reliance, BEST, Tata integrations are simulated only).
- Do not commit or share `.env` files, Gemini API keys, JWT signing secrets, webhook HMAC secrets, private keys, or database files.

## Secrets hygiene

- `.env` files are gitignored and must never be committed.
- `.env.example` contains placeholders only.
- Never rotate secrets by editing history — never force-push to rewrite public history.

## Disclaimer

This prototype makes no security certification claims. External integrations and deletion channels are simulated.
