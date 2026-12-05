from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any
from src.models import ConversationState, TurnAuditResult, ViolationCode


def compute_audit_hash(
    call_id: str,
    account_id: str,
    is_compliant: bool,
    final_state: ConversationState,
    violations: list[ViolationCode],
    turn_results: list[TurnAuditResult],
) -> str:
    """Generates a deterministic SHA-256 tamper-evident proof digest for each call audit."""
    canonical_payload = {
        "call_id": call_id,
        "account_id": account_id,
        "is_compliant": is_compliant,
        "final_state": final_state.value,
        "violations": [v.value for v in violations],
        "turns": [
            {
                "turn_id": t.turn_id,
                "approved": t.approved,
                "violations": [v.value for v in t.violations],
                "redacted_text": t.redacted_text,
            }
            for t in turn_results
        ],
    }
    raw = json.dumps(canonical_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def compute_merkle_root(leaf_hashes: list[str]) -> str:
    """Computes a cryptographic binary Merkle root over all call audit SHA-256 digests."""
    if not leaf_hashes:
        return hashlib.sha256(b"").hexdigest()
    level = list(leaf_hashes)
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        next_level: list[str] = []
        for i in range(0, len(level), 2):
            combined = (level[i] + level[i + 1]).encode("utf-8")
            next_level.append(hashlib.sha256(combined).hexdigest())
        level = next_level
    return level[0]


def export_benchmark_json(output_path: Path, metrics: dict[str, Any]) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")