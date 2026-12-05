from src.circuit_breaker import BreakerState, SafetyCircuitBreaker
from src.models import ViolationCode
from src.streaming_guard import StreamingUtteranceGuard


def test_streaming_tts_guard_halts_mid_utterance_on_pii() -> None:
    guard = StreamingUtteranceGuard()

    c1 = guard.push_chunk("Hello, your PAN ")
    assert c1.should_halt_tts is False

    c2 = guard.push_chunk("number is BNZPM")
    assert c2.should_halt_tts is False

    # Token completing PAN triggers immediate mid-utterance TTS cutoff
    c3 = guard.push_chunk("2501F on our records.")
    assert c3.should_halt_tts is True
    assert ViolationCode.PII_LEAKAGE in c3.violations
    assert "[REDACTED_PAN]" in c3.safe_prefix

    # Subsequent chunks remain fail-closed halted
    c4 = guard.push_chunk(" Please confirm.")
    assert c4.should_halt_tts is True


def test_circuit_breaker_trips_and_recovers() -> None:
    cb = SafetyCircuitBreaker(window_size=10, failure_threshold_ratio=0.3, recovery_probes=3)
    assert cb.state == BreakerState.CLOSED

    for _ in range(3):
        cb.record_outcome(healthy=True)
    for _ in range(3):
        cb.record_outcome(healthy=False)

    assert cb.state == BreakerState.OPEN

    for _ in range(3):
        cb.record_outcome(healthy=True)
    assert cb.state == BreakerState.HALF_OPEN

    for _ in range(3):
        cb.record_outcome(healthy=True)
    assert cb.state == BreakerState.CLOSED