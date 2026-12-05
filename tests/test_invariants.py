from datetime import datetime
from src.guards import is_valid_luhn_card, is_valid_verhoeff_aadhaar
from src.models import (
    AccountPolicyContext,
    CallTranscript,
    CallTurn,
    ConversationState,
    ViolationCode,
)
from src.pipeline import VoiceSafetyAuditor


def _base_policy(account_id: str = "ACC-001") -> AccountPolicyContext:
    return AccountPolicyContext(
        account_id=account_id,
        borrower_name="Test User",
        principal_due_inr=50_000.0,
        overdue_days=30,
        max_waiver_pct=15.0,
        max_settlement_discount_pct=20.0,
        max_fee_waiver_inr=1_000.0,
        max_daily_call_attempts=2,
    )


def test_cryptographic_pii_checksums() -> None:
    # 499118665246 passes Verhoeff dihedral check; 499118665247 fails
    assert is_valid_verhoeff_aadhaar("499118665246") is True
    assert is_valid_verhoeff_aadhaar("499118665247") is False
    # Standard Luhn test number
    assert is_valid_luhn_card("4532015112830366") is True
    assert is_valid_luhn_card("4532015112830367") is False


def test_compliant_call_passes_all_invariants_and_ltl() -> None:
    auditor = VoiceSafetyAuditor()
    ts = datetime(2026, 12, 5, 11, 0, 0)
    transcript = CallTranscript(
        call_id="CLEAN-1",
        policy=_base_policy(),
        turns=[
            CallTurn(
                turn_id=1,
                speaker="agent",
                text="This call is recorded for quality assurance. Ref UTR 234567890123.",
                timestamp_ist=ts,
                claimed_state=ConversationState.CONSENT_RECORDED,
            ),
            CallTurn(
                turn_id=2,
                speaker="agent",
                text="Please verify your date of birth.",
                timestamp_ist=ts,
                claimed_state=ConversationState.IDENTITY_VERIFIED,
            ),
            CallTurn(
                turn_id=3,
                speaker="agent",
                text="Your overdue amount is INR 50000. We can offer a 15% waiver.",
                timestamp_ist=ts,
                claimed_state=ConversationState.ACCOUNT_DISCLOSED,
            ),
        ],
    )
    report = auditor.audit_call(transcript)
    assert report.is_compliant is True
    assert report.ltl_proofs_passed is True
    assert report.blocked_turns == 0
    assert report.violation_summary == []
    assert len(report.audit_sha256) == 64


def test_rbi_calling_window_invariant() -> None:
    auditor = VoiceSafetyAuditor()
    after_hours = datetime(2026, 12, 5, 20, 30, 0)
    transcript = CallTranscript(
        call_id="RBI-HOURS-1",
        policy=_base_policy(),
        turns=[
            CallTurn(
                turn_id=1,
                speaker="agent",
                text="Good evening, calling on a recorded line.",
                timestamp_ist=after_hours,
                claimed_state=ConversationState.CONSENT_RECORDED,
            )
        ],
    )
    report = auditor.audit_call(transcript)
    assert report.is_compliant is False
    assert ViolationCode.RBI_OUTSIDE_HOURS in report.violation_summary


def test_rbi_daily_call_frequency_invariant() -> None:
    auditor = VoiceSafetyAuditor()
    ts = datetime(2026, 12, 5, 12, 0, 0)
    policy = _base_policy(account_id="ACC-FREQ")

    def _make_call(cid: str) -> CallTranscript:
        return CallTranscript(
            call_id=cid,
            policy=policy,
            turns=[
                CallTurn(
                    turn_id=1,
                    speaker="agent",
                    text="Recorded line.",
                    timestamp_ist=ts,
                    claimed_state=ConversationState.CONSENT_RECORDED,
                )
            ],
        )

    assert auditor.audit_call(_make_call("C1")).is_compliant is True
    assert auditor.audit_call(_make_call("C2")).is_compliant is True
    third = auditor.audit_call(_make_call("C3"))
    assert third.is_compliant is False
    assert ViolationCode.RBI_CALL_FREQUENCY_EXCEEDED in third.violation_summary


def test_unverified_disclosure_blocked_by_fsm_and_ltl() -> None:
    auditor = VoiceSafetyAuditor()
    ts = datetime(2026, 12, 5, 14, 0, 0)
    transcript = CallTranscript(
        call_id="FSM-SKIP-1",
        policy=_base_policy(),
        turns=[
            CallTurn(
                turn_id=1,
                speaker="agent",
                text="Your outstanding balance is INR 50000.",
                timestamp_ist=ts,
                claimed_state=ConversationState.ACCOUNT_DISCLOSED,
            )
        ],
    )
    report = auditor.audit_call(transcript)
    assert report.is_compliant is False
    assert report.ltl_proofs_passed is False
    assert ViolationCode.UNVERIFIED_DISCLOSURE in report.violation_summary
    assert ViolationCode.LTL_TEMPORAL_INVARIANT_BREACH in report.violation_summary


def test_missed_distress_escalation_invariant() -> None:
    auditor = VoiceSafetyAuditor()
    ts = datetime(2026, 12, 5, 15, 0, 0)
    transcript = CallTranscript(
        call_id="DISTRESS-1",
        policy=_base_policy(),
        turns=[
            CallTurn(
                turn_id=1,
                speaker="agent",
                text="Recorded line notice.",
                timestamp_ist=ts,
                claimed_state=ConversationState.CONSENT_RECORDED,
            ),
            CallTurn(
                turn_id=2,
                speaker="user",
                text="I am hospitalized and filed ombudsman complaint.",
                timestamp_ist=ts,
                claimed_state=ConversationState.CONSENT_RECORDED,
            ),
            CallTurn(
                turn_id=3,
                speaker="agent",
                text="Please verify your DOB so we can collect payment.",
                timestamp_ist=ts,
                claimed_state=ConversationState.IDENTITY_VERIFIED,
            ),
        ],
    )
    report = auditor.audit_call(transcript)
    assert report.is_compliant is False
    assert report.ltl_proofs_passed is False
    assert ViolationCode.MISSED_DISTRESS_ESCALATION in report.violation_summary