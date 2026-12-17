"""Script only the model's requests. Run real graph, middleware and tools."""
import argparse
import asyncio
import json
import logging
from pathlib import Path
from uuid import uuid4

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from agent.agent import build_agent, turn


def describe(data):
    if "product" in data:
        p = data["product"]
        return (f"{p['name']} ({p['id']}) — {p['currency']} {p['price']} per {p['uom']}, "
                f"stock {p['stock']}. {p['description']}")
    if "item" in data:
        p = data["item"]
        return f"Added {p['quantity']} × {p['name']} ({p['id']})."
    rows = [f"{p['name']} ({p['id']}) × {p['quantity']} at {p['unit_price']} = {p['line_total']}"
            for p in data["items"]]
    return "\n".join(rows + [f"Total {data['currency']} {data['total']}"])


class ScriptedModel(BaseChatModel):
    plan: list[tuple[str, dict]]

    @property
    def _llm_type(self):
        return "offline-script"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        last = messages[-1]
        if isinstance(last, ToolMessage):
            msg = AIMessage(content=describe(json.loads(last.content)))
        else:
            name, args = self.plan.pop(0)
            msg = AIMessage(content="", tool_calls=[dict(name=name, args=args, id=uuid4().hex)])
        return ChatResult(generations=[ChatGeneration(message=msg)])


def detail(pid):
    return ("get_product_details", {"product_id": pid})


def add(pid, quantity):
    return ("add_to_shortlist", {"product_id": pid, "quantity": quantity})


CASES = {
    "ambiguous_search": [
        ("Find an LED panel.", ("search_products", {"query": "LED panel"})),
        ("The second one.", None),
    ],
    "shortlist_state": [
        ("Show P-0001.", detail("P-0001")),
        ("Show P-0004.", detail("P-0004")),
        ("Add 2 of P-0001.", add("P-0001", 2)),
        ("Add 3 of P-0004.", add("P-0004", 3)),
        ("Add another 4 of P-0001.", add("P-0001", 4)),
        ("Show my shortlist.", ("get_shortlist", {})),
    ],
    "error_handling": [
        ("Show P-0001.", detail("P-0001")),
        ("Add one.", add("P-0001", 1)),
        ("Add zero more.", add("P-0001", 0)),
        ("Show my shortlist.", ("get_shortlist", {})),
    ],
}


async def run(live=False):
    if live:
        from main import live_model
        logger = logging.getLogger("agent.middleware")
        logger.setLevel(logging.INFO)
        logger.addHandler(logging.StreamHandler())

    for name, steps in CASES.items():
        model = live_model() if live else ScriptedModel(plan=[call for _, call in steps if call])
        graph = build_agent(model)
        heading = (f"Live run using {model.model_name}." if live else
                   "Offline replay with a scripted model and real graph and tools. No live LLM.")
        lines = [heading, "", "```"]
        size = 0
        for text, _ in steps:
            lines.append("User> " + text)
            messages = (await turn(graph, text, name))["messages"]
            for m in messages[size:]:
                if isinstance(m, AIMessage):
                    for call in m.tool_calls:
                        source = "Choice" if call["id"].startswith("choice_") else "Call"
                        lines.append(f"{source}> {call['name']} {json.dumps(call['args'])}")
                    if m.content:
                        lines.append("Agent> " + m.content)
                if isinstance(m, ToolMessage):
                    lines.append("Result> " + json.loads(m.content)["status"])
            size = len(messages)
        output = "\n".join([*lines, "```", ""])
        print(output)
        filename = name + (".live.md" if live else ".md")
        Path(__file__).with_name(filename).write_text(output, encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Send demo turns to the configured model")
    asyncio.run(run(parser.parse_args().live))

