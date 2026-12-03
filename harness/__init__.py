"""Friday's production agent harness -- the ONE tool-use loop every model
runs through (Gemini, Groq, Mistral and every "+ Add Model" connection).

    from harness import run, RunConfig, Budget
    result = run(RunConfig(system=..., prompt=..., plan=[entry, ...]))

Modules:
  loop.py      the loop, canonical history, budgets, failover, endings
  adapters.py  one adapter per wire dialect (OpenAI-compatible, Gemini,
               Anthropic), native tools first, text-markup fallback
  markup.py    text-level tool-call dialects (DSML, <tool_call>, pipes, ...)
               and the stripper that keeps markup out of the chat
  registry.py  tool specs, risk tags, per-tool timeouts, execution through
               agent_tools.call_tool
  approval.py  go-ahead for irreversible tools
  context.py   result shrinking + folding to stay inside the window
  trace.py     JSONL trace per run
"""
from . import tool_packs  # noqa: F401
from .adapters import CONNECTIVITY_ERROR_TAG, ProviderError, Stopped  # noqa: F401
from .loop import (Budget, Harness, History, RunConfig, RunResult,  # noqa: F401
                   all_connectivity, run, transcript_summary)
