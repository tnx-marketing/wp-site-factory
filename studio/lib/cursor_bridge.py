"""Bridge Design Studio to the real Cursor agent (local SDK or Cloud Agents API)."""

from __future__ import annotations

import base64
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Iterator

from lib import agent_context

ROOT = Path(__file__).resolve().parents[2]
API_BASE = "https://api.cursor.com"


class CursorBridgeError(RuntimeError):
    pass


class CursorApiError(CursorBridgeError):
    def __init__(self, status: int, code: str, message: str, *, raw: str = "") -> None:
        self.status = status
        self.code = code
        super().__init__(message)
        self.raw = raw


def _load_env() -> None:
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and val:
            os.environ.setdefault(key, val)


def api_key() -> str:
    _load_env()
    key = os.environ.get("CURSOR_API_KEY", "").strip()
    if not key:
        raise CursorBridgeError(
            "CURSOR_API_KEY not set. Get one at https://cursor.com/dashboard → Integrations → API Keys"
        )
    return key


def runtime_mode() -> str:
    _load_env()
    return (os.environ.get("CURSOR_AGENT_RUNTIME") or "auto").strip().lower()


def github_ref() -> str:
    _load_env()
    explicit = (os.environ.get("CURSOR_GITHUB_REF") or "").strip()
    if explicit:
        return explicit
    try:
        import subprocess

        for args in (
            ["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"],
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
        ):
            proc = subprocess.run(
                args,
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=5,
            )
            if proc.returncode != 0:
                continue
            branch = proc.stdout.strip()
            if branch.startswith("origin/"):
                branch = branch[7:]
            if branch and branch != "HEAD":
                return branch
    except Exception:
        pass
    return "master"


def github_repo() -> str:
    _load_env()
    return (os.environ.get("CURSOR_GITHUB_REPO") or "https://github.com/tnx-marketing/wp-site-factory").strip()


def _basic_auth_header(key: str) -> str:
    token = base64.b64encode(f"{key}:".encode()).decode()
    return f"Basic {token}"


def _api_request(
    method: str,
    path: str,
    *,
    body: dict | None = None,
    accept: str = "application/json",
    timeout: int = 120,
) -> tuple[int, Any]:
    key = api_key()
    url = f"{API_BASE}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Authorization": _basic_auth_header(key),
            "Content-Type": "application/json",
            "Accept": accept,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            if accept == "text/event-stream":
                return resp.status, raw.decode("utf-8", errors="replace")
            if not raw:
                return resp.status, {}
            return resp.status, json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        code = ""
        message = err_body[:1200]
        try:
            payload = json.loads(err_body)
            err = payload.get("error") or {}
            code = str(err.get("code") or "")
            message = str(err.get("message") or message)
        except json.JSONDecodeError:
            pass
        raise CursorApiError(exc.code, code, message, raw=err_body[:1200]) from exc


def load_mcp_servers_api() -> list[dict[str, Any]]:
    """Convert .cursor/mcp.json to Cloud Agents API mcpServers array."""
    path = ROOT / ".cursor" / "mcp.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text())
    servers: list[dict[str, Any]] = []
    for name, cfg in (data.get("mcpServers") or {}).items():
        if cfg.get("url"):
            entry: dict[str, Any] = {"name": name, "type": "http", "url": cfg["url"]}
            if cfg.get("headers"):
                entry["headers"] = cfg["headers"]
            servers.append(entry)
        elif cfg.get("command"):
            servers.append({
                "name": name,
                "type": "stdio",
                "command": cfg["command"],
                "args": cfg.get("args") or [],
                "env": cfg.get("env") or {},
            })
    return servers


def _prompt(message: str, *, context_scope: str, setting_sources: str) -> str:
    return agent_context.build_prompt_prefix(context_scope, setting_sources=setting_sources) + message


def _serialize_sdk_message(msg: Any) -> dict[str, Any]:
    t = getattr(msg, "type", "unknown")
    out: dict[str, Any] = {"type": t}
    if t == "assistant":
        parts = []
        for block in getattr(msg.message, "content", []) or []:
            if getattr(block, "type", None) == "text":
                parts.append(getattr(block, "text", ""))
        out["text"] = "".join(parts)
    elif t == "tool_call":
        out["name"] = getattr(msg, "name", "")
        out["status"] = getattr(msg, "status", "")
    elif t == "thinking":
        out["text"] = getattr(msg, "text", "")
    elif t == "status":
        out["status"] = getattr(msg, "status", "")
    return out


def _chat_local_sdk(
    message: str,
    *,
    context_scope: str,
    setting_sources: str,
    cursor_agent_id: str | None,
) -> dict[str, Any]:
    try:
        from cursor_sdk import Agent, AgentOptions, LocalAgentOptions
    except ImportError as exc:
        raise CursorBridgeError(
            "cursor-sdk not installed. Run: pip install cursor-sdk"
        ) from exc

    key = api_key()
    mcp = load_mcp_servers_api()
    mcp_inline = {}
    for s in mcp:
        name = s["name"]
        if s.get("type") == "stdio":
            from cursor_sdk import StdioMcpServerConfig

            mcp_inline[name] = StdioMcpServerConfig(
                command=s["command"],
                args=s.get("args") or [],
                env=s.get("env") or {},
            )
        else:
            from cursor_sdk import HttpMcpServerConfig

            mcp_inline[name] = HttpMcpServerConfig(url=s["url"], headers=s.get("headers"))

    opts = AgentOptions(
        api_key=key,
        model=os.environ.get("CURSOR_AGENT_MODEL") or "auto",
        mcp_servers=mcp_inline or None,
    )
    prompt = _prompt(message, context_scope=context_scope, setting_sources=setting_sources)
    sources = agent_context.setting_sources_list(setting_sources)

    if cursor_agent_id:
        agent = Agent.resume(cursor_agent_id, opts)
    else:
        agent = Agent.create(
            AgentOptions(
                api_key=key,
                model=os.environ.get("CURSOR_AGENT_MODEL") or "auto",
                local=LocalAgentOptions(
                    cwd=str(ROOT),
                    setting_sources=sources or None,
                ),
                mcp_servers=mcp_inline or None,
            )
        )

    events: list[dict[str, Any]] = []
    tool_trace: list[dict[str, Any]] = []
    reply_parts: list[str] = []

    try:
        send_kwargs: dict[str, Any] = {}
        if cursor_agent_id:
            send_kwargs["local"] = {"force": True}
        run = agent.send(prompt, **send_kwargs)
        for msg in run.messages():
            evt = _serialize_sdk_message(msg)
            events.append(evt)
            if evt.get("type") == "assistant" and evt.get("text"):
                reply_parts.append(evt["text"])
            if evt.get("type") == "tool_call":
                tool_trace.append({
                    "tool": evt.get("name") or "tool",
                    "input": {},
                    "output_preview": str(evt.get("status") or ""),
                    "files_changed": [],
                })
        result = run.wait()
        reply = result.result or "".join(reply_parts)
        git_info = None
        if result.git:
            git_info = {
                "branch": getattr(result.git, "branch", None),
                "repo": getattr(result.git, "repo", None),
            }
        return {
            "engine": "cursor-local",
            "context_scope": context_scope,
            "setting_sources": setting_sources,
            "cursor_agent_id": agent.agent_id,
            "run_id": run.id,
            "reply": reply,
            "status": result.status,
            "events": events,
            "tool_trace": tool_trace,
            "git": git_info,
            "cursor_url": f"cursor://agent/{agent.agent_id}" if agent.agent_id else None,
        }
    finally:
        agent.close()


def _create_cloud_agent(message: str, *, context_scope: str, setting_sources: str) -> dict[str, Any]:
    body: dict[str, Any] = {
        "prompt": {"text": _prompt(message, context_scope=context_scope, setting_sources=setting_sources)},
        "model": {"id": os.environ.get("CURSOR_AGENT_MODEL") or "auto"},
        "repos": [{"url": github_repo(), "startingRef": github_ref()}],
        "workOnCurrentBranch": os.environ.get("CURSOR_WORK_ON_BRANCH", "false").lower() == "true",
        "autoCreatePR": os.environ.get("CURSOR_AUTO_PR", "false").lower() == "true",
    }
    mcp = load_mcp_servers_api()
    if mcp:
        body["mcpServers"] = mcp
    _, data = _api_request("POST", "/v1/agents", body=body, timeout=180)
    return data


# Serialize cloud agent I/O per agent id (only one active run allowed).
_agent_io_locks: dict[str, threading.Lock] = {}
_agent_io_registry = threading.Lock()


def _agent_io_lock(agent_id: str | None) -> threading.Lock:
    key = agent_id or "__new__"
    with _agent_io_registry:
        if key not in _agent_io_locks:
            _agent_io_locks[key] = threading.Lock()
        return _agent_io_locks[key]


def _run_status_active(status: str) -> bool:
    return (status or "").upper() in ("CREATING", "RUNNING")


def _fetch_agent(agent_id: str) -> dict[str, Any]:
    _, data = _api_request("GET", f"/v1/agents/{agent_id}", timeout=60)
    return data.get("agent") or data


def _fetch_run(agent_id: str, run_id: str) -> dict[str, Any]:
    _, data = _api_request("GET", f"/v1/agents/{agent_id}/runs/{run_id}", timeout=60)
    return data.get("run") or data


def _emit_status(on_event: Callable[[dict[str, Any]], None] | None, message: str) -> None:
    if on_event:
        on_event({"type": "status", "data": {"status": message}})


def _release_agent_busy(
    agent_id: str,
    *,
    on_event: Callable[[dict[str, Any]], None] | None = None,
    wait_seconds: float = 45.0,
) -> None:
    """Wait for the active cloud run to finish, or cancel it if stuck."""
    _emit_status(on_event, "Previous run still active. Waiting for it to finish…")
    agent = _fetch_agent(agent_id)
    run_id = str(agent.get("latestRunId") or "")
    if not run_id:
        return

    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        run = _fetch_run(agent_id, run_id)
        if not _run_status_active(str(run.get("status") or "")):
            return
        time.sleep(2.0)

    _emit_status(on_event, "Cancelling stuck run and starting your new request…")
    try:
        _api_request("POST", f"/v1/agents/{agent_id}/runs/{run_id}/cancel", timeout=60)
    except CursorApiError as exc:
        if exc.code != "run_not_cancellable":
            raise

    for _ in range(12):
        run = _fetch_run(agent_id, run_id)
        if not _run_status_active(str(run.get("status") or "")):
            return
        time.sleep(1.0)


def _create_cloud_run(
    agent_id: str,
    message: str,
    *,
    context_scope: str,
    setting_sources: str,
    on_event: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "prompt": {"text": _prompt(message, context_scope=context_scope, setting_sources=setting_sources)},
    }
    mcp = load_mcp_servers_api()
    if mcp:
        body["mcpServers"] = mcp

    for attempt in range(2):
        try:
            _, data = _api_request("POST", f"/v1/agents/{agent_id}/runs", body=body, timeout=180)
            return data
        except CursorApiError as exc:
            if exc.code == "agent_busy" and attempt == 0:
                _release_agent_busy(agent_id, on_event=on_event)
                continue
            raise CursorBridgeError(exc.args[0]) from exc
    raise CursorBridgeError("Could not start Cursor run after resolving agent_busy")


def _parse_sse_chunk(raw: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    event_type = "message"
    data_lines: list[str] = []
    for line in raw.splitlines():
        if line.startswith("event:"):
            event_type = line[6:].strip()
        elif line.startswith("data:"):
            data_lines.append(line[5:].strip())
        elif line == "" and data_lines:
            try:
                payload = json.loads("\n".join(data_lines))
            except json.JSONDecodeError:
                payload = {"raw": "\n".join(data_lines)}
            events.append({"type": event_type, "data": payload})
            data_lines = []
            event_type = "message"
    if data_lines:
        try:
            payload = json.loads("\n".join(data_lines))
        except json.JSONDecodeError:
            payload = {"raw": "\n".join(data_lines)}
        events.append({"type": event_type, "data": payload})
    return events


def _stream_cloud_run(agent_id: str, run_id: str) -> Iterator[dict[str, Any]]:
    key = api_key()
    url = f"{API_BASE}/v1/agents/{agent_id}/runs/{run_id}/stream"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": _basic_auth_header(key),
            "Accept": "text/event-stream",
        },
    )
    with urllib.request.urlopen(req, timeout=600) as resp:
        buffer = ""
        while True:
            chunk = resp.read(4096)
            if not chunk:
                break
            buffer += chunk.decode("utf-8", errors="replace")
            while "\n\n" in buffer:
                block, buffer = buffer.split("\n\n", 1)
                for evt in _parse_sse_chunk(block + "\n\n"):
                    yield evt
                    if evt.get("type") in ("done", "result", "error"):
                        return


def _wait_cloud_run(agent_id: str, run_id: str, *, poll_seconds: float = 2.0, max_wait: int = 600) -> dict[str, Any]:
    """Poll run status until terminal, collecting stream events."""
    events: list[dict[str, Any]] = []
    tool_trace: list[dict[str, Any]] = []
    reply_parts: list[str] = []
    deadline = time.time() + max_wait

    try:
        for evt in _stream_cloud_run(agent_id, run_id):
            events.append(evt)
            et = evt.get("type")
            data = evt.get("data") or {}
            if et == "assistant" and data.get("text"):
                reply_parts.append(data["text"])
            if et == "tool_call":
                tool_trace.append({
                    "tool": data.get("name") or "tool",
                    "input": data.get("args") or {},
                    "output_preview": str(data.get("result") or data.get("status") or "")[:2000],
                    "files_changed": [],
                })
            if et == "result":
                return {
                    "status": data.get("status", "FINISHED"),
                    "reply": data.get("text") or "".join(reply_parts),
                    "events": events,
                    "tool_trace": tool_trace,
                    "git": data.get("git"),
                    "duration_ms": data.get("durationMs"),
                }
            if et == "error":
                raise CursorBridgeError(data.get("message") or "Cursor stream error")
    except urllib.error.HTTPError as exc:
        if exc.code != 410:
            raise
        # stream expired - fall through to poll

    while time.time() < deadline:
        _, data = _api_request("GET", f"/v1/agents/{agent_id}/runs/{run_id}", timeout=60)
        run = data.get("run") or data
        status = (run.get("status") or "").upper()
        if status in ("FINISHED", "ERROR", "CANCELLED", "EXPIRED"):
            _, full = _api_request("GET", f"/v1/agents/{agent_id}/runs/{run_id}", timeout=60)
            run = full.get("run") or full
            return {
                "status": status,
                "reply": run.get("result") or "".join(reply_parts) or f"Run {status.lower()}",
                "events": events,
                "tool_trace": tool_trace,
                "git": run.get("git"),
            }
        time.sleep(poll_seconds)

    raise CursorBridgeError("Timed out waiting for Cursor cloud run")


def _chat_cloud(
    message: str,
    *,
    context_scope: str,
    setting_sources: str,
    cursor_agent_id: str | None,
    on_event: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    if cursor_agent_id:
        lock = _agent_io_lock(cursor_agent_id)
        lock.acquire()
        try:
            created = _create_cloud_run(
                cursor_agent_id,
                message,
                context_scope=context_scope,
                setting_sources=setting_sources,
                on_event=on_event,
            )
            run = created.get("run") or created
            agent_id = cursor_agent_id
            run_id = run.get("id") or created.get("latestRunId") or ""
            if not run_id:
                raise CursorBridgeError(f"Unexpected Cursor create response: {json.dumps(created)[:500]}")

            outcome = _wait_cloud_run(agent_id, run_id)
            return {
                "engine": "cursor-cloud",
                "context_scope": context_scope,
                "setting_sources": setting_sources,
                "cursor_agent_id": agent_id,
                "run_id": run_id,
                "reply": outcome.get("reply") or "",
                "status": outcome.get("status"),
                "events": outcome.get("events") or [],
                "tool_trace": outcome.get("tool_trace") or [],
                "git": outcome.get("git"),
                "cursor_url": f"https://cursor.com/agents/{agent_id}",
            }
        finally:
            lock.release()

    created = _create_cloud_agent(message, context_scope=context_scope, setting_sources=setting_sources)
    agent = created.get("agent") or {}
    run = created.get("run") or {}
    agent_id = agent.get("id") or run.get("agentId") or ""

    run_id = run.get("id") or created.get("latestRunId") or ""
    if not agent_id or not run_id:
        raise CursorBridgeError(f"Unexpected Cursor create response: {json.dumps(created)[:500]}")

    outcome = _wait_cloud_run(agent_id, run_id)
    return {
        "engine": "cursor-cloud",
        "context_scope": context_scope,
        "setting_sources": setting_sources,
        "cursor_agent_id": agent_id,
        "run_id": run_id,
        "reply": outcome.get("reply") or "",
        "status": outcome.get("status"),
        "events": outcome.get("events") or [],
        "tool_trace": outcome.get("tool_trace") or [],
        "git": outcome.get("git"),
        "cursor_url": f"https://cursor.com/agents/{agent_id}",
    }


def cursor_available() -> dict[str, Any]:
    _load_env()
    has_key = bool(os.environ.get("CURSOR_API_KEY", "").strip())
    local_sdk = False
    try:
        import cursor_sdk  # noqa: F401

        local_sdk = True
    except ImportError:
        pass
    mode = runtime_mode()
    return {
        "available": has_key,
        "has_api_key": has_key,
        "runtime": mode,
        "local_sdk_installed": local_sdk,
        "local_sdk_note": (
            None
            if local_sdk
            else "Local mode needs Python 3.10+ and pip install -r studio/requirements.txt (cursor-sdk). "
            "Without it, agent uses cloud API against GitHub."
        ),
        "github_repo": github_repo() if has_key else None,
        "github_ref": github_ref() if has_key else None,
        "engine_label": "Cursor Agent (same as IDE)" if has_key else None,
    }


def chat(
    message: str,
    *,
    context_scope: str = "system",
    setting_sources: str = "all",
    cursor_agent_id: str | None = None,
    site_id: str | None = None,
) -> dict[str, Any]:
    """Send message to real Cursor agent. Prefers local SDK, falls back to cloud API."""
    scope = agent_context.normalize_scope(context_scope, site_id)
    mode = runtime_mode()
    local_error: str | None = None
    if mode in ("local", "auto"):
        try:
            return _chat_local_sdk(
                message,
                context_scope=scope,
                setting_sources=setting_sources,
                cursor_agent_id=cursor_agent_id,
            )
        except CursorBridgeError as exc:
            local_error = str(exc)
            if "cursor-sdk not installed" in local_error and mode == "local":
                raise
            if mode == "local":
                raise
    try:
        return _chat_cloud(
            message,
            context_scope=scope,
            setting_sources=setting_sources,
            cursor_agent_id=cursor_agent_id,
        )
    except CursorBridgeError as exc:
        hint = (
            f"Local agent failed ({local_error}). Cloud agent failed ({exc}). "
            "For local file edits: pip install -r studio/requirements.txt and set CURSOR_AGENT_RUNTIME=local. "
            f"For cloud: set CURSOR_GITHUB_REF={github_ref()} in .env (this repo uses master, not main)."
        )
        raise CursorBridgeError(hint) from exc


def chat_stream(
    message: str,
    *,
    context_scope: str = "system",
    setting_sources: str = "all",
    cursor_agent_id: str | None = None,
    site_id: str | None = None,
    on_event: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    scope = agent_context.normalize_scope(context_scope, site_id)
    mode = runtime_mode()
    if mode in ("local", "auto"):
        try:
            import cursor_sdk  # noqa: F401

            result = _chat_local_sdk(
                message,
                context_scope=scope,
                setting_sources=setting_sources,
                cursor_agent_id=cursor_agent_id,
            )
            if on_event:
                for evt in result.get("events") or []:
                    on_event({"type": evt.get("type"), "data": evt})
            return result
        except ImportError:
            if mode == "local":
                raise CursorBridgeError("cursor-sdk not installed. Run: pip install cursor-sdk")

    if cursor_agent_id:
        lock = _agent_io_lock(cursor_agent_id)
        lock.acquire()
        try:
            created = _create_cloud_run(
                cursor_agent_id,
                message,
                context_scope=scope,
                setting_sources=setting_sources,
                on_event=on_event,
            )
            agent_id = cursor_agent_id
            run = created.get("run") or created
            run_id = run.get("id") or ""
            if not run_id:
                raise CursorBridgeError("Failed to start Cursor cloud run")

            events: list[dict[str, Any]] = []
            tool_trace: list[dict[str, Any]] = []
            reply_parts: list[str] = []
            final: dict[str, Any] = {}

            for evt in _stream_cloud_run(agent_id, run_id):
                events.append(evt)
                if on_event:
                    on_event(evt)
                et = evt.get("type")
                data = evt.get("data") or {}
                if et == "assistant" and data.get("text"):
                    reply_parts.append(data["text"])
                if et == "tool_call":
                    tool_trace.append({
                        "tool": data.get("name") or "tool",
                        "input": data.get("args") or {},
                        "output_preview": str(data.get("result") or data.get("status") or "")[:2000],
                        "files_changed": [],
                    })
                if et == "result":
                    final = data
                    break

            return {
                "engine": "cursor-cloud",
                "context_scope": scope,
                "setting_sources": setting_sources,
                "cursor_agent_id": agent_id,
                "run_id": run_id,
                "reply": final.get("text") or "".join(reply_parts),
                "status": final.get("status"),
                "events": events,
                "tool_trace": tool_trace,
                "git": final.get("git"),
                "cursor_url": f"https://cursor.com/agents/{agent_id}",
            }
        finally:
            lock.release()

    created = _create_cloud_agent(message, context_scope=scope, setting_sources=setting_sources)
    agent_id = (created.get("agent") or {}).get("id") or ""
    run = created.get("run") or created
    run_id = run.get("id") or ""
    if not agent_id or not run_id:
        raise CursorBridgeError("Failed to start Cursor cloud run")

    events: list[dict[str, Any]] = []
    tool_trace: list[dict[str, Any]] = []
    reply_parts: list[str] = []
    final: dict[str, Any] = {}

    for evt in _stream_cloud_run(agent_id, run_id):
        events.append(evt)
        if on_event:
            on_event(evt)
        et = evt.get("type")
        data = evt.get("data") or {}
        if et == "assistant" and data.get("text"):
            reply_parts.append(data["text"])
        if et == "tool_call":
            tool_trace.append({
                "tool": data.get("name") or "tool",
                "input": data.get("args") or {},
                "output_preview": str(data.get("result") or data.get("status") or "")[:2000],
                "files_changed": [],
            })
        if et == "result":
            final = data
            break

    return {
        "engine": "cursor-cloud",
        "context_scope": scope,
        "setting_sources": setting_sources,
        "cursor_agent_id": agent_id,
        "run_id": run_id,
        "reply": final.get("text") or "".join(reply_parts),
        "status": final.get("status"),
        "events": events,
        "tool_trace": tool_trace,
        "git": final.get("git"),
        "cursor_url": f"https://cursor.com/agents/{agent_id}",
    }


# In-memory SSE fan-out for browser streaming (cloud runs)
_stream_lock = threading.Lock()
_stream_buffers: dict[str, list[dict[str, Any]]] = {}


def start_streamed_chat(
    message: str,
    *,
    context_scope: str = "system",
    setting_sources: str = "all",
    cursor_agent_id: str | None = None,
    site_id: str | None = None,
) -> str:
    """Start chat in background; returns stream_key for GET /api/cursor/stream/{key}."""
    stream_key = f"cs-{int(time.time() * 1000)}"
    with _stream_lock:
        _stream_buffers[stream_key] = [{"type": "status", "data": {"status": "starting"}}]

    def worker() -> None:
        def push(evt: dict[str, Any]) -> None:
            with _stream_lock:
                _stream_buffers.setdefault(stream_key, []).append(evt)

        try:
            result = chat_stream(
                message,
                context_scope=context_scope,
                setting_sources=setting_sources,
                cursor_agent_id=cursor_agent_id,
                site_id=site_id,
                on_event=push,
            )
            push({"type": "complete", "data": result})
        except Exception as exc:
            push({"type": "error", "data": {"message": str(exc)}})

    threading.Thread(target=worker, daemon=True).start()
    return stream_key


def read_stream_events(stream_key: str, *, after: int = 0) -> tuple[list[dict[str, Any]], bool]:
    with _stream_lock:
        buf = _stream_buffers.get(stream_key) or []
        chunk = buf[after:]
        done = any(e.get("type") in ("complete", "error") for e in chunk)
        return chunk, done
