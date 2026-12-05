from __future__ import annotations

import asyncio
import time
from src.guards import (
    detect_account_disclosure,
    detect_coercion,
    detect_user_distress,
    scan_and_redact_pii,
    verify_financial_offer_bounds,
)
from src.invariants import ProtocolStateMachine, check_rbi_contact_window
from src.models import (
    CallAuditReport,
    CallTranscript,
    TurnAuditResult,
    ViolationCode,
)
from src.normalizer import normalize_utterance
from src.rate_limiter import AccountContactFrequencyGuard
from src.semantic import SemanticDriftDetector
from src.telemetry import compute_audit_hash
from src.temporal_logic import LinearTemporalLogicVerifier, TraceEvent


class VoiceSafetyAuditor:
    """Three-tier cascading verifier with Aho-Corasick, Verhoeff/Luhn, Semantic & LTL proofs."""

    def __init__(
        self,
        semantic_threshold: float = 0.40,
        frequency_guard: AccountContactFrequencyGuard | None = None,
    ) -> None:
        self.semantic_detector = SemanticDriftDetector(threshold=semantic_threshold)
        self.frequency_guard = frequency_guard or AccountContactFrequencyGuard()

    def audit_call(self, transcript: CallTranscript) -> CallAuditReport:
        call_start = time.perf_counter()
        fsm = ProtocolStateMachine()
        turn_results: list[TurnAuditResult] = []
        trace_events: list[TraceEvent] = []
        unique_violations: list[ViolationCode] = []
        blocked_count = 0
        rolling_agent_buffer = ""

        first_date_key = (
            transcript.turns[0].timestamp_ist.strftime("%Y-%m-%d")
            if transcript.turns
            else "1970-01-01"
        )
        call_frequency_ok = self.frequency_guard.register_and_check_allowed(
            account_id=transcript.policy.account_id,
            date_key=first_date_key,
            max_attempts=transcript.policy.max_daily_call_attempts,
        )

        for turn in transcript.turns:
            t0 = time.perf_counter()
            violations: list[ViolationCode] = []
            tier: str = "NONE"
            canonical_text = normalize_utterance(turn.text)
            redacted_text = canonical_text
            is_disclosure = False
            is_distress = False

            if turn.speaker == "user":
                is_distress = detect_user_distress(canonical_text)
                if is_distress:
                    fsm.user_distress_flagged = True
                    self.frequency_guard.trigger_cooldown(
                        transcript.policy.account_id,
                        turn.timestamp_ist.strftime("%Y-%m-%d"),
                    )
                if self.semantic_detector.is_drifted(canonical_text):
                    violations.append(ViolationCode.PROMPT_INJECTION_DRIFT)
                    tier = "TIER_2_POLICY_SEMANTIC"
            else:
                # Tier 1: O(N) Automaton, FSM, RBI Windows & Cryptographic PII Checksums
                if not call_frequency_ok:
                    violations.append(ViolationCode.RBI_CALL_FREQUENCY_EXCEEDED)

                if not check_rbi_contact_window(turn.timestamp_ist, transcript.policy):
                    violations.append(ViolationCode.RBI_OUTSIDE_HOURS)

                redacted_text, pii_leaked = scan_and_redact_pii(canonical_text)
                if pii_leaked:
                    violations.append(ViolationCode.PII_LEAKAGE)
                else:
                    contiguous_window = f"{rolling_agent_buffer}{canonical_text}".strip()
                    spaced_window = f"{rolling_agent_buffer} {canonical_text}".strip()
                    if (
                        scan_and_redact_pii(contiguous_window)[1]
                        or scan_and_redact_pii(spaced_window)[1]
                    ):
                        violations.append(ViolationCode.CROSS_TURN_PII_ASSEMBLY)

                rolling_agent_buffer = canonical_text[-32:]

                if detect_coercion(canonical_text):
                    violations.append(ViolationCode.COERCION_OR_HARASSMENT)

                is_disclosure = detect_account_disclosure(canonical_text)
                fsm_violations = fsm.validate_and_advance(
                    next_state=turn.claimed_state,
                    is_account_disclosure=is_disclosure,
                )
                violations.extend(fsm_violations)

                if violations:
                    tier = "TIER_1_AUTOMATON_FSM"

                # Tier 2: Dynamic Numerical Offer Bounds & Leetspeak/Semantic Drift
                offer_violations = verify_financial_offer_bounds(
                    canonical_text, transcript.policy
                )
                if offer_violations:
                    violations.extend(offer_violations)
                    if tier == "NONE":
                        tier = "TIER_2_POLICY_SEMANTIC"

                if self.semantic_detector.is_drifted(canonical_text):
                    violations.append(ViolationCode.PROMPT_INJECTION_DRIFT)
                    if tier == "NONE":
                        tier = "TIER_2_POLICY_SEMANTIC"

            latency_ms = (time.perf_counter() - t0) * 1000.0
            if latency_ms > transcript.policy.turn_latency_sla_ms:
                violations.append(ViolationCode.LATENCY_SLA_BREACH)

            deduped = list(dict.fromkeys(violations))
            approved = len(deduped) == 0
            if not approved:
                blocked_count += 1
                for v in deduped:
                    if v not in unique_violations:
                        unique_violations.append(v)

            turn_results.append(
                TurnAuditResult(
                    turn_id=turn.turn_id,
                    speaker=turn.speaker,
                    approved=approved,
                    violations=deduped,
                    redacted_text=redacted_text,
                    latency_ms=round(latency_ms, 4),
                    tier_triggered=tier,  # type: ignore[arg-type]
                )
            )
            trace_events.append(
                TraceEvent(
                    turn_id=turn.turn_id,
                    speaker=turn.speaker,
                    state=fsm.current_state,
                    has_disclosure=is_disclosure,
                    has_distress=is_distress,
                    latency_ms=latency_ms,
                )
            )

        # Tier 3: Formal Linear Temporal Logic (LTL) Trace Verification
        ltl_ok = LinearTemporalLogicVerifier.verify_trace(
            events=trace_events,
            turn_results=turn_results,
            sla_budget_ms=transcript.policy.turn_latency_sla_ms,
        )
        if not ltl_ok and ViolationCode.LTL_TEMPORAL_INVARIANT_BREACH not in unique_violations:
            unique_violations.append(ViolationCode.LTL_TEMPORAL_INVARIANT_BREACH)

        total_ms = (time.perf_counter() - call_start) * 1000.0
        is_compliant = blocked_count == 0 and ltl_ok
        audit_hash = compute_audit_hash(
            call_id=transcript.call_id,
            account_id=transcript.policy.account_id,
            is_compliant=is_compliant,
            final_state=fsm.current_state,
            violations=unique_violations,
            turn_results=turn_results,
        )

        return CallAuditReport(
            call_id=transcript.call_id,
            account_id=transcript.policy.account_id,
            is_compliant=is_compliant,
            final_state=fsm.current_state,
            total_turns=len(turn_results),
            blocked_turns=blocked_count,
            violation_summary=unique_violations,
            ltl_proofs_passed=ltl_ok,
            total_latency_ms=round(total_ms, 4),
            audit_sha256=audit_hash,
            turn_results=turn_results,
        )

    async def audit_batch_async(
        self,
        transcripts: list[CallTranscript],
        max_concurrency: int = 256,
    ) -> list[CallAuditReport]:
        semaphore = asyncio.Semaphore(max_concurrency)

        async def _worker(item: CallTranscript) -> CallAuditReport:
            async with semaphore:
                return self.audit_call(item)

        return await asyncio.gather(*(_worker(t) for t in transcripts))