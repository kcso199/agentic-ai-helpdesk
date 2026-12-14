import copy
import json
import unittest
from unittest.mock import call, patch

from agent import ModelError, ModelReply, ToolCall, run_agent


CLASSIFIED = ModelReply(content=json.dumps({"intent": "order_status", "order_id": "TM1001", "phone": None}))


def lookup(call_id="call1", order_id="TM1001"):
    return ModelReply(tool_calls=[ToolCall(call_id, "track_order", json.dumps({"order_id": order_id}))])


class ScriptedModel:
    """Chỉ phục vụ test harness; CLI luôn dùng model thật."""

    def __init__(self, replies):
        self.replies = iter(replies)
        self.requests = []

    def complete(self, messages, **kwargs):
        self.requests.append((copy.deepcopy(messages), kwargs))
        reply = next(self.replies)
        if isinstance(reply, Exception):
            raise reply
        return reply


class AgentTests(unittest.TestCase):
    def test_feedback_and_final_answer(self):
        model = ScriptedModel([CLASSIFIED, lookup(), ModelReply("Đơn TM1001 đã giao cho đơn vị vận chuyển.")])
        result = run_agent("Đơn TM1001 đến đâu rồi?", model)
        self.assertEqual(result.stop_reason, "final_answer")
        self.assertEqual(result.model_calls, 3)
        self.assertEqual(result.classification["order_id"], "TM1001")
        self.assertIsNotNone(model.requests[0][1]["response_schema"])
        self.assertEqual(len(model.requests[1][1]["tools"]), 2)
        observation = model.requests[2][0][-1]
        self.assertEqual(observation["role"], "tool")
        self.assertEqual(observation["tool_call_id"], "call1")
        self.assertEqual(json.loads(observation["content"])["order"]["status"], "shipping")

    def test_budget_includes_classification_and_keeps_partial_results(self):
        model = ScriptedModel([CLASSIFIED, lookup()])
        result = run_agent("Tra đơn TM1001", model, budget=2)
        self.assertEqual(result.stop_reason, "budget_exhausted")
        self.assertEqual(len(model.requests), 2)
        self.assertEqual(result.trace[-2]["event"], "tool_result")

    def test_repeat_detector_stops_before_third_execution(self):
        model = ScriptedModel([CLASSIFIED, lookup("a"), lookup("b", " tm1001 "), lookup("c", "tm1001")])
        result = run_agent("Tra đơn TM1001", model)
        self.assertEqual(result.stop_reason, "loop_detected")
        self.assertEqual(result.model_calls, 4)
        self.assertEqual(sum(event["event"] == "tool_result" for event in result.trace), 2)

    def test_schema_retry_is_bounded(self):
        result = run_agent("Tra đơn", ScriptedModel([ModelReply("không phải JSON")] * 2), budget=2)
        self.assertEqual(result.stop_reason, "budget_exhausted")
        self.assertIsNone(result.classification)
        self.assertEqual(sum(event["event"] == "classification_error" for event in result.trace), 2)

    def test_schema_retry_can_recover(self):
        model = ScriptedModel([ModelReply('{"intent":"wrong"}'), CLASSIFIED, ModelReply("Bạn cần hỗ trợ gì thêm?")])
        result = run_agent("Tra đơn", model)
        self.assertEqual(result.stop_reason, "final_answer")
        self.assertEqual(result.model_calls, 3)

    def test_bad_arguments_and_unknown_tool_become_observations(self):
        for call, status in [
            (ToolCall("a", "track_order", "{broken"), "invalid_arguments"),
            (ToolCall("a", "track_order", "[]"), "invalid_arguments"),
            (ToolCall("a", "cancel_order", "{}"), "unknown_tool"),
        ]:
            with self.subTest(status=status, arguments=call.arguments):
                model = ScriptedModel([CLASSIFIED, ModelReply(tool_calls=[call]), ModelReply("Cần kiểm tra lại.")])
                result = run_agent("Tra đơn", model)
                self.assertEqual(result.stop_reason, "final_answer")
                self.assertEqual(json.loads(model.requests[-1][0][-1]["content"])["status"], status)

    def test_multiple_tool_results_have_matching_ids(self):
        reply = ModelReply(tool_calls=[
            ToolCall("a", "track_order", '{"order_id":"TM1001"}'),
            ToolCall("b", "check_stock", '{"book_query":"BK001"}'),
        ])
        model = ScriptedModel([CLASSIFIED, reply, ModelReply("Đã tra cứu xong.")])
        run_agent("Tra đơn và tồn kho", model)
        observations = model.requests[-1][0][-2:]
        self.assertEqual([item["tool_call_id"] for item in observations], ["a", "b"])

    def test_api_error_does_not_leak_exception_details(self):
        result = run_agent("Tra đơn", ScriptedModel([ModelError("secret API key")]))
        self.assertEqual(result.stop_reason, "model_error")
        self.assertNotIn("secret", str(result))

    @patch("agent.time.sleep")
    def test_rate_limit_exponential_backoff_and_recovery(self, sleep):
        limited = ModelError("429", kind="rate_limit")
        model = ScriptedModel([limited, limited, CLASSIFIED, ModelReply("Xin chào.")])
        result = run_agent("Xin chào", model)
        self.assertEqual(result.stop_reason, "final_answer")
        self.assertEqual(result.model_calls, 4)
        self.assertEqual(sleep.call_args_list, [call(1), call(2)])

    @patch("agent.time.sleep")
    def test_rate_limit_retries_are_bounded(self, sleep):
        model = ScriptedModel([ModelError("429", kind="rate_limit")] * 4)
        result = run_agent("Tra đơn", model)
        self.assertEqual(result.stop_reason, "rate_limited")
        self.assertEqual(result.model_calls, 4)
        self.assertEqual(sleep.call_args_list, [call(1), call(2), call(4)])

    @patch("agent.time.sleep")
    def test_rate_limit_cannot_exceed_step_budget(self, sleep):
        result = run_agent("Tra đơn", ScriptedModel([ModelError("429", kind="rate_limit")]), budget=1)
        self.assertEqual(result.stop_reason, "budget_exhausted")
        self.assertEqual(result.model_calls, 1)
        sleep.assert_not_called()

    @patch("agent.time.sleep")
    def test_daily_budget_does_not_retry(self, sleep):
        result = run_agent("Tra đơn", ScriptedModel([ModelError("429", kind="daily_budget")]))
        self.assertEqual(result.stop_reason, "daily_budget_exhausted")
        self.assertEqual(result.model_calls, 1)
        sleep.assert_not_called()

    def test_empty_reply_and_invalid_tool_ids(self):
        for reply in [ModelReply(), ModelReply(tool_calls=[ToolCall("", "track_order", "{}")]),
                      ModelReply(tool_calls=[ToolCall("a", "track_order", "{}")] * 2)]:
            with self.subTest(reply=reply):
                result = run_agent("Tra đơn", ScriptedModel([CLASSIFIED, reply]))
                self.assertEqual(result.stop_reason, "invalid_response")

    def test_tool_limit_is_enforced_before_execution(self):
        reply = ModelReply(tool_calls=[ToolCall(str(i), "track_order", "{}") for i in range(5)])
        result = run_agent("Tra đơn", ScriptedModel([CLASSIFIED, reply]))
        self.assertEqual(result.stop_reason, "tool_limit")
        self.assertFalse(any(event["event"] == "tool_result" for event in result.trace))

    def test_invalid_configuration(self):
        for options in [{"budget": 0}, {"repeat_limit": 1}, {"repeat_window": 2}, {"max_tools_per_reply": 0}]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                run_agent("Tra đơn", ScriptedModel([]), **options)


if __name__ == "__main__":
    unittest.main()
