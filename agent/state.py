"""Thread-local catalog state. Only the shortlist supports additive writes."""

from typing import Annotated, Any, NotRequired

from langchain.agents import AgentState as BaseAgentState

Product = dict[str, Any]


def add_shortlist_items(
    current: list[Product] | None,
    update: list[Product] | dict[str, list[Product]] | None,
) -> list[Product]:
    """Merge quantities by ID in insertion order. None clears, {"replace": rows} resets."""
    if update is None:
        return []
    if isinstance(update, dict):
        current, update = [], update["replace"]
    merged = {}
    for row in [*(current or []), *update]:
        product_id = row["id"]
        if product_id in merged:
            merged[product_id]["quantity"] += row["quantity"]
        else:
            merged[product_id] = row.copy()
    return list(merged.values())


class AgentState(BaseAgentState):
    # BaseAgentState supplies messages with LangGraph's add_messages reducer.
    selected_product: NotRequired[Product | None]
    shortlist: Annotated[list[Product] | None, add_shortlist_items]
    pending_ids: NotRequired[list[str]]
    search_query: NotRequired[str]
    rejected_ids: NotRequired[list[str]]
    verified_ids: NotRequired[list[str]]
