from typing import Annotated
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]  # full conversation history (LangChain messages)
    fetch_spec: dict        # populated by data_parser: {airports, metrics, date_range}
    raw_data: dict          # populated by aviation: {iata → AirportRawData.model_dump()}
    scores: dict            # populated by deterministic_scoring: {iata → AirportScore.model_dump()}
    answer: str             # populated by insight_gen or clarify: the final text response
    needs_clarification: bool  # set by data_parser when no airports were identified; routes to clarify
