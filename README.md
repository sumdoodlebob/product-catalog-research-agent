# ATLAS — Product Catalog Research Agent

**Agent for Tool-driven Lookup and Assisted Shortlisting**

*Search intelligently. Shortlist confidently.*

Search 63 products, resolve ambiguous matches and maintain a priced shortlist in one terminal session. Built on the [aseriousco product-catalog-kit](https://github.com/aseriousco/product-catalog-kit/tree/a9a321d4316b9fcbef8e023238067de81345c207). The [original starter README](README-starter.md), catalog service, product data and fixed evaluation queries are preserved.

## Quick Start

**Supported Python version for this submission is CPython 3.14.** Tested on Windows with 3.14.0. Clone this repository or extract the entire ZIP, then open a terminal in the directory containing main.py and requirements.txt. Installation needs internet access. No API key is needed for the tests below, evaluation or saved conversations.

For a two-minute review, open the [technical write-up](reports/technical_writeup.md), [ranking results](reports/evaluation.md) and three recorded DeepSeek conversations [choosing a panel](demos/ambiguous_search.live.md), [merging quantities](demos/shortlist_state.live.md) and [handling zero quantity](demos/error_handling.live.md).

### Windows PowerShell 5.1 or later

Check that the first command prints Python 3.14.x before continuing. If python points to another version, use py -3.14 for the first two commands. Activation is unnecessary.

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe evaluate.py
.\.venv\Scripts\python.exe -X utf8 -m demos.run
```

### macOS or Linux, Bash or Zsh

Use a Python 3.14 installation that includes venv and pip.

```bash
python3.14 --version
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
.venv/bin/python -m unittest discover -v
.venv/bin/python evaluate.py
.venv/bin/python -X utf8 -m demos.run
```

Expect 54 tests discovered, 52 passed and two live tests skipped in an unconfigured environment. The evaluator rewrites reports/eval_before.json and reports/eval_after.json. Expect 10/20 keyword, 12/20 baseline and 13/20 tuned. The offline demos exercise real tools with scripted model requests and write separate Markdown files. They leave the recorded live transcripts intact. A pending deprecation warning about allowed_objects comes from the pinned checkpoint library.

## Optional live CLI

Supply your own key in the current terminal. The selected model must support Chat Completions tool calling, including follow-up tool messages. Configuration comes from environment variables. [.env.example](.env.example) is a reference, not an automatic loader. Keep credentials out of files and commits. Live calls send conversation and tool data to your chosen endpoint and may incur charges.

| LLM_PROVIDER | Key | Default model | Default API root | Verification |
|---|---|---|---|---|
| deepseek | DEEPSEEK_API_KEY | deepseek-flash | https://api.deepseek.com | Earlier live demos and offline wire checks |
| openai | OPENAI_API_KEY | gpt-4.1-mini | https://api.openai.com/v1 | Offline mock HTTP only |
| openai with custom endpoint | OPENAI_API_KEY | Set OPENAI_MODEL explicitly | Set OPENAI_BASE_URL | Offline mock HTTP only. No third-party service certified. |

If LLM_PROVIDER is unset, a configured DeepSeek key takes precedence. Explicit selection uses only that provider's key. DEEPSEEK_MODEL and DEEPSEEK_BASE_URL override DeepSeek settings. That mode sends a DeepSeek-specific thinking option. OPENAI_BASE_URL overrides the legacy OPENAI_API_BASE. Use the API root including any version prefix, without /chat/completions. Use HTTPS except for loopback development. Only use a trusted endpoint with a key issued for it.

**DeepSeek**

Windows PowerShell 5.1 or later

```powershell
$env:LLM_PROVIDER = "deepseek"
$key = Read-Host "DeepSeek API key" -AsSecureString
$env:DEEPSEEK_API_KEY = [System.Net.NetworkCredential]::new("", $key).Password
.\.venv\Scripts\python.exe main.py
```

macOS or Linux, Bash or Zsh

```bash
export LLM_PROVIDER=deepseek
printf 'DeepSeek API key (input hidden) '
stty -echo
read -r DEEPSEEK_API_KEY
stty echo
printf '\n'
export DEEPSEEK_API_KEY
.venv/bin/python main.py
```

**OpenAI or a custom Chat Completions endpoint**

For a custom provider, replace the two settings below with its model ID and API root before running. Use that provider's own key.

```powershell
$env:LLM_PROVIDER = "openai"
$env:OPENAI_MODEL = "gpt-4.1-mini"
$env:OPENAI_BASE_URL = "https://api.openai.com/v1"
$key = Read-Host "Provider API key" -AsSecureString
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new("", $key).Password
.\.venv\Scripts\python.exe main.py
```

```bash
export LLM_PROVIDER=openai
export OPENAI_MODEL=gpt-4.1-mini
export OPENAI_BASE_URL=https://api.openai.com/v1
printf 'Provider API key (input hidden) '
stty -echo
read -r OPENAI_API_KEY
stty echo
printf '\n'
export OPENAI_API_KEY
.venv/bin/python main.py
```

At the You> prompt, try "Find LED panels", "The second one", "Add three of those" and "Show my shortlist" as separate turns. Type /quit to exit. Restarting clears the session.

## Optional live tests

After exiting the CLI, run these in the same terminal. The opt-in flag enables two provider tests. Model choices can vary.

```powershell
$env:RUN_LIVE = "1"
.\.venv\Scripts\python.exe -m unittest tests.test_live -v
Remove-Item Env:RUN_LIVE
```

```bash
RUN_LIVE=1 .venv/bin/python -m unittest tests.test_live -v
```

To regenerate the live transcripts, append --live to the offline demo command. This overwrites the three *.live.md files. Call indicates a model request and Choice indicates deterministic menu selection. For the additional commands below, replace python with the virtual environment interpreter used above.

## Design and limits

DeepSeek interprets fresh searches, alternatives, rejection and cancellation through the search tool's action parameter. Fresh searches and cancellation clear exclusions. Alternatives exclude previously displayed choices only within that search. Shortlist state remains independent. Numbered and exact-name selection remain deterministic. Natural selections use model calls with Python membership validation.

- [Agent](agent/agent.py) builds one async create_agent graph. A thread ID selects an InMemorySaver checkpoint. Restarting the CLI loses history. Run one turn at a time per thread.
- [Search](agent/search.py) indexes all products once, bypassing a broken category filter. TF-IDF is lexical. Low confidence triggers a numbered menu. Reply with a number, ordinal, exact name, code or ID. Use an explicit new search to replace the menu. Complex replies may need rephrasing.
- [Middleware](agent/middleware.py) times calls on the agent.middleware logger at INFO, renders clarification and errors directly, and rejects malformed, parallel or repeated calls. It limits each turn to five tool requests. The model interprets natural requests and Python validates tool arguments. [Tools](agent/tools.py) validate IDs, quantity and cumulative stock. Unsupported price or unknown stock blocks additions. A shortlist is a snapshot, with no stock reservation.
- [State](agent/state.py) inherits the message reducer. A list adds quantity deltas, `{"replace": rows}` rebuilds the shortlist, and None or `{"replace": []}` clears it. These reset signals are internal.
- [Technical answers](reports/technical_writeup.md) · [Contract findings](reports/catalog_verification.md) · [Verification table](reports/compliance.md)

Run `python robustness_eval.py` for the 42-query raw retrieval comparison and `python -m demos.stress` with credentials for three live conversations. Tool calls and state snapshots are recorded in reports/live_stress.json. Conservative matching improves rejection of irrelevant requests at a cost to descriptive recall.

Run `python validate_search.py` for the frozen 55-query check across ten categories. [Retrieval comparison](reports/robustness_review.md) explains the limitations and records the earlier development results separately.
