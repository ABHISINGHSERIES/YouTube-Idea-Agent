"""Optional, read-only Agent Reach discovery adapter.

Hosted CI uses public/default channels only. Authenticated browser channels are
not configured, and no personal cookies or browser sessions are imported.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from typing import Any

DEFAULT_CHANNELS = ("youtube", "bilibili", "v2ex", "web", "github")
SAFE_ENV_KEYS = (
    "PATH", "HOME", "LANG", "LC_ALL", "TMPDIR", "SSL_CERT_FILE", "SSL_CERT_DIR"
)
QUERIES = {
    "youtube": (
        "science technology documentary trending India",
        "space ISRO NASA discovery explained",
        "nature wildlife history documentary",
    ),
    "bilibili": (
        "科技 科普 人工智能",
        "自然 科学 探索",
    ),
    "v2ex": (),
    "web": (
        "latest science technology discoveries India",
        "space nature history research developments",
        "site:reddit.com/r science technology AI trends",
        "site:xiaohongshu.com/explore 科技 科普 人工智能",
        "site:x.com science technology trends",
    ),
    "github": ("open source AI science visualization tools",),
}


def _bounded_int(name: str, default: int, low: int, high: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        value = default
    return max(low, min(high, value))


def _enabled() -> bool:
    return os.getenv("AGENT_REACH_ENABLED", "true").strip().lower() not in {
        "0", "false", "no", "off"
    }


def _run(command: list[str], timeout: int) -> dict[str, Any]:
    """Run a JSON-mode Agent Reach command with a secret-free environment."""
    safe_env = {key: os.environ[key] for key in SAFE_ENV_KEYS if os.environ.get(key)}
    safe_env.update({"NO_COLOR": "1", "PYTHONUTF8": "1"})
    try:
        proc = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=safe_env,
            cwd=tempfile.gettempdir(),
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": {"code": "TIMEOUT"}}
    except OSError:
        return {"ok": False, "error": {"code": "COMMAND_UNAVAILABLE"}}

    try:
        payload = json.loads((proc.stdout or "").strip())
    except (json.JSONDecodeError, TypeError, AttributeError):
        return {"ok": False, "error": {"code": "INVALID_JSON"}}
    if proc.returncode != 0 or not isinstance(payload, dict) or not payload.get("ok"):
        error = payload.get("error") if isinstance(payload, dict) else {}
        code = error.get("code", "COMMAND_FAILED") if isinstance(error, dict) else "COMMAND_FAILED"
        return {"ok": False, "error": {"code": str(code)[:80]}}
    return payload


def _channel_actions(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    channels = payload.get("channels", [])
    if not isinstance(channels, list):
        return {}
    return {
        str(ch.get("name")): ch
        for ch in channels
        if isinstance(ch, dict) and ch.get("name") in DEFAULT_CHANNELS
    }


def _normalize(item: dict[str, Any], channel: str) -> dict[str, Any] | None:
    title = str(item.get("title") or "").strip()
    url = str(item.get("url") or "").strip()
    if not title or not url or not url.startswith(("https://", "http://")):
        return None
    return {
        "title": title[:500],
        "url": url[:2000],
        "published": str(item.get("published_at") or "")[:80],
        "source": f"Agent Reach / {channel}",
        "channel": str(item.get("author") or "")[:200],
        "summary": str(item.get("text") or "")[:3000],
        "research_platform": channel,
    }


def _append_results(
    payload: dict[str, Any], channel: str, sources: list[dict[str, Any]], seen: set[str]
) -> None:
    items = payload.get("items", [])
    if not isinstance(items, list):
        return
    for raw in items:
        if not isinstance(raw, dict):
            continue
        item = _normalize(raw, channel)
        if not item:
            continue
        key = item["url"].split("?")[0].lower()
        if key in seen:
            continue
        seen.add(key)
        sources.append(item)
        if len(sources) >= 40:
            break


def collect_agent_reach_sources() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Search public channels and return normalized sources plus safe status."""
    status: dict[str, Any] = {
        "enabled": _enabled(),
        "installed": False,
        "version": None,
        "channels_checked": [],
        "results_count": 0,
        "errors": [],
    }
    if not status["enabled"]:
        return [], status

    executable = shutil.which("agent-reach")
    if not executable:
        status["errors"].append({"stage": "discovery", "code": "COMMAND_UNAVAILABLE"})
        return [], status

    status["installed"] = True
    timeout = _bounded_int("AGENT_REACH_TIMEOUT", 45, 10, 90)
    max_results = _bounded_int("AGENT_REACH_MAX_RESULTS", 5, 1, 8)

    version = _run([executable, "version"], timeout=15)
    if version.get("ok"):
        result = version.get("result")
        result_version = result.get("version") if isinstance(result, dict) else None
        status["version"] = version.get("version") or result_version

    channel_payload = _run([executable, "channels"], timeout=20)
    if not channel_payload.get("ok"):
        status["errors"].append({
            "stage": "channels",
            "code": channel_payload.get("error", {}).get("code", "CHANNELS_FAILED"),
        })
        return [], status

    available = _channel_actions(channel_payload)
    sources: list[dict[str, Any]] = []
    seen: set[str] = set()

    for channel in DEFAULT_CHANNELS:
        config = available.get(channel)
        if not config:
            continue
        actions = config.get("actions", [])
        if not isinstance(actions, list):
            continue

        if channel == "v2ex":
            hot = next(
                (a for a in actions if isinstance(a, dict) and a.get("name") == "hot"),
                None,
            )
            if not hot:
                continue
            status["channels_checked"].append(channel)
            payload = _run(
                [executable, "v2ex", "hot", "--limit", str(max_results)],
                timeout=timeout,
            )
            if payload.get("ok"):
                _append_results(payload, channel, sources, seen)
            else:
                status["errors"].append({
                    "stage": channel,
                    "code": payload.get("error", {}).get("code", "SEARCH_FAILED"),
                })
            continue

        search = next(
            (a for a in actions if isinstance(a, dict) and a.get("name") == "search"),
            None,
        )
        params = {
            p.get("name")
            for p in (search or {}).get("params", [])
            if isinstance(p, dict)
        }
        if not search or "query" not in params:
            continue

        status["channels_checked"].append(channel)
        for query in QUERIES.get(channel, ()):
            command = [executable, channel, "search", query]
            if "limit" in params:
                command.extend(["--limit", str(max_results)])
            payload = _run(command, timeout=timeout)
            if not payload.get("ok"):
                code = payload.get("error", {}).get("code", "SEARCH_FAILED")
                if not any(e.get("stage") == channel and e.get("code") == code for e in status["errors"]):
                    status["errors"].append({"stage": channel, "code": str(code)[:80]})
                continue
            _append_results(payload, channel, sources, seen)
            if len(sources) >= 40:
                break
        if len(sources) >= 40:
            break

    status["results_count"] = len(sources)
    return sources, status
