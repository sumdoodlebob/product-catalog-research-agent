import asyncio
import os
from urllib.parse import urlsplit

from langchain_openai import ChatOpenAI

from agent.agent import build_agent, turn
from agent.middleware import ProviderError


def live_model():
    provider = os.getenv("LLM_PROVIDER", "").strip().upper()
    if not provider and not (os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY")):
        raise SystemExit("Set DEEPSEEK_API_KEY or OPENAI_API_KEY, or run python -m demos.run offline.")
    provider = provider or ("DEEPSEEK" if os.getenv("DEEPSEEK_API_KEY") else "OPENAI")
    if provider not in {"OPENAI", "DEEPSEEK"}:
        raise SystemExit("Set LLM_PROVIDER to openai or deepseek.")
    deepseek = provider == "DEEPSEEK"
    key = os.getenv(provider + "_API_KEY", "").strip()
    if not key or not key.isascii() or not key.isprintable() or " " in key:
        raise SystemExit(f"Set a valid {provider}_API_KEY without whitespace.")
    model = os.getenv(provider + "_MODEL", "deepseek-flash" if deepseek else "gpt-4.1-mini").strip()
    if not model:
        raise SystemExit(f"Set {provider}_MODEL to a tool-calling model name.")
    default = "https://api.deepseek.com" if deepseek else os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")
    base = os.getenv(provider + "_BASE_URL", default).strip().rstrip("/")
    try:
        url = urlsplit(base)
        local = url.hostname in {"localhost", "127.0.0.1", "::1"}
        if (not url.hostname or url.port == 0 or url.username is not None or url.query or
                url.fragment or any(c.isspace() for c in base) or "\\" in base or
                not (url.scheme == "https" or (local and url.scheme == "http")) or
                url.path.endswith("/chat/completions")):
            raise ValueError
    except ValueError:
        raise SystemExit(f"Set {provider}_BASE_URL to an HTTPS API root without credentials, query or /chat/completions. Localhost may use HTTP.") from None
    try:
        return ChatOpenAI(model=model, api_key=key, base_url=base,
                          extra_body={"thinking": {"type": "disabled"}} if deepseek else None,
                          temperature=0, timeout=30, max_retries=1)
    except ValueError:
        raise SystemExit(f"Check {provider}_MODEL and {provider}_BASE_URL.") from None


async def main():
    graph = build_agent(live_model())
    print("\nATLAS | Agent for Tool-driven Lookup and Assisted Shortlisting")
    print("Search intelligently. Shortlist confidently.\n")
    print("ATLAS> Hi, I'm ATLAS. What product are you looking for? Type /quit to exit.")
    while True:
        try:
            text = input("You> ").strip()
        except EOFError:
            return
        if text == "/quit":
            return
        if text:
            try:
                state = await turn(graph, text)
            except ProviderError as exc:
                raise SystemExit(str(exc)) from None
            print("ATLAS>", state["messages"][-1].content)


if __name__ == "__main__":
    asyncio.run(main())
