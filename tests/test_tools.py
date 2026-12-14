import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import tools


class ToolTests(unittest.TestCase):
    def test_order_lookup(self):
        result = tools.execute_tool("track_order", {"order_id": " tm1001 "})
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["order"]["status"], "shipping")
        self.assertEqual(result["order"]["items"][0]["book_id"], "BK001")

    def test_stock_lookup_by_id_and_title(self):
        by_id = tools.execute_tool("check_stock", {"book_query": "bk001"})
        by_title = tools.execute_tool("check_stock", {"book_query": " NHẬP MÔN PYTHON "})
        self.assertEqual(by_id, by_title)
        self.assertTrue(by_id["in_stock"])
        self.assertEqual(by_id["book"]["quantity"], 12)

    def test_out_of_stock_is_not_missing_book(self):
        result = tools.check_stock("BK002")
        self.assertEqual(result["status"], "ok")
        self.assertFalse(result["in_stock"])
        self.assertEqual(result["book"]["quantity"], 0)

    def test_not_found(self):
        for name, arguments in [
            ("track_order", {"order_id": "TM9999"}),
            ("check_stock", {"book_query": "BK999"}),
        ]:
            with self.subTest(name=name):
                result = tools.execute_tool(name, arguments)
                self.assertEqual(result["status"], "not_found")
                self.assertIn("message", result)

    def test_invalid_arguments(self):
        for name, args in [
            ("track_order", {}),
            ("track_order", {"order_id": 1001}),
            ("track_order", {"order_id": "   "}),
            ("track_order", {"order_id": "TM1001", "file": "other.json"}),
            ("check_stock", {"book_query": None}),
            ("check_stock", {"book_query": ""}),
        ]:
            with self.subTest(name=name, args=args):
                self.assertEqual(tools.execute_tool(name, args)["status"], "invalid_arguments")

    def test_unknown_tool(self):
        self.assertEqual(tools.execute_tool("cancel_order", {})["status"], "unknown_tool")

    def test_unreadable_data(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(tools, "DATA_DIR", Path(directory)):
                self.assertEqual(tools.execute_tool("track_order", {"order_id": "TM1001"})["status"], "data_error")
                target = Path(directory) / "inventory.json"
                for content in ["{broken json", "{}", '[{}]']:
                    target.write_text(content, encoding="utf-8")
                    self.assertEqual(tools.execute_tool("check_stock", {"book_query": "BK001"})["status"], "data_error")

    def test_tools_do_not_change_data(self):
        paths = list(tools.DATA_DIR.glob("*.json"))
        before = {path: path.read_bytes() for path in paths}
        tools.track_order("TM1001")
        tools.check_stock("BK001")
        self.assertEqual(before, {path: path.read_bytes() for path in paths})

    def test_metadata_is_json_serializable(self):
        schemas = json.loads(json.dumps(tools.TOOL_SCHEMAS))
        self.assertEqual({item["function"]["name"] for item in schemas}, set(tools.TOOLS))
        for item in schemas:
            self.assertTrue(item["function"]["description"])
            self.assertFalse(item["function"]["parameters"]["additionalProperties"])


if __name__ == "__main__":
    unittest.main()
