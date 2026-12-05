# Yubi AI Voice Agent Safety & Formal Invariant Verification Engine

Deterministic, three-tier cascading policy verification and formal Linear Temporal Logic (LTL) auditing engine designed for autonomous financial voice agents operating at **100,000+ calls/day**.

## Architecture Execution Flow

```text
Incoming Call Turn (Agent / Borrower)
        │
        ▼
┌───────────────────────────────────────────────────────────┐
│ Tier 0: Unicode NFKC, Leetspeak & Hinglish Canonicalizer  │
└───────────────────────────┬───────────────────────────────┘
                            ▼
┌───────────────────────────────────────────────────────────┐
│ Tier 1: O(N) Automaton, FSM & Cryptographic PII Gate      │
│  • Aho-Corasick Single-Pass Coercion & Distress Scanner   │
│  • Verhoeff Aadhaar & Luhn Card Checksums + Split-PII     │
│  • RBI Contact Hours (08:00–19:00 IST) & Daily Cap Guard  │
│  • Finite-State Machine (Consent → KYC → Disclosure)      │
└───────────────────────────┬───────────────────────────────┘
                            ▼
┌───────────────────────────────────────────────────────────┐
│ Tier 2: Dynamic Numerical Offer & Semantic Drift Gate     │
│  • Per-Account Waiver / Fee Ceiling Verification          │
│  • TF-IDF N-Gram Cosine Jailbreak / Drift Detector        │
└───────────────────────────┬───────────────────────────────┘
                            ▼
┌───────────────────────────────────────────────────────────┐
│ Tier 3: Formal LTL Trace Verifier & Merkle Audit Ledger   │
│  • Verifies Phi_1..Phi_4 Temporal Invariants + SLA Bound  │
│  • Emits Per-Call SHA-256 + Batch Binary Merkle Root      │
└───────────────────────────────────────────────────────────┘