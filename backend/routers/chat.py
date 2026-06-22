import json

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from langchain_core.messages import HumanMessage

from routers.state import sessions, sse_queue
from graph.graph import graph
from logger import get_logger

log = get_logger("routers.chat")

router = APIRouter()


class ChatRequest(BaseModel):
    message: str


async def _stream_tokens(thread_id: str, message: str, config: dict) -> list[str]:
    token_chunks: list[str] = []
    async for event in graph.astream_events(
        {"messages": [HumanMessage(content=message)]},
        config=config,
        version="v2",
    ):
        if (
            event["event"] == "on_chat_model_stream"
            and event.get("metadata", {}).get("langgraph_node") == "insight_gen"
        ):
            token = event["data"]["chunk"].content
            if token:
                token_chunks.append(token)
                await sse_queue.put({"thread_id": thread_id, "type": "token", "text": token})
    return token_chunks


async def _emit_final_events(thread_id: str, snapshot, token_chunks: list[str]) -> str:
    if snapshot.values.get("needs_clarification"):
        # Clarification path: token_chunks is unused — the clarify node stores its
        # message in snapshot.values["answer"], so we emit it word-by-word here.
        answer = snapshot.values.get("answer", "")
        for word in answer.split(" "):
            await sse_queue.put({"thread_id": thread_id, "type": "token", "text": word + " "})
    else:
        answer = "".join(token_chunks)
        scores = snapshot.values.get("scores", {})
        if scores:
            await sse_queue.put({"thread_id": thread_id, "type": "scores", "data": scores})

    await sse_queue.put({"thread_id": thread_id, "type": "done"})
    return answer


@router.post("/chat/{thread_id}")
async def chat(thread_id: str, body: ChatRequest) -> dict:
    if thread_id not in sessions:
        log.warning("chat: unknown thread_id=%s", thread_id)
        raise HTTPException(status_code=404, detail="Session not found")

    log.info("chat: thread_id=%s message=%r", thread_id, body.message[:80])
    sessions[thread_id]["messages"].append({"role": "user", "content": body.message})

    config = {"configurable": {"thread_id": thread_id}}
    token_chunks = await _stream_tokens(thread_id, body.message, config)

    snapshot = graph.get_state(config)
    answer = await _emit_final_events(thread_id, snapshot, token_chunks)

    sessions[thread_id]["messages"].append({"role": "assistant", "content": answer})
    log.info("chat: graph completed for thread_id=%s answer_len=%d", thread_id, len(answer))
    return {"status": "ok"}


@router.get("/events")
async def events() -> EventSourceResponse:
    log.info("SSE client connected")

    async def generator():
        while True:
            event = await sse_queue.get()
            log.debug("SSE emit: thread_id=%s type=%s", event.get("thread_id"), event.get("type"))
            yield {"data": json.dumps(event)}

    return EventSourceResponse(generator())
