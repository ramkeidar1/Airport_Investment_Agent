import json

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import AIMessage, SystemMessage

from graph.state import AgentState
from logger import get_logger

log = get_logger("graph.nodes.insight_gen")

SYSTEM_PROMPT = """You are an airport investment analyst assistant. You explain investment opportunity scores to analysts in clear, precise language.

You will receive:
- The conversation history
- A SCORES block: per-airport KPI sub-scores (0–100 each), weighted contributions, and a display_score (0–10)
- A RAW_DATA block: the underlying data points used to compute those scores

Your job:
1. Rank airports by display_score (highest first)
2. For each airport reference specific numbers — sub-scores, weighted_contributions, raw passenger counts, delay minutes
3. If partial=true for an airport, note which sources were missing and flag the score as an estimate
4. For "unmet demand" questions: explain that high utilization + high delay = suppressed demand. The gap between current ops and declared capacity is the best available proxy.
5. For follow-up questions ("Why is X ranked first?", "Compare X and Y"), answer in context of prior conversation — do not re-rank unless asked

Be concise. Use numbers. No filler phrases. Do NOT render markdown tables — a structured scores table is already shown to the user separately.
"""

llm = ChatAnthropic(model="claude-sonnet-4-6")


async def insight_gen(state: AgentState) -> dict:
    messages = state.get("messages", [])
    scores = state.get("scores", {})
    raw_data = state.get("raw_data", {})
    scored_airports = list(scores.keys())
    partial_airports = [k for k, v in scores.items() if v.get("partial")]

    log.info("insight_gen: airports=%s", scored_airports)
    if partial_airports:
        log.warning("insight_gen: partial data for %s", partial_airports)

    context = (
        f"SCORES:\n{json.dumps(scores, indent=2)}\n\n"
        f"RAW_DATA:\n{json.dumps(raw_data, indent=2)}"
    )

    result = await llm.ainvoke(
        [SystemMessage(content=SYSTEM_PROMPT + "\n\n" + context)] + messages
    )
    answer = result.content

    log.info("insight_gen: answer ready (%d chars)", len(answer))
    return {"answer": answer, "messages": [AIMessage(content=answer)]}
