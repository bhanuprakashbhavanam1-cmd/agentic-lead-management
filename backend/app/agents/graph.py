from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agents.nodes.extract import make_extract_node, normalize_input_node
from app.agents.nodes.human_review import make_human_review_node
from app.agents.nodes.qualify import make_validate_node
from app.agents.nodes.route import make_branch_node, route_selector
from app.agents.nodes.score import score_node
from app.agents.providers.base import BaseAIProvider
from app.agents.providers.gemini_provider import GeminiProvider
from app.agents.providers.openai_provider import OpenAIProvider
from app.agents.state import QualificationGraphState
from app.core.config import get_settings


def get_configured_provider() -> BaseAIProvider:
    settings = get_settings()
    if settings.ai_provider == "gemini":
        return GeminiProvider(
            api_key=settings.gemini_api_key,
            model_name=settings.gemini_model,
            project_id=settings.gemini_project_id,
        )
    return OpenAIProvider(api_key=settings.openai_api_key, model_name=settings.openai_model)


def build_qualification_graph(provider: BaseAIProvider | None = None):
    active_provider = provider or get_configured_provider()
    checkpointer = MemorySaver()

    builder = StateGraph(QualificationGraphState)
    builder.add_node("normalize_input", normalize_input_node)
    builder.add_node("extract_information", make_extract_node(active_provider))
    builder.add_node("validate_output", make_validate_node(active_provider))
    builder.add_node("score_lead", score_node)
    builder.add_node("hot_route", make_branch_node("Hot Lead", active_provider))
    builder.add_node("warm_route", make_branch_node("Warm Lead", active_provider))
    builder.add_node("cold_route", make_branch_node("Cold Lead", active_provider))
    builder.add_node("human_review_route", make_human_review_node(active_provider))

    builder.add_edge(START, "normalize_input")
    builder.add_edge("normalize_input", "extract_information")
    builder.add_edge("extract_information", "validate_output")
    builder.add_edge("validate_output", "score_lead")
    builder.add_conditional_edges(
        "score_lead",
        route_selector,
        {
            "hot": "hot_route",
            "warm": "warm_route",
            "cold": "cold_route",
            "human_review": "human_review_route",
        },
    )
    builder.add_edge("hot_route", END)
    builder.add_edge("warm_route", END)
    builder.add_edge("cold_route", END)
    builder.add_edge("human_review_route", END)

    return builder.compile(checkpointer=checkpointer)
