"""Буфер SSE. Коллбэки CrewAI синхронные и приходят из рабочего потока,
поэтому кладут события в asyncio.Queue через call_soon_threadsafe.
"""

import asyncio
from threading import Lock
from typing import Any

from crewai.events.event_bus import crewai_event_bus
from crewai.events.types.agent_events import (
    AgentExecutionCompletedEvent,
    AgentExecutionStartedEvent,
)

_queue: asyncio.Queue | None = None
_loop: asyncio.AbstractEventLoop | None = None
_guard = Lock()
_registered = False
_last_message = ""

START_LINES = {
    "Креативщик": "Креативщик: разрабатываю контент-план...",
    "Копирайтер": "Копирайтер: пишу тексты публикаций по плану...",
    "Редактор": "Редактор: вычитываю и правлю тексты...",
    "Маркетолог": "Маркетолог: собираю ответ для чата...",
}

DONE_LINES = {
    "Креативщик": "Креативщик: план готов.",
    "Копирайтер": "Копирайтер: тексты написаны.",
    "Редактор": "Редактор: правки внесены.",
    "Маркетолог": "Маркетолог: ответ для пользователя готов.",
}


def bind(loop: asyncio.AbstractEventLoop | None, events: asyncio.Queue | None) -> None:
    global _loop, _queue, _last_message
    with _guard:
        _loop = loop
        _queue = events
        _last_message = ""


def emit(item: dict | None) -> None:
    with _guard:
        loop = _loop
        events = _queue
    if loop is None or events is None:
        return
    loop.call_soon_threadsafe(events.put_nowait, item)


def publish(agent: str, message: str) -> None:
    global _last_message
    with _guard:
        if message == _last_message:
            return
        _last_message = message
    emit({"event": "log", "data": {"agent": agent, "message": message}})


def step_callback(step_output: Any) -> None:
    """CrewAI вызывает это после каждого шага агента."""
    kind = type(step_output).__name__
    publish("Шаг", f"Шаг агента завершён ({kind}).")


def register_handlers() -> None:
    global _registered
    if _registered:
        return
    _registered = True

    @crewai_event_bus.on(AgentExecutionStartedEvent)
    def on_start(source: Any, event: AgentExecutionStartedEvent) -> None:
        role = getattr(event.agent, "role", "Агент")
        publish(role, START_LINES.get(role, f"{role}: начал работу..."))

    @crewai_event_bus.on(AgentExecutionCompletedEvent)
    def on_done(source: Any, event: AgentExecutionCompletedEvent) -> None:
        role = getattr(event.agent, "role", "Агент")
        publish(role, DONE_LINES.get(role, f"{role}: завершил работу."))
