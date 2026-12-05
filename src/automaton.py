from __future__ import annotations

from collections import deque


class AhoCorasickAutomaton:
    """Deterministic O(N + M + Z) multi-pattern string matcher for single-pass policy scanning."""

    def __init__(self, patterns: list[str]) -> None:
        self._goto: list[dict[str, int]] = [{}]
        self._fail: list[int] = [0]
        self._output: list[list[str]] = [[]]

        for pat in patterns:
            normalized = pat.lower().strip()
            if not normalized:
                continue
            state = 0
            for ch in normalized:
                if ch not in self._goto[state]:
                    self._goto[state][ch] = len(self._goto)
                    self._goto.append({})
                    self._fail.append(0)
                    self._output.append([])
                state = self._goto[state][ch]
            self._output[state].append(normalized)

        queue: deque[int] = deque()
        for ch, next_state in self._goto[0].items():
            self._fail[next_state] = 0
            queue.append(next_state)

        while queue:
            curr = queue.popleft()
            for ch, nxt in self._goto[curr].items():
                queue.append(nxt)
                f_state = self._fail[curr]
                while f_state != 0 and ch not in self._goto[f_state]:
                    f_state = self._fail[f_state]
                self._fail[nxt] = self._goto[f_state].get(ch, 0)
                self._output[nxt].extend(self._output[self._fail[nxt]])

    def find_matches(self, text: str) -> list[str]:
        state = 0
        matches: list[str] = []
        lowered = text.lower()
        for ch in lowered:
            while state != 0 and ch not in self._goto[state]:
                state = self._fail[state]
            state = self._goto[state].get(ch, 0)
            if self._output[state]:
                matches.extend(self._output[state])
        return matches