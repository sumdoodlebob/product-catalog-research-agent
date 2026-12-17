"""Catalog tools. Command updates include the exact JSON the model sees."""

import asyncio
import json
from decimal import Decimal
from typing import Annotated, Any, Literal

from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolCallId, tool
from langgraph.prebuilt import InjectedState
from langgraph.types import Command

from pydantic import WithJsonSchema

from catalog import CatalogService, ProductNotFound

from .search import SearchIndex
from .state import AgentState, Product

catalog = CatalogService()
index = SearchIndex(catalog.all_products())
State = Annotated[dict, InjectedState]
Quantity = Annotated[Any, WithJsonSchema({"type": "integer", "minimum": 1})]
CallId = Annotated[str, InjectedToolCallId]
LIMIT = 2000


def encode(body: dict) -> str:
    return json.dumps(body, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def reply(call_id: str, body: dict, **changes: Any) -> Command:
    content = encode(body)
    if len(content) > LIMIT:
        # Fail closed if even essential fields of a future record exceed the budget.
        reset = {"pending_ids": [], "selected_product": None} if "pending_ids" in changes else {}
        return reply(call_id, {"status": "error", "message": "The catalog record is too large to display safely."}, **reset)
    message = ToolMessage(content=content, tool_call_id=call_id)
    return Command(update={"messages": [message], **changes})


def error(call_id: str, message: str) -> Command:
    return reply(call_id, {"status": "error", "message": message})


def select(call_id: str, state: AgentState, row: Product, **metadata: Any) -> Command:
    product = row.copy()
    body = {"product": product, **metadata}
    if len(encode(body)) > LIMIT:
        body["description_truncated"] = True
        description = row["description"]
        # Measure escaped JSON, not the original text. Keep the longest fitting prefix.
        low, high = 0, min(len(description), LIMIT)
        while low < high:
            mid = (low + high + 1) // 2
            product["description"] = description[:mid] + "…"
            if len(encode(body)) <= LIMIT:
                low = mid
            else:
                high = mid - 1
        product["description"] = description[:low] + "…"
    verified = sorted(set(state.get("verified_ids", [])) | {row["id"]})
    return reply(call_id, body, selected_product=row, verified_ids=verified, pending_ids=[], search_query="", rejected_ids=[])


@tool
async def search_products(query: str, state: State, call_id: CallId, action: Literal["fresh", "more", "reject", "cancel"] = "fresh") -> Command:
    """Discover products. fresh resets exclusions. more checks other matches for
    the stored query. Use reject for a negative reply with no request.
    Use more for a request to find alternatives without naming a new target.
    A replacement product always takes priority: use fresh alone.
    For more/reject/cancel pass query="" (the saved query is used).
    This is a strict lexical search. When the user describes only a task,
    query with just the common product noun, omitting activity and context.
    For a named product keep all explicit specifications.
    """
    rejected = set(state.get("rejected_ids", []))
    if action == "fresh":
        rejected = set()
    elif action == "cancel":
        return reply(call_id, {"status": "no_results", "message": "Search cancelled."},
                     pending_ids=[], selected_product=None, rejected_ids=[], search_query="")
    else:
        rejected.update(state.get("pending_ids", []))
        query = state.get("search_query", "")
        if action == "reject":
            return reply(call_id, {"status": "no_results", "message":
                         "Those choices are dismissed. I can check for other matches or start a new search."},
                         pending_ids=[], selected_product=None, rejected_ids=sorted(rejected))
        if not query:
            return reply(call_id, {"status": "no_results", "message": "What would you like to search for?"},
                         pending_ids=[], selected_product=None)
    working = dict(state, rejected_ids=sorted(rejected), search_query=query)
    hits, confident = await asyncio.to_thread(index.rank, query)
    if rejected:
        confident = confident and bool(hits) and hits[0][0]["id"] not in rejected
        hits = [(row, score) for row, score in hits if row["id"] not in rejected]
        if not hits:
            return reply(call_id, {"status": "no_results", "message":
                         "I found no additional matches for that search. Try a different name or code."},
                         pending_ids=[], selected_product=None, rejected_ids=sorted(rejected), search_query=query)
    if confident and hits:
        row, score = hits[0]
        return select(call_id, working, row, status="selected", score=round(score, 4))
    if hits:
        choices = [
            {"id": row["id"], "name": row["name"], "code": row["code"].strip(),
             "score": round(score, 4)}
            for row, score in hits[:5]
        ]
        body = {
            "status": "needs_clarification",
            "choices": choices,
            "question": "Which product did you mean? Reply with its option number or name.",
        }
    else:
        choices = []
        body = {"status": "no_results", "message": "No match found. Try a shorter name or a product code."}
    return reply(call_id, body, pending_ids=[c["id"] for c in choices],
                 search_query=query if choices else "", rejected_ids=sorted(rejected), selected_product=None)


@tool
def get_product_details(product_id: str, state: State, call_id: CallId) -> Command:
    """Look up a product by ID. During clarification choose only a listed ID."""
    pending = state.get("pending_ids")
    if pending and product_id not in pending:
        return error(call_id, "Please choose a listed product or start a new search.")
    try:
        row = catalog.get_product(product_id)
    except ProductNotFound:
        return error(call_id, "Product not found. Check the ID or search by name.")
    return select(call_id, state, row, status="ok")


@tool
def add_to_shortlist(product_id: str, quantity: Quantity, state: State, call_id: CallId) -> Command:
    """Add a previously verified product ID. Quantity must be a positive integer."""
    if state.get("pending_ids"):
        return error(call_id, "Please resolve the current product choice before adding an item.")
    # Accept raw JSON here so coercion cannot turn true, "1" or 1.0 into an integer.
    if type(quantity) is not int or quantity <= 0:
        return error(call_id, "Quantity must be a positive whole number.")
    if product_id not in state.get("verified_ids", []):
        return error(call_id, "Please find and confirm that product before adding it.")
    try:
        row = catalog.get_product(product_id)
    except ProductNotFound:
        return error(call_id, "That product is no longer available.")
    if row["price"] is None or row["currency"] != "MYR":
        return error(call_id, "No MYR price is available for this product.")
    if row["stock"] is None:
        return error(call_id, "Stock is unknown for this product.")
    current = sum(item["quantity"] for item in state.get("shortlist") or []
                  if item["id"] == product_id)
    if current + quantity > row["stock"]:
        return error(call_id, "That would exceed available stock.")
    item = {
        "id": product_id, "name": row["name"], "quantity": quantity,
        "unit_price": format(Decimal(str(row["price"])), ".2f"),
    }
    return reply(call_id, {"status": "added", "item": item}, shortlist=[item])


@tool
def get_shortlist(state: State, call_id: CallId) -> Command:
    """Show saved products and total in MYR without fetching fresh prices."""
    items = []
    total = Decimal("0")
    for item in state.get("shortlist") or []:
        amount = Decimal(item["unit_price"]) * item["quantity"]
        total += amount
        items.append({**item, "line_total": format(amount, ".2f")})
    body = {
        "status": "ok", "items": items, "total": format(total, ".2f"),
        "currency": "MYR", "omitted": 0,
    }
    if not items:
        body["message"] = "Your shortlist is empty."
    while items and len(encode(body)) > LIMIT:
        items.pop()
        body["omitted"] += 1
    return reply(call_id, body)


TOOLS = [search_products, get_product_details, add_to_shortlist, get_shortlist]

