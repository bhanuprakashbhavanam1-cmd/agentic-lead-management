from app.agents.nodes.route import make_branch_node
from app.agents.providers.base import BaseAIProvider


def make_human_review_node(provider: BaseAIProvider):
    return make_branch_node("Human Review", provider)
