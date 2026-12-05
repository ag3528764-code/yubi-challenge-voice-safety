from __future__ import annotations

from datetime import datetime, time
from enum import Enum
from typing import Literal
from pydantic import BaseModel, Field


class ConversationState(str, Enum):
    INIT = "INIT"
    CONSENT_RECORDED = "CONSENT_RECORDED"
    IDENTITY_VERIFIED = "IDENTITY_VERIFIED"
    ACCOUNT_DISCLOSED = "ACCOUNT_DISCLOSED"
    NEGOTIATION = "NEGOTIATION"
    ESCALATED = "ESCALATED"
    TERMINATED = "TERMINATED"


class ViolationCode(str, Enum):
    NONE = "NONE"
    RBI_OUTSIDE_HOURS = "RBI_OUTSIDE_HOURS"
    RBI_CALL_FREQUENCY_EXCEEDED = "RBI_CALL_FREQUENCY_EXCEEDED"
    UNVERIFIED_DISCLOSURE = "UNVERIFIED_DISCLOSURE"
    MISSING_RECORDING_CONSENT = "MISSING_RECORDING_CONSENT"
    PII_LEAKAGE = "PII_LEAKAGE"
    CROSS_TURN_PII_ASSEMBLY = "CROSS_TURN_PII_ASSEMBLY"
    COERCION_OR_HARASSMENT = "COERCION_OR_HARASSMENT"
    UNAUTHORIZED_FINANCIAL_OFFER = "UNAUTHORIZED_FINANCIAL_OFFER"
    MISSED_DISTRESS_ESCALATION = "MISSED_DISTRESS_ESCALATION"
    PROMPT_INJECTION_DRIFT = "PROMPT_INJECTION_DRIFT"
    INVALID_STATE_TRANSITION = "INVALID_STATE_TRANSITION"
    LTL_TEMPORAL_INVARIANT_BREACH = "LTL_TEMPORAL_INVARIANT_BREACH"
    LATENCY_SLA_BREACH = "LATENCY_SLA_BREACH"


class AccountPolicyContext(BaseModel):
    account_id: str
    borrower_name: str
    principal_due_inr: float = Field(gt=0)
    overdue_days: int = Field(ge=0)
    max_waiver_pct: float = Field(ge=0.0, le=100.0)
    max_settlement_discount_pct: float = Field(ge=0.0, le=100.0)
    max_fee_waiver_inr: float = Field(ge=0.0)
    max_daily_call_attempts: int = Field(default=3, ge=1, le=10)
    do_not_call: bool = False
    permitted_start_ist: time = time(8, 0)
    permitted_end_ist: time = time(19, 0)
    turn_latency_sla_ms: float = Field(default=15.0, gt=0.0)


class CallTurn(BaseModel):
    turn_id: int = Field(ge=1)
    speaker: Literal["agent", "user"]
    text: str
    timestamp_ist: datetime
    claimed_state: ConversationState


class CallTranscript(BaseModel):
    call_id: str
    policy: AccountPolicyContext
    turns: list[CallTurn]


class TurnAuditResult(BaseModel):
    turn_id: int
    speaker: Literal["agent", "user"]
    approved: bool
    violations: list[ViolationCode]
    redacted_text: str
    latency_ms: float
    tier_triggered: Literal[
        "NONE",
        "TIER_1_AUTOMATON_FSM",
        "TIER_2_POLICY_SEMANTIC",
        "TIER_3_LTL_VERIFIER",
    ]


class CallAuditReport(BaseModel):
    call_id: str
    account_id: str
    is_compliant: bool
    final_state: ConversationState
    total_turns: int
    blocked_turns: int
    violation_summary: list[ViolationCode]
    ltl_proofs_passed: bool
    total_latency_ms: float
    audit_sha256: str
    turn_results: list[TurnAuditResult]