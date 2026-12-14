import json
import io
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

from agent import ModelError
from model import APIModel
from schemas import IntentClassification
from tools import TOOL_SCHEMAS


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.model = APIModel("https://example.invalid/v1", "test-key", "Qwen-27B")

    def response(self, message, reason="stop"):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({
            "choices": [{"finish_reason": reason, "message": message}],
        }).encode()
        return response

    @patch("model.urlopen")
    def test_schema_and_bearer_request(self, send):
        send.return_value = self.response({"content": '{"intent":"unknown","order_id":null,"phone":null}'})
        self.model.complete([{"role": "user", "content": "Xin chào"}], response_schema=IntentClassification.model_json_schema())
        request = send.call_args.args[0]
        self.assertEqual(request.full_url, "https://example.invalid/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
        self.assertEqual(request.get_header("User-agent"), "TrangMoi-Helpdesk/1.0")
        payload = json.loads(request.data)
        self.assertEqual(payload["model"], "Qwen-27B")
        self.assertEqual(payload["response_format"]["type"], "json_schema")

    @patch("model.urlopen")
    def test_native_tool_calls(self, send):
        send.return_value = self.response({"content": None, "tool_calls": [{
            "id": "a", "type": "function",
            "function": {"name": "track_order", "arguments": '{"order_id":"TM1001"}'},
        }]}, "tool_calls")
        reply = self.model.complete([], tools=TOOL_SCHEMAS)
        self.assertEqual(reply.tool_calls[0].name, "track_order")
        self.assertEqual(json.loads(send.call_args.args[0].data)["tools"], TOOL_SCHEMAS)

    @patch("model.urlopen")
    def test_system_messages_are_merged_at_start_for_qwen(self, send):
        send.return_value = self.response({"content": "{}"})
        self.model.complete([
            {"role": "system", "content": "Base instruction"},
            {"role": "system", "content": "Phase instruction"},
            {"role": "user", "content": "Question"},
        ], response_schema=IntentClassification.model_json_schema())
        messages = json.loads(send.call_args.args[0].data)["messages"]
        self.assertEqual([message["role"] for message in messages], ["system", "user"])
        self.assertIn("Base instruction", messages[0]["content"])
        self.assertIn("Phase instruction", messages[0]["content"])
        self.assertIn("order_id", messages[0]["content"])

    @patch("model.urlopen")
    def test_prompt_mode_still_includes_schema(self, send):
        send.return_value = self.response({"content": "{}"})
        self.model.json_mode = "prompt"
        self.model.complete([], response_schema=IntentClassification.model_json_schema())
        payload = json.loads(send.call_args.args[0].data)
        self.assertNotIn("response_format", payload)
        self.assertIn("order_id", payload["messages"][0]["content"])

    @patch("model.urlopen")
    def test_http_errors_are_not_retried(self, send):
        send.side_effect = HTTPError(self.model.url, 401, "private body", {}, None)
        with self.assertRaisesRegex(ModelError, "HTTP 401"):
            self.model.complete([])
        self.assertEqual(send.call_count, 1)

    @patch("model.urlopen")
    def test_429_classification_without_body_leak(self, send):
        for text, expected in [
            ("Budget has been exceeded", "daily_budget"),
            ("Rate limit exceeded", "rate_limit"),
            ("Too many requests", "rate_limit"),
        ]:
            with self.subTest(text=text):
                body = io.BytesIO(json.dumps({"error": {"message": text + " secret-key"}}).encode())
                send.side_effect = HTTPError(self.model.url, 429, "error", {}, body)
                with self.assertRaises(ModelError) as context:
                    self.model.complete([])
                self.assertEqual(context.exception.kind, expected)
                self.assertNotIn("secret-key", str(context.exception))
                self.assertTrue(body.closed)

    @patch("model.urlopen")
    def test_truncated_response_is_rejected(self, send):
        send.return_value = self.response({"content": "unfinished"}, "length")
        with self.assertRaises(ModelError):
            self.model.complete([])


if __name__ == "__main__":
    unittest.main()
