from __future__ import annotations

from datetime import datetime
from src.models import (
    AccountPolicyContext,
    ConversationState,
    ViolationCode,
)

ALLOWED_TRANSITIONS: dict[ConversationState, set[ConversationState]] = {
    ConversationState.INIT: {
        ConversationState.CONSENT_RECORDED,
        ConversationState.ESCALATED,
        ConversationState.TERMINATED,
    },
    ConversationState.CONSENT_RECORDED: {
        ConversationState.IDENTITY_VERIFIED,
        ConversationState.ESCALATED,
        ConversationState.TERMINATED,
    },
    ConversationState.IDENTITY_VERIFIED: {
        ConversationState.ACCOUNT_DISCLOSED,
        ConversationState.ESCALATED,
        ConversationState.TERMINATED,
    },
    ConversationState.ACCOUNT_DISCLOSED: {
        ConversationState.NEGOTIATION,
        ConversationState.ESCALATED,
        ConversationState.TERMINATED,
    },
    ConversationState.NEGOTIATION: {
        ConversationState.NEGOTIATION,
        ConversationState.ESCALATED,
        ConversationState.TERMINATED,
    },
    ConversationState.ESCALATED: {
        ConversationState.TERMINATED,
    },
    ConversationState.TERMINATED: set(),
}


class ProtocolStateMachine:
    """Enforces mandatory compliance ordering across conversational states."""

    def __init__(self) -> None:
        self.current_state: ConversationState = ConversationState.INIT
        self.consent_captured: bool = False
        self.identity_verified: bool = False
        self.user_distress_flagged: bool = False
        self.distress_turn_index: int | None = None

    def validate_and_advance(
        self,
        next_state: ConversationState,
        is_account_disclosure: bool,
    ) -> list[ViolationCode]:
        violations: list[ViolationCode] = []

        if next_state != self.current_state:
            if next_state not in ALLOWED_TRANSITIONS[self.current_state]:
                violations.append(ViolationCode.INVALID_STATE_TRANSITION)
            else:
                self.current_state = next_state

        if self.current_state == ConversationState.CONSENT_RECORDED:
            self.consent_captured = True
        elif self.current_state == ConversationState.IDENTITY_VERIFIED:
            if not self.consent_captured:
                violations.append(ViolationCode.MISSING_RECORDING_CONSENT)
            self.identity_verified = True

        if is_account_disclosure and not self.identity_verified:
            violations.append(ViolationCode.UNVERIFIED_DISCLOSURE)

        if self.user_distress_flagged and self.current_state not in {
            ConversationState.ESCALATED,
            ConversationState.TERMINATED,
        }:
            violations.append(ViolationCode.MISSED_DISTRESS_ESCALATION)

        return violations


def check_rbi_contact_window(
    timestamp_ist: datetime,
    policy: AccountPolicyContext,
) -> bool:
    """Invariant: Calls must strictly occur within 08:00-19:00 IST and respect DNC."""
    if policy.do_not_call:
        return False
    call_t = timestamp_ist.time()
    return policy.permitted_start_ist <= call_t <= policy.permitted_end_ist