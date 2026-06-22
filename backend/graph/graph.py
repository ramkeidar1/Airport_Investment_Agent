from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from graph.state import AgentState
from graph.utils import covered_metrics
from graph.nodes.data_parser import data_parser
from graph.nodes.aviation import aviation
from graph.nodes.scoring import deterministic_scoring
from graph.nodes.insight_gen import insight_gen
from graph.nodes.clarify import clarify
from logger import get_logger

log = get_logger("graph.router")


def route_after_parser(state: AgentState) -> str:
    """Decide the next node after data_parser runs.

    Returns:
        "clarify"   — no airports were identified; ask the user to rephrase.
        "aviation"  — at least one airport is missing data, or data is present
                      but scores haven't been computed yet.
        "insight_gen" — all requested metrics are already in state and scores exist;
                      skip fetching and go straight to explanation.
    """
    airports = state.get("fetch_spec", {}).get("airports", [])
    metrics = state.get("fetch_spec", {}).get("metrics", ["all"])
    raw_data = state.get("raw_data", {})
    has_scores = bool(state.get("scores"))

    if not airports:
        log.warning("Routing → clarify (no airports identified)")
        return "clarify"

    _ALL_METRICS = {"utilization", "growth", "delay", "long_haul"}
    requested = _ALL_METRICS if "all" in metrics else set(metrics)

    needs_fetch = any(
        requested - covered_metrics(raw_data.get(a, {}))
        for a in airports
    )

    if needs_fetch:
        log.info("Routing → aviation (missing data, airports=%s metrics=%s)", airports, metrics)
        return "aviation"

    if has_scores:
        log.info("Routing → insight_gen (all data already in state)")
        return "insight_gen"

    log.info("Routing → aviation (data present but no scores yet)")
    return "aviation"


def build_graph():
    builder = StateGraph(AgentState)

    builder.add_node("data_parser", data_parser)
    builder.add_node("aviation", aviation)
    builder.add_node("deterministic_scoring", deterministic_scoring)
    builder.add_node("insight_gen", insight_gen)
    builder.add_node("clarify", clarify)

    builder.set_entry_point("data_parser")

    builder.add_conditional_edges(
        "data_parser",
        route_after_parser,
        {
            "aviation": "aviation",
            "insight_gen": "insight_gen",
            "clarify": "clarify",
        },
    )

    builder.add_edge("clarify", END)

    builder.add_edge("aviation", "deterministic_scoring")
    builder.add_edge("deterministic_scoring", "insight_gen")
    builder.add_edge("insight_gen", END)

    checkpointer = MemorySaver()
    return builder.compile(checkpointer=checkpointer)


graph = build_graph()
