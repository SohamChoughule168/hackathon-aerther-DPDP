# Data Flow & Sequence Diagrams — AETHER '27

**Owner:** `aether-architect` & `backend-engineer`
**Date:** 31 December 2026
**Status:** Phase 2 Specification

---

## 1. End-to-End Data-Blind Flow Overview

This diagram illustrates what crosses each architectural boundary and proves that raw PII (phone numbers, Aadhaar, PAN, bank statements, GPS history) never enters PostgreSQL, logs, exports, or Gemini prompts.

```mermaid
flowchart LR
    U["Citizen Input\nPhone Auth / Consent Tap / Notice Upload"] -->|"E.164 Phone (Transient Auth Only)"| Auth["Auth Module\nHMAC-SHA-256 + Pepper"]
    Auth -->|"users.id (UUIDv4)\nHttpOnly JWT Cookie"| Core["Consent & Audit Engine"]

    U -->|"File/Text Upload (In-Memory)"| Scrub["AI Input Guard\nEXIF Strip + Regex PII Redaction"]
    Scrub -->|"Redacted Bytes/Text Only"| Gemini["Google Gemini API"]
    Gemini -->|"Structured Draft JSON"| Core

    Core -->|"Pseudonymous Metadata + SHA-256 Chain"| PG[("PostgreSQL public")]
    Core -->|"Signed Webhook (pairwise_id + purpose_code)"| Sim["Fiduciary Simulator\n(Reliance / BEST / Tata)"]
    Sim -->|"Signed ACK + tx_ref"| Core
    Sim -->|"Virtual State Only"| SimPG[("PostgreSQL simulator")]
```

---

## 2. Consent Withdrawal & Signed Webhook Sequence (Happy Path)

Trace for **Citizen Action -> Consent Manager API -> Audit Event -> Signed Webhook -> Fiduciary Simulator -> ACK Receipt -> Citizen Timeline**:

```mermaid
sequenceDiagram
    autonumber
    actor Citizen
    participant UI as Citizen Web (Screen 2)
    participant API as Consent Manager API
    participant DB as PostgreSQL (public)
    participant Outbox as Outbox Dispatcher
    participant Sim as Fiduciary Simulator

    Citizen->>UI: Click "Withdraw Consent & Stop Processing"
    UI->>UI: Show confirmation modal (withdrawal != instant deletion)
    Citizen->>UI: Confirm withdrawal + Idempotency-Key
    UI->>API: POST /api/consents/toggle (JWT Cookie, Idempotency-Key)
    API->>API: Verify JWT sub == user_id & processing_basis == CONSENT & is_mandatory == false

    rect rgb(235, 245, 255)
        Note over API,DB: Single ACID Transaction
        API->>DB: Lock & update user_consents (WITHDRAWAL_REQUESTED, PAUSED)
        API->>DB: Lock user row & append WITHDRAWAL_REQUESTED + notice_version_id + notice_hash (per-user SHA-256 chain)
        API->>DB: Insert webhook_deliveries outbox row (PENDING, webhook_id, idempotency_key)
    end

    API-->>UI: 202 Accepted (WITHDRAWAL_REQUESTED, processing=PAUSED, correlation_id)
    UI-->>Citizen: Show "Withdrawal Sent — Awaiting Fiduciary ACK"

    Outbox->>DB: Poll PENDING webhook_deliveries (FOR UPDATE SKIP LOCKED)
    Outbox->>Outbox: Sign body with ACTIVE outbound kid: HMAC-SHA256(key_out, "t.raw_body")
    Outbox->>Sim: POST /mock/reliance/webhook/consent (X-Webhook-Key-Id, X-Webhook-Signature, X-Webhook-Id, Idempotency-Key)

    Sim->>Sim: Verify outbound kid (ACTIVE/GRACE) + HMAC + timestamp (+/-300s) + nonce + idempotency
    Sim->>Sim: Transition virtual record: ACTIVE -> PAUSED
    Sim->>Sim: Generate simulator_tx_ref & sign ACK with ACTIVE inbound kid
    Sim-->>Outbox: 200 OK (Signed ACK Receipt)
    Sim->>API: POST /api/webhooks/fiduciary-ack (Signed Async Callback + inbound kid)

    API->>API: Verify inbound kid + Simulator HMAC + timestamp + Redis nonce
    rect rgb(235, 250, 238)
        Note over API,DB: Finalize Lifecycle & Anchor Root in ACID Transaction
        API->>DB: Update user_consents (WITHDRAWN, processing_status=STOPPED, deletion_status=ELIGIBLE)
        API->>DB: Append WITHDRAWAL_ACKNOWLEDGED / CESSATION_ACKNOWLEDGED & PROCESSING_STOPPED (chained)
        API->>DB: Issue consent_receipts (Ed25519 sig) + update simulated/WORM audit_hash_roots checkpoint
        API->>DB: Mark webhook_deliveries = ACKNOWLEDGED
    end

    UI->>API: Poll / Refresh GET /api/fiduciaries/{fid}/consents & Screen 4
    API-->>UI: Updated status WITHDRAWN + STOPPED + Signed Receipt
```

---

## 3. Failed Webhook, Exponential Backoff Retry & Idempotency Sequence

Demonstrates resilience when a fiduciary simulator returns `503 Service Unavailable` or times out without creating duplicate lifecycle events.

```mermaid
sequenceDiagram
    autonumber
    participant Outbox as Outbox Dispatcher
    participant DB as PostgreSQL (public)
    participant Sim as Fiduciary Simulator

    Outbox->>DB: Claim PENDING delivery (attempt 1)
    Outbox->>Sim: POST /mock/best/webhook/consent (X-Webhook-Id=N1, Idempotency-Key=K1)
    Sim-->>Outbox: 503 Service Unavailable (fault injection / transient outage)
    Outbox->>DB: Update delivery status=RETRYING, attempt=1, next_attempt_at=+2s+jitter

    Note over Outbox,Sim: Timeout/Retry #2 with new nonce N2, SAME Idempotency-Key K1
    Outbox->>Sim: POST /mock/best/webhook/consent (X-Webhook-Id=N2, Idempotency-Key=K1)
    Sim->>Sim: Network timeout after Sim actually committed PAUSED!
    Note over Sim: Sim stored Idempotency-Key K1 -> cached 200 ACK

    Note over Outbox,Sim: Retry #3 with new nonce N3, SAME Idempotency-Key K1
    Outbox->>Sim: POST /mock/best/webhook/consent (X-Webhook-Id=N3, Idempotency-Key=K1)
    Sim->>Sim: Detect existing Idempotency-Key K1 with matching payload_hash
    Sim-->>Outbox: 200 OK (Return cached ACK, zero duplicate state transition!)
    Outbox->>DB: Transition consent -> WITHDRAWN/STOPPED exactly once

    alt All 5 retries fail
        Outbox->>DB: Mark delivery status=FAILED_DLQ, append WEBHOOK_RETRY_FAILED audit event
        Note over DB: Exposure Index adds +5 DLQ weight; Admin Console can trigger manual replay
    end
```

---

## 4. Replay Attack & Tampered Signature Rejection Sequence

```mermaid
sequenceDiagram
    autonumber
    actor Attacker
    participant Sim as Fiduciary Simulator
    participant API as Consent Manager API

    Attacker->>Sim: Replay captured POST /mock/reliance/webhook/consent (same t, v1, X-Webhook-Id=N1)
    alt Timestamp older than 300s
        Sim-->>Attacker: 401 Unauthorized (TIMESTAMP_EXPIRED)
    else Within 300s, same X-Webhook-Id nonce
        Sim->>Sim: Hit simulator_nonces cache for N1
        Sim-->>Attacker: 409 Conflict (REPLAY_DETECTED)
    end

    Attacker->>API: Forged POST /api/webhooks/fiduciary-ack (modified body or wrong HMAC)
    API->>API: Constant-time hmac.compare_digest fails
    API-->>Attacker: 401 Unauthorized (INVALID_WEBHOOK_SIGNATURE)
```

---

## 5. AI Notice & Screenshot Scanner Sequence (Transient, Zero Consent Mutation)

```mermaid
sequenceDiagram
    autonumber
    actor Citizen
    participant UI as Citizen Web (Screen 3)
    participant API as Consent Manager API
    participant Guard as File & PII Guard (RAM Only)
    participant Gemini as Google Gemini API
    participant DB as PostgreSQL (public)

    Citizen->>UI: Upload screenshot/PDF or paste notice + select output_lang (en/hi/mr)
    UI->>API: POST /api/notice/analyze (multipart or JSON)
    API->>Guard: Check auth, rate limit, size <= 5MB via bounded request.stream(), magic bytes
    Guard->>Guard: Check GEMINI_TIER_MODE/AI_DPA_VERIFIED & verify OCR/scrubber health (FAIL CLOSED 503 if unmet)
    Guard->>Guard: Strip EXIF metadata; scrub Aadhaar/PAN/phone/bank regexes + OCR boxes in RAM
    Guard->>Gemini: Send scrubbed payload + untrusted-delimiter prompt + JSON response_schema
    Gemini-->>API: Structured JSON (extracted facts, quotes, dark patterns, confidence)
    API->>API: Post-validate schema + Step-7 PII re-scrub; discard RAM buffer immediately
    API->>API: Compute human_review gate (confidence < 0.70 or overall_risk > 0.70)
    API->>DB: Save metadata & findings_json ONLY to notice_analyses (DRAFT_REVIEW_ONLY)
    Note over DB: ZERO writes to user_consents table!
    API-->>UI: 200 OK (Reviewable Draft Card + Evidence Quotes + Confidence + EN/HI/MR Summary)
```

---

## 6. Five Separate Lifecycle States: Withdrawal, Cessation, Deletion Request, Confirmation & Legal Hold

```mermaid
sequenceDiagram
    autonumber
    actor Citizen
    participant UI as Citizen Web (Screen 2)
    participant API as Consent Manager API
    participant DB as PostgreSQL (public)
    participant Sim as Fiduciary Simulator

    Note over Citizen,Sim: Precondition: Consent already WITHDRAWN & processing_status = STOPPED (separate from withdrawal!)
    Citizen->>UI: Click "Request Data Deletion" on withdrawn vs legal-hold purpose
    UI->>API: POST /api/consents/delete-request

    alt Purpose has Legal Hold (STATUTORY_RETENTION_HOLD / FIDUCIARY_LEGAL_HOLD)
        API->>DB: Check retention_constraint, legal_hold_reason & legal_hold_expires_at > now()
        API->>DB: Keep retention_status = FIDUCIARY_LEGAL_HOLD, set deletion_status = BLOCKED_BY_LEGAL_HOLD
        API->>DB: Append DELETION_BLOCKED_BY_LEGAL_HOLD audit_event
        API-->>UI: 422 Unprocessable Entity (LEGAL_HOLD_ACTIVE, statutory basis, expiry date)
        UI-->>Citizen: Display statutory retention explanation (never auto-deletes)
    else Optional withdrawn purpose with NO legal hold (deletion_status = ELIGIBLE)
        API->>DB: Set deletion_status = DELETION_REQUESTED, append DELETION_REQUESTED, enqueue outbox
        API-->>UI: 202 Accepted (DELETION_REQUESTED)
        API->>Sim: Dispatch deletion.requested signed webhook (outbound kid)
        Sim->>Sim: Verify no simulator hold -> transition PAUSED -> DELETED
        Sim-->>API: Signed deletion ACK (inbound kid, simulator_state = DELETED)
        API->>DB: Set deletion_status = DELETION_ACKNOWLEDGED -> SIMULATED_DELETED
        API->>DB: Append DELETION_ACKNOWLEDGED audit_event & issue signed receipt
        UI-->>Citizen: Show Simulated Deletion Confirmed (with explicit non-erasure-proof scope notice)
    end
```
