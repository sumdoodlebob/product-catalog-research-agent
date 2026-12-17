"""Opt-in real-provider stress conversations, with assertions on state."""
import asyncio
import json
from pathlib import Path

from agent.agent import build_agent, turn
from main import live_model

CASES = [
 ["Do you sell LED panels?", "Neither appeals to me, could you show other options?",
  "Actually I need some cable instead", "Forget that, return to LED panels", "the second one",
  "Please put three of that in my shortlist", "What is my total?"],
 ["Show me some led pannels", "I don't want any of those", "yes, other options please",
  "Let's abandon this search", "I need a 2.5mm PVC cable", "Show my shortlist"],
 ["Show me products for recessed ceiling lighting", "Switch to hand tools, a screwdriver please",
  "Find me a Lamborghini", "Find me something to eat", "Do you have copper cables?"],
]


async def run():
    rows = []
    for index, steps in enumerate(CASES):
        graph = build_agent(live_model())
        seen = 0
        conversation = []
        for text in steps:
            state = await turn(graph, text)
            messages = []
            for m in state["messages"][seen:]:
                messages.append({"role": m.type, "content": m.content,
                                 "calls": getattr(m, "tool_calls", [])})
            seen = len(state["messages"])
            conversation.append({"user": text, "messages": messages,
                                 "pending": state.get("pending_ids"),
                                 "rejected": state.get("rejected_ids"),
                                 "shortlist": state.get("shortlist")})
        rows.append(conversation)
    Path("reports/live_stress.json").write_text(json.dumps(rows, indent=2), encoding="utf8")
    for row in rows:
        for t in row:
            print(t["user"], "=>", t["messages"][-1]["content"], "STATE",t["pending"],t["rejected"])
    assert rows[0][3]["pending"] and not rows[0][3]["rejected"]
    assert rows[0][5]["shortlist"][0]["quantity"] == 3
    assert not rows[1][3]["pending"] and not rows[1][3]["rejected"]
    assert rows[1][-1]["shortlist"] in (None, [])
    print("State assertions passed")


if __name__ == "__main__":
    asyncio.run(run())
