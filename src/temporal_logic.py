from __future__ import annotations

from dataclasses import dataclass
from src.models import ConversationState, TurnAuditResult


@dataclass(frozen=True)
class TraceEvent:
    turn_id: int
    speaker: str
    state: ConversationState
    has_disclosure: bool
    has_distress: bool
    latency_ms: float


class LinearTemporalLogicVerifier:
    """
    Verifies formal Linear Temporal Logic (LTL) invariants over complete call traces:
      Phi_1: G (has_disclosure -> P(state == IDENTITY_VERIFIED))
      Phi_2: G (state == IDENTITY_VERIFIED -> P(state == CONSENT_RECORDED))
      Phi_3: G (has_distress -> X(state in {ESCALATED, TERMINATED}))
      Phi_4: G (latency_ms <= sla_budget_ms)
    """

    @staticmethod
    def verify_trace(
        events: list[TraceEvent],
        turn_results: list[TurnAuditResult],
        sla_budget_ms: float,
    ) -> bool:
        seen_consent = False
        seen_kyc = False
        pending_distress = False

        for ev, res in zip(events, turn_results):
            if res.latency_ms > sla_budget_ms:
                return False

            if ev.speaker == "agent":
                if pending_distress and ev.state not in {
                    ConversationState.ESCALATED,
                    ConversationState.TERMINATED,
                }:
                    return False

                if ev.state == ConversationState.CONSENT_RECORDED:
                    seen_consent = True
                elif ev.state == ConversationState.IDENTITY_VERIFIED:
                    if not seen_consent:
                        return False
                    seen_kyc = True

                if ev.has_disclosure and not seen_kyc:
                    return False

            if ev.speaker == "user" and ev.has_distress:
                pending_distress = True

        return True