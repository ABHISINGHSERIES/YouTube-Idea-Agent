"""Offline tests for the optional Agent Reach adapter."""
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

import agent_reach_research as adapter


class AgentReachAdapterTests(unittest.TestCase):
    @patch.object(adapter.shutil, "which", return_value=None)
    def test_missing_cli_is_a_non_fatal_status(self, _which):
        with patch.dict("os.environ", {"AGENT_REACH_ENABLED": "true"}):
            items, status = adapter.collect_agent_reach_sources()
        self.assertEqual(items, [])
        self.assertFalse(status["installed"])
        self.assertEqual(status["errors"][0]["code"], "COMMAND_UNAVAILABLE")

    @patch.object(adapter.shutil, "which", return_value="/usr/bin/agent-reach")
    @patch.object(adapter.subprocess, "run")
    def test_search_results_are_normalized_and_deduplicated(self, run, _which):
        channels = {
            "ok": True,
            "channels": [{
                "name": "youtube",
                "actions": [{"name": "search", "params": [
                    {"name": "query"}, {"name": "limit"}
                ]}],
            }],
        }
        search = {
            "ok": True,
            "items": [
                {"title": "A topic", "url": "https://youtube.com/watch?v=abc",
                 "author": "Channel", "published_at": "2026-12-31", "text": "summary"},
                {"title": "Invalid URL", "url": "javascript:alert(1)"},
            ],
        }

        def response(payload, code=0):
            class Result:
                returncode = code
                stdout = json.dumps(payload)
                stderr = ""
            return Result()

        run.side_effect = [
            response({"ok": True, "result": {"version": "1.6.3"}}),
            response(channels),
            response(search),
            response(search),
            response(search),
        ]
        with patch.dict("os.environ", {
            "AGENT_REACH_ENABLED": "true",
            "GEMINI_API_KEY": "must-not-be-forwarded",
            "YOUTUBE_API_KEY": "must-not-be-forwarded",
        }):
            items, status = adapter.collect_agent_reach_sources()

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["source"], "Agent Reach / youtube")
        self.assertEqual(status["results_count"], 1)
        self.assertIn("youtube", status["channels_checked"])
        for call in run.call_args_list:
            child_env = call.kwargs["env"]
            self.assertNotIn("GEMINI_API_KEY", child_env)
            self.assertNotIn("YOUTUBE_API_KEY", child_env)
            self.assertEqual(call.kwargs["cwd"], adapter.tempfile.gettempdir())

    @patch.object(adapter.shutil, "which", return_value="/usr/bin/agent-reach")
    @patch.object(adapter.subprocess, "run")
    def test_v2ex_hot_action_is_supported_without_search_action(self, run, _which):
        channels = {
            "ok": True,
            "channels": [{
                "name": "v2ex",
                "actions": [{"name": "hot", "params": [{"name": "limit"}]}],
            }],
        }
        hot = {
            "ok": True,
            "items": [{
                "title": "V2EX trending topic",
                "url": "https://www.v2ex.com/t/123",
                "author": "member",
                "text": "public discussion",
            }],
        }

        def response(payload):
            class Result:
                returncode = 0
                stdout = json.dumps(payload)
                stderr = ""
            return Result()

        run.side_effect = [
            response({"ok": True, "result": {"version": "1.6.3"}}),
            response(channels),
            response(hot),
        ]
        with patch.dict("os.environ", {"AGENT_REACH_ENABLED": "true"}):
            items, status = adapter.collect_agent_reach_sources()

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["research_platform"], "v2ex")
        self.assertIn("v2ex", status["channels_checked"])
        self.assertEqual(run.call_args_list[2].args[0][-3:], ["--limit", "5"][-3:])

    @patch.object(adapter.shutil, "which", return_value="/usr/bin/agent-reach")
    @patch.object(adapter.subprocess, "run")
    def test_error_status_does_not_expose_upstream_message(self, run, _which):
        class Result:
            returncode = 0
            stdout = json.dumps({
                "ok": False,
                "error": {"code": "NEED_LOGIN", "message": "private cookie text"},
            })
            stderr = "private cookie text"

        run.return_value = Result()
        with patch.dict("os.environ", {"AGENT_REACH_ENABLED": "true"}):
            items, status = adapter.collect_agent_reach_sources()
        self.assertEqual(items, [])
        self.assertNotIn("private cookie text", json.dumps(status))


if __name__ == "__main__":
    unittest.main()
