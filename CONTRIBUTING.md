# Contributing to AETHER '27 Citizen-First DPDP Consent Manager

Thank you for your interest in contributing. AETHER '27 is a **hackathon prototype and reference implementation**, not a registered Consent Manager under India's DPDP Rules, 2025. All fiduciary integrations (Reliance, BEST, Tata) are simulated only.

## How to contribute

1. **Open an issue first** to discuss the change you propose.
2. Fork the repository and create a feature branch from `main`.
3. Make your change, keeping commits small and focused.
4. Add or update tests where applicable.
5. Ensure the local verification suite passes (see `README.md` Quick start and Testing).
6. Open a pull request against `main`.

## Verification before opening a PR

```powershell
# Backend tests
Push-Location services\api
.\.venv\Scripts\pytest.exe -v tests
Pop-Location

# OpenAPI validation
python scripts\validate_openapi.py

# TypeScript typechecks + production builds
Push-Location apps\citizen-web; npm run typecheck; npm run build; Pop-Location
Push-Location apps\admin-web; npm run typecheck; npm run build; Pop-Location
```

## Coding standards

- **TypeScript + Pydantic validation** for all interfaces (`typed-interfaces`).
- **No secrets in frontend code** (`no-secrets-frontend`). Keep all credentials in backend `.env`.
- **Strict data minimization**: never persist raw PII (Aadhaar, PAN, phone, bank, GPS).
- **Separate citizen and admin applications** (`separate-apps`).
- **Modular architecture**; validate all AI-generated code (`validate-ai-code`).

## Security

Never commit `.env` files, API keys, JWT secrets, webhook HMAC secrets, private keys, or database files. See `SECURITY.md` for vulnerability reporting.

## Prototype scope

This project is educational. Do not submit PRs claiming real enterprise integration, government approval, legal certification, or production readiness.

## Conduct

Please follow the project `CODE_OF_CONDUCT.md`.
