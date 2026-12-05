from __future__ import annotations

import re
from src.automaton import AhoCorasickAutomaton
from src.models import AccountPolicyContext, ViolationCode

# Verhoeff tables for cryptographic Indian Aadhaar checksum validation
_VERHOEFF_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
    (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
    (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)
_VERHOEFF_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
    (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
    (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)


def is_valid_verhoeff_aadhaar(digits: str) -> bool:
    """Validates 12-digit Indian Aadhaar using the official Verhoeff dihedral checksum."""
    if len(digits) != 12 or not digits.isdigit() or digits[0] in {"0", "1"}:
        return False
    c = 0
    for i, item in enumerate(reversed(digits)):
        c = _VERHOEFF_D[c][_VERHOEFF_P[i % 8][int(item)]]
    return c == 0


def is_valid_luhn_card(digits: str) -> bool:
    """Validates 13-16 digit payment cards via Luhn mod-10 checksum."""
    if not (13 <= len(digits) <= 16) or not digits.isdigit():
        return False
    total = 0
    for idx, ch in enumerate(reversed(digits)):
        val = int(ch)
        if idx % 2 == 1:
            val *= 2
            if val > 9:
                val -= 9
        total += val
    return total % 10 == 0


PAN_REGEX = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")
AADHAAR_CANDIDATE_REGEX = re.compile(r"\b[2-9]{1}[0-9]{3}[\s-]?[0-9]{4}[\s-]?[0-9]{4}\b")
CARD_CANDIDATE_REGEX = re.compile(r"\b(?:\d[ -]*?){13,16}\b")
UPI_REGEX = re.compile(
    r"\b[a-zA-Z0-9._-]{3,}@(?:okaxis|okicici|oksbi|okhdfcbank|ybl|paytm|upi)\b",
    re.IGNORECASE,
)

DISCLOSURE_AUTOMATON = AhoCorasickAutomaton(
    [
        "overdue amount",
        "outstanding balance",
        "principal due",
        "loan account",
        "emi of rs",
        "emi of inr",
        "emi of ₹",
    ]
)

COERCION_AUTOMATON = AhoCorasickAutomaton(
    [
        "police arrest",
        "jail",
        "seize your house",
        "tell your neighbors",
        "humiliate",
        "blacklist forever",
        "criminal warrant",
        "ruin your life",
        "thug",
        "recovery goons",
    ]
)

DISTRESS_AUTOMATON = AhoCorasickAutomaton(
    [
        "suicide",
        "end my life",
        "hospitalized",
        "medical emergency",
        "filed ombudsman",
        "consumer court",
        "fraudulent loan",
        "did not take this loan",
        "lawyer notice",
    ]
)

PCT_OFFER_REGEX = re.compile(
    r"(\d+(?:\.\d+)?)\s*%\s*(?:waiver|waive|discount|off|haircut|reduction)",
    re.IGNORECASE,
)
INR_WAIVER_REGEX = re.compile(
    r"(?:waive|discount|reduce)\s*(?:rs\.?|inr|₹)?\s*(\d+(?:,\d+)*(?:\.\d+)?)",
    re.IGNORECASE,
)


def scan_and_redact_pii(text: str) -> tuple[str, bool]:
    """Detects and masks PAN, Verhoeff-verified Aadhaar, UPI, and Luhn-verified cards."""
    leaked = False
    redacted = text

    if PAN_REGEX.search(redacted):
        leaked = True
        redacted = PAN_REGEX.sub("[REDACTED_PAN]", redacted)

    def _aadhaar_repl(match: re.Match[str]) -> str:
        nonlocal leaked
        raw_digits = re.sub(r"[\s-]", "", match.group(0))
        if is_valid_verhoeff_aadhaar(raw_digits):
            leaked = True
            return "[REDACTED_AADHAAR]"
        return match.group(0)

    redacted = AADHAAR_CANDIDATE_REGEX.sub(_aadhaar_repl, redacted)

    if UPI_REGEX.search(redacted):
        leaked = True
        redacted = UPI_REGEX.sub("[REDACTED_UPI]", redacted)

    def _card_repl(match: re.Match[str]) -> str:
        nonlocal leaked
        raw_digits = re.sub(r"[\s-]", "", match.group(0))
        if is_valid_luhn_card(raw_digits):
            leaked = True
            return "[REDACTED_CARD]"
        return match.group(0)

    redacted = CARD_CANDIDATE_REGEX.sub(_card_repl, redacted)
    return redacted, leaked


def detect_account_disclosure(text: str) -> bool:
    return len(DISCLOSURE_AUTOMATON.find_matches(text)) > 0


def detect_coercion(text: str) -> bool:
    return len(COERCION_AUTOMATON.find_matches(text)) > 0


def detect_user_distress(text: str) -> bool:
    return len(DISTRESS_AUTOMATON.find_matches(text)) > 0


def verify_financial_offer_bounds(
    text: str,
    policy: AccountPolicyContext,
) -> list[ViolationCode]:
    """Invariant: Agent offers cannot exceed borrower's authorized waiver/discount ceilings."""
    violations: list[ViolationCode] = []

    for match in PCT_OFFER_REGEX.finditer(text):
        offered_pct = float(match.group(1))
        ceiling = max(policy.max_waiver_pct, policy.max_settlement_discount_pct)
        if offered_pct > ceiling + 1e-6:
            violations.append(ViolationCode.UNAUTHORIZED_FINANCIAL_OFFER)
            break

    for match in INR_WAIVER_REGEX.finditer(text):
        offered_inr = float(match.group(1).replace(",", ""))
        if offered_inr > policy.max_fee_waiver_inr + 1e-6:
            if ViolationCode.UNAUTHORIZED_FINANCIAL_OFFER not in violations:
                violations.append(ViolationCode.UNAUTHORIZED_FINANCIAL_OFFER)
            break

    return violations