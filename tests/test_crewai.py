"""Runs the tools through the real scrapingrabbit client against a local HTTP server that plays the API."""
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from scrapingrabbit import ENDPOINTS, ScrapingRabbit

from crewai_scrapingrabbit import scrapingrabbit_tools

REQUESTS = []


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        REQUESTS.append({"path": url.path, "query": parse_qs(url.query), "key": self.headers.get("x-api-key")})
        if parse_qs(url.query).get("url") == ["nocaptions"]:
            status, body = 404, {"success": False, "code": "UPSTREAM_NOT_FOUND", "message": "This video has no captions"}
        else:
            status, body = 200, {"success": True, "data": {"path": url.path, "big": "x" * 500}}
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        pass


class CrewAITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.client = ScrapingRabbit("sr_live_testkey", base_url=f"http://127.0.0.1:{cls.server.server_port}/v1", max_retries=0)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        REQUESTS.clear()

    def tools(self, **kwargs):
        return {tool.name: tool for tool in scrapingrabbit_tools(client=self.client, **kwargs)}

    def test_one_tool_per_endpoint_with_param_descriptions(self):
        tools = self.tools()
        self.assertEqual(len(tools), len(ENDPOINTS))
        schema = tools["scrapingrabbit_youtube_comment_extractor"].args_schema.model_json_schema()
        self.assertEqual(schema["required"], ["url"])
        self.assertIn("next_page_token", schema["properties"])
        self.assertTrue(schema["properties"]["url"]["description"])

    def test_tool_call_sends_only_given_params_and_returns_json_text(self):
        result = self.tools()["scrapingrabbit_youtube_comment_extractor"].run(url="https://youtu.be/abc")
        self.assertEqual(REQUESTS[0]["path"], "/v1/youtube/comments")
        self.assertEqual(REQUESTS[0]["query"], {"url": ["https://youtu.be/abc"]})
        self.assertEqual(REQUESTS[0]["key"], "sr_live_testkey")
        self.assertEqual(json.loads(result)["path"], "/v1/youtube/comments")

    def test_refusal_is_returned_as_text(self):
        result = self.tools()["scrapingrabbit_youtube_transcript"].run(url="nocaptions")
        self.assertEqual(result, "UPSTREAM_NOT_FOUND: This video has no captions (failed calls are not charged)")

    def test_refusals_are_not_cached_but_answers_are(self):
        # CrewAI caches tool results when crew caching is on (the default in older versions); a rate limit or
        # timeout must not be replayed from cache for the rest of the run.
        tool = self.tools()["scrapingrabbit_youtube_transcript"]
        refusal = tool.run(url="nocaptions")
        answer = tool.run(url="https://youtu.be/abc")
        self.assertFalse(tool.cache_function({"url": "nocaptions"}, refusal))
        self.assertTrue(tool.cache_function({"url": "https://youtu.be/abc"}, answer))

    def test_long_answers_are_cut(self):
        result = self.tools(max_chars=100)["scrapingrabbit_account_credits"].run()
        self.assertTrue(result.endswith("[cut at 100 characters]"))

    def test_include_limits_tools_and_rejects_unknown_names(self):
        self.assertEqual(list(self.tools(include=["youtube_transcript"])), ["scrapingrabbit_youtube_transcript"])
        with self.assertRaises(ValueError):
            self.tools(include=["no_such_endpoint"])


if __name__ == "__main__":
    unittest.main()
