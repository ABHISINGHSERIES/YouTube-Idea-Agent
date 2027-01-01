"""Run the existing daily research engine with optional Agent Reach sources."""
from __future__ import annotations

import re

import research
from agent_reach_research import collect_agent_reach_sources

_agent_reach_status = {
    "enabled": False,
    "installed": False,
    "version": None,
    "channels_checked": [],
    "results_count": 0,
    "errors": [],
}

_original_collect_sources = research.collect_sources
_original_build_report = research.build_report


def _collect_sources_with_agent_reach():
    global _agent_reach_status
    existing = _original_collect_sources()
    extra, _agent_reach_status = collect_agent_reach_sources()
    combined = []
    seen_titles = set()
    seen_urls = set()
    for item in [*existing, *extra]:
        title_key = re.sub(r"\\W+", "", str(item.get("title", "")).lower())
        url_key = str(item.get("url", "")).split("?")[0].lower()
        if (title_key and title_key in seen_titles) or (url_key and url_key in seen_urls):
            continue
        if title_key:
            seen_titles.add(title_key)
        if url_key:
            seen_urls.add(url_key)
        combined.append(item)
    return combined


def _build_report_with_agent_reach():
    report = _original_build_report()
    report["agent_reach"] = _agent_reach_status
    report["agent_reach_enabled"] = bool(_agent_reach_status.get("enabled"))
    report["agent_reach_installed"] = bool(_agent_reach_status.get("installed"))
    report["agent_reach_results_count"] = int(_agent_reach_status.get("results_count", 0))
    report["agent_reach_channels"] = list(_agent_reach_status.get("channels_checked", []))
    report["methodology"] += (
        " Optional Agent Reach public-channel discovery (YouTube, Bilibili, V2EX, "
        "web and GitHub) is added when available. Authenticated personal sessions "
        "are deliberately not used in hosted CI."
    )
    return report


research.collect_sources = _collect_sources_with_agent_reach
research.build_report = _build_report_with_agent_reach

if __name__ == "__main__":
    research.main()
