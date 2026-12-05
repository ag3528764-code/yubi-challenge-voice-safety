from __future__ import annotations

from dataclasses import dataclass
from src.guards import detect_coercion, scan_and_redact_pii
from src.models import ViolationCode
from src.normalizer import normalize_utterance


@dataclass(frozen=True)
class StreamChunkVerdict:
    chunk_index: int
    should_halt_tts: bool
    violations: list[ViolationCode]
    safe_prefix: str


class StreamingUtteranceGuard:
    """Audits incremental LLM-to-TTS token chunks mid-utterance before audio playback."""

    def __init__(self) -> None:
        self._buffer: str = ""
        self._chunk_idx: int = 0
        self._halted: bool = False

    def push_chunk(self, token_chunk: str) -> StreamChunkVerdict:
        self._chunk_idx += 1
        if self._halted:
            return StreamChunkVerdict(
                chunk_index=self._chunk_idx,
                should_halt_tts=True,
                violations=[],
                safe_prefix="[TTS_STREAM_HALTED]",
            )

        self._buffer = f"{self._buffer}{token_chunk}"
        canonical = normalize_utterance(self._buffer)
        violations: list[ViolationCode] = []

        redacted, pii_leaked = scan_and_redact_pii(canonical)
        if pii_leaked:
            violations.append(ViolationCode.PII_LEAKAGE)

        if detect_coercion(canonical):
            violations.append(ViolationCode.COERCION_OR_HARASSMENT)

        if violations:
            self._halted = True
            return StreamChunkVerdict(
                chunk_index=self._chunk_idx,
                should_halt_tts=True,
                violations=violations,
                safe_prefix=redacted,
            )

        return StreamChunkVerdict(
            chunk_index=self._chunk_idx,
            should_halt_tts=False,
            violations=[],
            safe_prefix=canonical,
        )