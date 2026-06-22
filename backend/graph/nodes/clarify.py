from langchain_core.messages import AIMessage

from graph.state import AgentState
from logger import get_logger

log = get_logger("graph.nodes.clarify")

CLARIFICATION_MESSAGE = (
    "I couldn't identify any airports in your message. "
    "Please specify which airports you'd like me to analyze (e.g. BOS, LAX, JFK)."
)


async def clarify(state: AgentState) -> dict:
    log.warning("clarify: no airports extracted — requesting clarification")
    return {
        "needs_clarification": True,
        "answer": CLARIFICATION_MESSAGE,
        "messages": [AIMessage(content=CLARIFICATION_MESSAGE)],
    }
