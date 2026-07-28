"""Simple list-based conversation memory (last N messages)."""

from collections import deque
from typing import Any, Deque, Dict, List

MAX_MESSAGES = 5


class Memory:
    def __init__(self, max_messages: int = MAX_MESSAGES) -> None:
        self._messages: Deque[Dict[str, Any]] = deque(maxlen=max_messages)

    def add(self, role: str, content: str) -> None:
        self._messages.append({"role": role, "content": content})

    def get_context(self) -> List[Dict[str, str]]:
        return [
            {"role": m["role"], "content": m["content"]}
            for m in self._messages
        ]

    def clear(self) -> None:
        self._messages.clear()


memory = Memory()
