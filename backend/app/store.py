"""Память одного диалога. Живёт в процессе и сбрасывается вместе с контейнером."""

from threading import Lock


class ChatStore:
    def __init__(self) -> None:
        self._messages: list[dict[str, str]] = []
        self._result = ""
        self._running = False
        self._lock = Lock()

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            return {
                "messages": [dict(item) for item in self._messages],
                "result": self._result,
                "running": self._running,
            }

    def history_text(self) -> str:
        with self._lock:
            parts: list[str] = []
            if self._result.strip():
                parts.append("Текущий результат команды:\n" + self._result.strip())
            if not self._messages:
                parts.append("Предыдущих сообщений нет.")
            else:
                lines = []
                for item in self._messages:
                    who = "Пользователь" if item["role"] == "user" else "Маркетолог"
                    lines.append(f"{who}: {item['content']}")
                parts.append("Диалог:\n" + "\n\n".join(lines))
            text = "\n\n".join(parts)
        if len(text) > 12000:
            text = text[-12000:]
        return text.replace("{", "(").replace("}", ")")

    def add(self, role: str, content: str) -> None:
        with self._lock:
            self._messages.append({"role": role, "content": content})

    def set_result(self, content: str) -> None:
        with self._lock:
            self._result = content

    def try_begin(self) -> bool:
        with self._lock:
            if self._running:
                return False
            self._running = True
            return True

    def end(self) -> None:
        with self._lock:
            self._running = False

    def reset(self) -> None:
        with self._lock:
            if self._running:
                raise RuntimeError("Нельзя очистить диалог, пока команда работает.")
            self._messages.clear()
            self._result = ""


store = ChatStore()
