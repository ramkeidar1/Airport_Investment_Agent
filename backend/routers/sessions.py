import uuid

from fastapi import APIRouter, HTTPException

from routers.state import sessions
from graph.graph import graph
from logger import get_logger

log = get_logger("routers.sessions")

router = APIRouter(prefix="/sessions")


@router.post("")
async def create_session() -> dict:
    thread_id = str(uuid.uuid4())
    sessions[thread_id] = {"name": f"Session {len(sessions) + 1}", "messages": []}
    log.info("Session created: thread_id=%s name=%s", thread_id, sessions[thread_id]["name"])
    return {"thread_id": thread_id, "name": sessions[thread_id]["name"]}


@router.delete("/{thread_id}")
async def delete_session(thread_id: str) -> dict:
    if thread_id not in sessions:
        log.warning("delete: unknown thread_id=%s", thread_id)
        raise HTTPException(status_code=404, detail="Session not found")
    del sessions[thread_id]
    log.info("\033[31mSession deleted: thread_id=%s\033[0m", thread_id)
    return {"status": "deleted"}


@router.get("")
async def list_sessions() -> list[dict]:
    log.debug("Listing %d session(s)", len(sessions))
    return [{"thread_id": tid, **data} for tid, data in sessions.items()]


@router.get("/{thread_id}/state")
async def session_state(thread_id: str) -> dict:
    if thread_id not in sessions:
        log.warning("state: unknown thread_id=%s", thread_id)
        raise HTTPException(status_code=404, detail="Session not found")

    config = {"configurable": {"thread_id": thread_id}}
    snapshot = graph.get_state(config)

    if not snapshot or not snapshot.values:
        log.debug("state: thread_id=%s has no checkpoint yet", thread_id)
        return {"thread_id": thread_id, "state": None}

    values = snapshot.values
    messages = [
        {
            "role": "human" if m.__class__.__name__ == "HumanMessage" else "ai",
            "content": m.content,
        }
        for m in values.get("messages", [])
    ]

    log.debug("state: thread_id=%s airports=%s", thread_id,
              values.get("fetch_spec", {}).get("airports", []))
    return {
        "thread_id": thread_id,
        "needs_clarification": values.get("needs_clarification", False),
        "fetch_spec": values.get("fetch_spec", {}),
        "scores": values.get("scores", {}),
        "raw_data": values.get("raw_data", {}),
        "answer": values.get("answer", ""),
        "message_count": len(messages),
        "messages": messages,
        "next_nodes": list(snapshot.next),
    }
