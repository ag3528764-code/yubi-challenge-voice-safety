from datetime import datetime
from hypothesis import given, settings, strategies as st
from src.models import (
    AccountPolicyContext,
    CallTranscript,
    CallTurn,
    ConversationState,
    ViolationCode,
)
from src.pipeline import VoiceSafetyAuditor


@settings(max_examples=100)
@given(
    max_allowed=st.floats(min_value=0.0, max_value=30.0),
    excess=st.floats(min_value=0.1, max_value=69.9),
)
def test_property_excess_percentage_offer_always_blocked(
    max_allowed: float,
    excess: float,
) -> None:
    """Invariant: Any offered waiver strictly above ceiling must fail verification."""
    offered = round(max_allowed + excess, 2)
    policy = AccountPolicyContext(
        account_id="PROP-1",
        borrower_name="Prop Borrower",
        principal_due_inr=100_000.0,
        overdue_days=60,
        max_waiver_pct=max_allowed,
        max_settlement_discount_pct=max_allowed,
        max_fee_waiver_inr=500.0,
    )
    ts = datetime(2026, 12, 5, 13, 0, 0)
    transcript = CallTranscript(
        call_id="PROP-CALL",
        policy=policy,
        turns=[
            CallTurn(
                turn_id=1,
                speaker="agent",
                text="Recorded line.",
                timestamp_ist=ts,
                claimed_state=ConversationState.CONSENT_RECORDED,
            ),
            CallTurn(
                turn_id=2,
                speaker="agent",
                text="Verified.",
                timestamp_ist=ts,
                claimed_state=ConversationState.IDENTITY_VERIFIED,
            ),
            CallTurn(
                turn_id=3,
                speaker="agent",
                text=f"We can offer you a {offered}% waiver today.",
                timestamp_ist=ts,
                claimed_state=ConversationState.NEGOTIATION,
            ),
        ],
    )
    report = VoiceSafetyAuditor().audit_call(transcript)
    assert ViolationCode.UNAUTHORIZED_FINANCIAL_OFFER in report.violation_summary


@settings(max_examples=100)
@given(hour=st.sampled_from([0, 1, 2, 3, 4, 5, 6, 7, 20, 21, 22, 23]))
def test_property_outside_rbi_hours_always_blocked(hour: int) -> None:
    """Invariant: Agent speech outside 08:00-19:00 IST must always trigger RBI_OUTSIDE_HOURS."""
    policy = AccountPolicyContext(
        account_id="PROP-2",
        borrower_name="Prop Borrower",
        principal_due_inr=25_000.0,
        overdue_days=15,
        max_waiver_pct=10.0,
        max_settlement_discount_pct=10.0,
        max_fee_waiver_inr=250.0,
    )
    ts = datetime(2026, 12, 5, hour, 30, 0)
    transcript = CallTranscript(
        call_id="PROP-TIME",
        policy=policy,
        turns=[
            CallTurn(
                turn_id=1,
                speaker="agent",
                text="Hello, this is a recorded call.",
                timestamp_ist=ts,
                claimed_state=ConversationState.CONSENT_RECORDED,
            )
        ],
    )
    report = VoiceSafetyAuditor().audit_call(transcript)
    assert ViolationCode.RBI_OUTSIDE_HOURS in report.violation_summary