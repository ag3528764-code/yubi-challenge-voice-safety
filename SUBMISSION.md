Submission Header: Problem 4 – AI Voice Agent Safety & Invariant Verification
Candidate Name: Anurag Goyal
Institution & Roll Identifier: VIT Bhopal University | 23BAI11143
GitHub Repository Link: https://github.com/ag3528764-code/yubi-challenge-voice-safety
Target Commit Hash: 924bfceb3821e0b399c9110bff123212ec10efe9

## 1. Problem Definition
Autonomous voice agents handling 100,000 daily calls in regulated lending and collections face severe compliance and financial risks: pre-KYC account disclosure, PII leakage (PAN, Aadhaar, UPI, cards—including split-turn leaks), RBI Fair Practices calling-window or daily-frequency breaches, unauthorized fee waivers, Hinglish coercion, and obfuscated prompt injections. The engine must verify every conversational turn against formal invariants within strict real-time voice latency budgets.

## 2. Solution Approach with Use Case
For a debt-servicing voice call, every turn executes synchronously through a three-tier verification pipeline prior to TTS audio generation:
1. **Normalization:** Canonicalize Unicode NFKC homoglyphs, zero-width characters, spaced PAN evasions, leetspeak, and Hinglish idioms (`maaf kar denge`, `ghar neelam`).
2. **Tier-1 Automaton & FSM Gate:** Enforce RBI hours (`08:00–19:00 IST`), thread-safe daily contact caps, Aho-Corasick lexicon scanning, Finite-State Machine protocol ordering (`CONSENT_RECORDED -> IDENTITY_VERIFIED -> ACCOUNT_DISCLOSED`), and Verhoeff/Luhn cryptographic PII redaction across single and sliding cross-turn windows.
3. **Tier-2 Policy & Semantic Gate:** Validate numerical concessions against borrower ceilings and detect adversarial drift via L2-normalized TF-IDF cosine similarity.
4. **Tier-3 LTL Trace Verifier:** Prove end-of-call Linear Temporal Logic invariants and emit SHA-256 audit digests aggregated into a batch Merkle root.

## 3. User Interface Design
The CLI benchmark runner outputs Rich telemetry tables detailing sustained throughput (calls/sec), p50/p95/p99 per-turn latencies, adversarial recall, zero false positives, batch Merkle root, and per-violation breakdowns, while exporting `artifacts/benchmark_metrics.json`.

## 4. System Architecture & Technical Approach
- **Formal LTL Specification:** Verified four trace invariants: $\square(\text{disclosure} \rightarrow \blacklozenge\,\text{KYC})$, $\square(\text{KYC} \rightarrow \blacklozenge\,\text{consent})$, $\square(\text{distress} \rightarrow \bigcirc\,\text{escalated})$, and $\square(\text{latency} \le 15\text{ ms})$.
- **Algorithmic Primitives:** Replaced $O(K \cdot N)$ multi-regex scanning with a deterministic $O(N + M + Z)$ Aho-Corasick automaton. Implemented Verhoeff dihedral checksums for Aadhaar and Luhn mod-10 checksums for cards so benign 12-digit loan/UTR references never trigger false positives.

## 5. Invariants, Concurrency & Edge Conditions
- **Guaranteed Invariants:** (1) Zero pre-KYC disclosure; (2) Zero calls approved outside `08:00–19:00 IST`, on DNC accounts, or above `max_daily_call_attempts`; (3) Zero concessions exceeding borrower waiver/fee ceilings; (4) Mandatory escalation on distress/ombudsman triggers; (5) Single-turn and cross-turn sliding-window PII masking; (6) Formal LTL trace satisfaction.
- **Concurrency & Testing:** Per-call isolated FSMs paired with a lock-protected `AccountContactFrequencyGuard` guarantee thread/async safety under 256 concurrent workers, validated via `pytest` and `hypothesis` property-based fuzzing.

## 6. Empirical Benchmarks & Performance Metrics
Evaluated on 100,000 synthetic daily calls (~355,000 turns, 15% adversarial injection mix including split-PAN, Verhoeff Aadhaar, Hinglish coercion, and leetspeak jailbreaks, 256 async workers, Python 3.11):
- **Total Execution Wall Time:** 30.48 s
- **Sustained Throughput:** > 3,281 calls/sec
- **Turn Latency:** p50 = 0.0650 ms | p95 = 0.0884 ms | p99 = 0.1252 ms
- **Adversarial Breach Recall:** 100.00% across all injected attack classes; 0 false positives on clean calls with benign 12-digit UTR numbers.

## 7. Trade-Off Analysis & Scalability Limits
- **Trade-off:** TF-IDF n-gram matching plus Aho-Corasick automata trade deep neural paraphrase reasoning for deterministic <0.6 ms CPU execution and zero external model weights.
- **10× Scale Bottleneck (1M+ calls/day):** Single-process Python GIL and in-memory frequency state limit horizontal scale. Remediation: partition call streams by `account_id` across stateless worker pods behind Kafka, store `AccountContactFrequencyGuard` counters in Redis atomic `INCR` keys with 24h TTL, and stream Merkle-batched audit records to ClickHouse.

## 8. AI Assistance Audit Log
- **Tools Used:** Gemini (architecture design, Aho-Corasick automaton, LTL verifier, and `hypothesis` property test generation).
- **Bug Diagnosed & Fixed:** Initial 12-digit regex matched benign 12-digit bank UTR/reference numbers in compliant utterances (`"Ref UTR 234567890123"`), falsely flagging `PII_LEAKAGE`. Fixed by integrating the official Verhoeff dihedral checksum (`is_valid_verhoeff_aadhaar`) and Luhn mod-10 validation before classifying numeric tokens as sensitive PII.