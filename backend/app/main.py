"""FastAPI: чат, история и SSE-поток шагов команды."""

import asyncio
import json
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.config import settings
from app.crew import run_crew
from app.progress import bind, emit, publish, register_handlers
from app.store import store


@asynccontextmanager
async def lifespan(_app: FastAPI):
    register_handlers()
    yield


app = FastAPI(title="Marketing Crew", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)


def _sse(event: str, data: dict) -> str:
    payload = json.dumps(data, ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n"


def _public_error(exc: Exception) -> str:
    text = str(exc) or exc.__class__.__name__
    secret = settings.proxyapi_key.strip()
    if secret:
        text = text.replace(secret, "***")
    return text[:800]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/state")
def state() -> dict[str, object]:
    return store.snapshot()


@app.post("/api/reset")
def reset() -> dict[str, object]:
    store.reset()
    return store.snapshot()


def _worker(history: str, request: str) -> None:
    try:
        missing = settings.missing()
        if missing:
            names = ", ".join(missing)
            raise RuntimeError(f"В .env не заданы: {names}")
        publish(
            "Маркетолог",
            "Маркетолог: принял задачу и передал её в работу.",
        )
        content, reply = run_crew(history, request)
        store.set_result(content)
        store.add("assistant", reply)
        emit({"event": "result", "data": {"reply": reply, "content": content}})
    except Exception as exc:
        emit({"event": "error", "data": {"message": _public_error(exc)}})
    finally:
        emit(None)
        bind(None, None)
        store.end()


@app.post("/api/chat")
async def chat(body: ChatRequest) -> StreamingResponse:
    message = body.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Пустое сообщение")
    if not store.try_begin():
        async def busy():
            yield _sse("error", {"message": "Команда ещё работает над прошлым запросом."})

        return StreamingResponse(busy(), media_type="text/event-stream")

    history = store.history_text()
    store.add("user", message)
    loop = asyncio.get_running_loop()
    events: asyncio.Queue = asyncio.Queue()
    bind(loop, events)
    loop.run_in_executor(None, _worker, history, message)

    async def stream():
        while True:
            try:
                item = await asyncio.wait_for(events.get(), timeout=15)
            except TimeoutError:
                yield _sse("ping", {})
                continue
            if item is None:
                break
            yield _sse(item["event"], item["data"])

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
