import re

from langchain_anthropic import ChatAnthropic

from graph.state import AgentState
from logger import get_logger
from schemas.fetch_spec import FetchSpec

log = get_logger("graph.nodes.data_parser")

IATA_RE = re.compile(r'^[A-Z]{3}$')

SYSTEM_PROMPT = """You extract airport investment query parameters from conversation history.

Rules:
- Return IATA codes only (3-letter, uppercase). e.g. BOS, LAX, JFK.
- If the user references a region ("Northeast", "Southeast", "West Coast"), expand to the major airports in that region.
- If airports have already been discussed in the conversation and the user's message does not introduce new airports or an entirely new topic, reuse the airports from the most recent assistant turn.
- If no airports have been discussed yet and none can be identified in the current message, return an empty airports list []. Do NOT use placeholders like <UNKNOWN>, N/A, or similar.
- date_range defaults to {"start_year": 2022, "end_year": 2024} unless the user specifies otherwise.
- metrics MUST be ["all"] unless the user explicitly names one of: utilization, growth, delay, long_haul. Do NOT infer metrics from context (e.g. "expansion" or "congestion" should still return ["all"]).
- If the user's intent is clearly unrelated to airport investment analysis (e.g. asking for jokes, weather, general chat, or any non-aviation topic), return an empty airports list [] even if airport codes appear in the message.
"""

llm = ChatAnthropic(model="claude-haiku-4-5-20251001").with_structured_output(FetchSpec)


async def data_parser(state: AgentState) -> dict:
    messages = state.get("messages", [])
    log.debug("data_parser: %d message(s) in history", len(messages))

    result: FetchSpec = await llm.ainvoke(
        [{"role": "system", "content": SYSTEM_PROMPT}] + messages
    )

    valid_airports = [code for code in result.airports if IATA_RE.match(code)]
    stripped = set(result.airports) - set(valid_airports)
    if stripped:
        log.warning("data_parser: stripped invalid airport codes: %s", stripped)

    log.info("data_parser: airports=%s metrics=%s", valid_airports, result.metrics)

    fetch_spec = FetchSpec(
        airports=valid_airports,
        metrics=result.metrics,
        date_range=result.date_range,
    )
    return {
        "fetch_spec": fetch_spec.model_dump(),
        "needs_clarification": False,
    }
