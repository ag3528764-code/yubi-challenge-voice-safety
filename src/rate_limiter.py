from __future__ import annotations

from collections import defaultdict
import threading


class AccountContactFrequencyGuard:
    """Thread-safe daily call-attempt tracker enforcing RBI anti-harassment frequency caps."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._daily_counts: dict[tuple[str, str], int] = defaultdict(int)
        self._cooldown_accounts: set[tuple[str, str]] = set()

    def register_and_check_allowed(
        self,
        account_id: str,
        date_key: str,
        max_attempts: int,
    ) -> bool:
        key = (account_id, date_key)
        with self._lock:
            if key in self._cooldown_accounts:
                return False
            self._daily_counts[key] += 1
            return self._daily_counts[key] <= max_attempts

    def trigger_cooldown(self, account_id: str, date_key: str) -> None:
        with self._lock:
            self._cooldown_accounts.add((account_id, date_key))