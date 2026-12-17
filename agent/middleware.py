"""Keep clarification order and model-call measurements outside the prompt."""
import json
import logging
import re
from time import perf_counter
from uuid import uuid4

from langchain.agents.middleware import wrap_model_call
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import ValidationError
from openai import APIError

from .search import tokens

log = logging.getLogger(__name__)


class ProviderError(RuntimeError):
    """Safe to display even if the upstream error body contains credentials."""
ORDINALS = ("first", "second", "third", "fourth", "fifth")


def present(data):
    lines = [f"{i}. {p['name']} ({p['code']}, {p['id']})"
             for i, p in enumerate(data["choices"], 1)]
    return AIMessage(content="\n".join([*lines, data["question"]]))


def resolve(text, data):
    key = text.strip().casefold().rstrip(".!?")
    choices = data["choices"]
    match = re.fullmatch(r"(?:the |option )?(\d+|first|second|third|fourth|fifth)(?: one)?", key)
    if match:
        word = match[1]
        # A numeric legacy ID may also look like a position.
        if word in ORDINALS or len(word) <= 2:
            i = ORDINALS.index(word) + 1 if word in ORDINALS else int(word)
            return choices[i-1]["id"] if 1 <= i <= len(choices) else False
    ids = [p["id"] for p in choices
           if key in {p[k].strip().casefold() for k in ("id", "name", "code")}]
    if ids:
        return ids[0] if len(ids) == 1 else False
    return False if match else None


def pending_menu(request):
    previous = next(m for m in reversed(request.messages)
                    if isinstance(m, ToolMessage) and m.name == "search_products")
    return json.loads(previous.content)


def guard_call(request, call):
    """Bound one turn, including sequences of distinct read requests."""
    prior = []
    supplied_text = ""
    for message in reversed(request.messages):
        if isinstance(message, HumanMessage):
            supplied_text = message.content
            break
        if isinstance(message, AIMessage):
            prior.extend(message.tool_calls)
    repeated = any(c["name"] == call["name"] and c["args"] == call["args"] for c in prior)
    if repeated or len(prior) >= 5:
        return AIMessage(content="I stopped the lookup to avoid a loop. Please narrow your request.")
    if request.state.get("pending_ids") and call["name"] == "get_product_details":
        # Natural selection is allowed only among the current choices.
        if call["args"]["product_id"] not in request.state["pending_ids"]:
            return present(pending_menu(request))
    return None


def route(request):
    last = request.messages[-1]
    if isinstance(last, ToolMessage):
        data = json.loads(last.content)
        if data["status"] == "needs_clarification":
            return present(data)
        if data["status"] in ("error", "no_results"):
            return AIMessage(content=data["message"])
        # End the turn before a model can repeat a write or override a choice.
        if data["status"] == "added":
            item = data["item"]
            return AIMessage(content=f"Added {item['quantity']} × {item['name']} ({item['id']}).")
        if last.name == "get_product_details" and last.tool_call_id.startswith("choice_"):
            p = data["product"]
            price = "price unavailable" if p["price"] is None else f"{p['currency']} {p['price']:.2f}"
            stock = "unknown" if p["stock"] is None else p["stock"]
            return AIMessage(content=(
                f"{p['name']} ({p['id']}) — {price} per {p['uom']}, stock {stock}. "
                f"{p['description']}"
            ))
    if isinstance(last, HumanMessage) and request.state.get("pending_ids"):
        data = pending_menu(request)
        choice = resolve(last.content, data)
        if choice is False:
            return present(data)
        if choice:
            return AIMessage(content="", tool_calls=[dict(
                name="get_product_details", args={"product_id": choice}, id="choice_" + uuid4().hex
            )])


@wrap_model_call
async def catalog_policy(request, handler):
    direct = route(request)
    if direct:
        return direct
    start = perf_counter()
    try:
        response = await handler(request)
    except APIError as exc:
        status = getattr(exc, "status_code", None)
        if status in (401, 403):
            raise ProviderError("Provider denied access. Check the selected provider, API key and model permissions.") from None
        if status == 429:
            raise ProviderError("Provider rate limit or quota reached. Check your quota or retry later.") from None
        raise ProviderError("Provider request failed. Check the API base URL, connection and model tool-calling support.") from None
    except ValidationError:
        log.warning("model_error=ValidationError")
        return AIMessage(content="I couldn't validate the model response. Please try again.")
    except Exception as exc:
        log.warning("model_error=%s", type(exc).__name__)
        raise
    finally:
        log.info("model_ms=%.1f", (perf_counter() - start) * 1000)
    output = response.result[0]
    if output.invalid_tool_calls:
        return AIMessage(content="I couldn't validate the tool arguments. Please try again.")
    if len(output.tool_calls) > 1:
        return AIMessage(content="Please request one operation at a time.")
    for call in output.tool_calls:
        schemas = {t.name: t.tool_call_schema for t in request.tools}
        schema = schemas.get(call["name"])
        if schema and call["id"]:
            try:
                schema.model_validate(call["args"], strict=True, extra="forbid")
                return guard_call(request, call) or response
            except ValueError:
                pass
        return AIMessage(content="I couldn't validate the tool arguments. Please check the ID or quantity.")
    return response

