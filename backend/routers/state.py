"""Shared in-memory stores for the router layer.

sessions  — maps thread_id → {name: str, messages: list[dict]} for all active sessions.
sse_queue — single process-wide queue that multiplexes SSE events for all connected
            browser clients; each event carries a thread_id so clients can filter.
"""
import asyncio

sessions: dict[str, dict] = {}
sse_queue: asyncio.Queue = asyncio.Queue()
