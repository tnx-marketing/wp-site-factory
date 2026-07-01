"""Design Studio Agent - full Cursor-parity multi-turn tool loop."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from lib import agent
from lib.agent_tools import TOOL_DEFINITIONS, execute_tool, get_tool_definitions, project_context
from lib import agent_context

ROOT = Path(__file__).resolve().parents[2]
MAX_TOOL_ROUNDS = 50
MAX_AUTO_CONTINUES = 2


def _build_system_prompt(context_scope: str, *, setting_sources: str = "all") -> str:
    scope = agent_context.normalize_scope(context_scope)
    prefix = agent_context.build_prompt_prefix(scope, setting_sources=setting_sources)
    ctx = project_context(agent_context.site_id_for_scope(scope) or "thainexus")
    tools = get_tool_definitions()
    tool_names = ", ".join(t["name"] for t in tools)
    return f"""{prefix}

## Tool inventory ({len(tools)} tools)
{tool_names}

## Live project snapshot
{ctx}
"""


def _call_anthropic(
    *,
    system: str,
    messages: list[dict[str, Any]],
    max_tokens: int = 32000,
) -> dict[str, Any]:
    agent._load_env()
    import os

    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY not set in .env")

    cfg = agent.agent_config()
    payload: dict[str, Any] = {
        "model": cfg["model"],
        "max_tokens": max_tokens,
        "system": system,
        "messages": messages,
        "tools": get_tool_definitions(),
    }

    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=600) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Anthropic API error {exc.code}: {body[:1200]}") from exc


def _tool_result(content: str, *, is_error: bool = False, tool_use_id: str = "") -> dict[str, Any]:
    block: dict[str, Any] = {"type": "tool_result", "content": content[:120000]}
    if is_error:
        block["is_error"] = True
    if tool_use_id:
        block["tool_use_id"] = tool_use_id
    return block


def _extract_text(blocks: list[dict[str, Any]]) -> str:
    return "".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()


def _run_tool_loop(
    *,
    system: str,
    history: list[dict[str, Any]],
    tool_trace: list[dict[str, Any]],
    files_changed: list[str],
    max_rounds: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str, str | None]:
    assistant_blocks: list[dict[str, Any]] = []
    stop_reason: str | None = None

    for _ in range(max_rounds):
        data = _call_anthropic(system=system, messages=history)
        assistant_blocks = data.get("content") or []
        stop_reason = data.get("stop_reason")
        history.append({"role": "assistant", "content": assistant_blocks})

        tool_uses = [b for b in assistant_blocks if b.get("type") == "tool_use"]
        if not tool_uses:
            return history, assistant_blocks, _extract_text(assistant_blocks), stop_reason

        tool_results: list[dict[str, Any]] = []
        for tu in tool_uses:
            tid = tu.get("id") or ""
            name = str(tu.get("name") or "")
            tool_input = tu.get("input") if isinstance(tu.get("input"), dict) else {}
            result_text, changed, is_error = execute_tool(name, tool_input)
            files_changed.extend(changed)
            tool_trace.append({
                "tool": name,
                "input": tool_input,
                "output_preview": result_text[:3000],
                "files_changed": changed,
                "is_error": is_error,
            })
            tool_results.append(_tool_result(result_text, is_error=is_error, tool_use_id=tid))

        history.append({"role": "user", "content": tool_results})

    reply = _extract_text(assistant_blocks) if assistant_blocks else ""
    return history, assistant_blocks, reply, stop_reason or "max_rounds"


def chat(
    *,
    message: str,
    site_id: str = "thainexus",
    context_scope: str | None = None,
    setting_sources: str = "all",
    messages: list[dict[str, Any]] | None = None,
    auto_continue: bool = True,
) -> dict[str, Any]:
    agent._load_env()
    import os

    if not os.environ.get("ANTHROPIC_API_KEY", "").strip():
        raise ValueError("ANTHROPIC_API_KEY is required for Studio Agent. Add it to .env.")

    scope = agent_context.normalize_scope(context_scope, site_id)
    history: list[dict[str, Any]] = list(messages or [])
    history.append({"role": "user", "content": message})

    system = _build_system_prompt(scope, setting_sources=setting_sources)
    tool_trace: list[dict[str, Any]] = []
    files_changed: list[str] = []
    cfg = agent.agent_config()
    total_rounds = 0
    continues = 0
    reply = ""
    stop_reason: str | None = None

    while True:
        history, _blocks, reply, stop_reason = _run_tool_loop(
            system=system,
            history=history,
            tool_trace=tool_trace,
            files_changed=files_changed,
            max_rounds=MAX_TOOL_ROUNDS,
        )
        total_rounds += MAX_TOOL_ROUNDS

        if stop_reason != "max_rounds" or not auto_continue or continues >= MAX_AUTO_CONTINUES:
            break
        if reply and not any(t.get("tool") for t in tool_trace[-3:]):
            break

        continues += 1
        history.append({"role": "user", "content": "Continue the task from where you left off. Use tools until done."})

    if stop_reason == "max_rounds" and not reply:
        reply = "Hit tool round limit. Say 'continue' and I will keep going."

    return {
        "reply": reply,
        "messages": history,
        "tool_trace": tool_trace,
        "files_changed": list(dict.fromkeys(files_changed)),
        "model": cfg["model"],
        "tool_count": len(tool_trace),
        "context_scope": scope,
        "setting_sources": setting_sources,
        "stop_reason": stop_reason,
        "auto_continues": continues,
    }
