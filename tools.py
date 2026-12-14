"""Hai tool chỉ đọc; schema cho model và bộ thực thi thuộc harness."""

import json
import unicodedata
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError


DATA_DIR = Path(__file__).resolve().parent / "data"


class ToolArguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class TrackOrderArguments(ToolArguments):
    order_id: str = Field(min_length=1, description="Mã đơn khách cung cấp, ví dụ TM1001.")


class CheckStockArguments(ToolArguments):
    book_query: str = Field(
        min_length=1,
        description="Mã sách hoặc tên sách đầy đủ, ví dụ BK001 hoặc Nhập môn Python.",
    )


def _normalize(value: str) -> str:
    return unicodedata.normalize("NFC", value).strip().casefold()


def _read_records(filename: str) -> list[dict[str, Any]]:
    # Đường dẫn cố định do code chọn, không nhận đường dẫn từ model.
    records = json.loads((DATA_DIR / filename).read_text(encoding="utf-8"))
    if not isinstance(records, list) or not all(isinstance(row, dict) for row in records):
        raise ValueError("Dữ liệu phải là danh sách các object JSON.")
    return records


def track_order(order_id: str) -> dict[str, Any]:
    """Tra trạng thái và sách trong đơn bằng mã đơn; chỉ đọc dữ liệu giả."""
    args = TrackOrderArguments(order_id=order_id)
    for order in _read_records("orders.json"):
        if _normalize(order["order_id"]) == _normalize(args.order_id):
            return {"status": "ok", "order": order}
    return {
        "status": "not_found",
        "order_id": args.order_id,
        "message": "Không tìm thấy đơn. Hãy hỏi khách kiểm tra lại mã đơn, không tự đoán mã khác.",
    }


def check_stock(book_query: str) -> dict[str, Any]:
    """Tra tồn kho bằng mã hoặc tên sách đầy đủ; không phân biệt hoa thường."""
    args = CheckStockArguments(book_query=book_query)
    query = _normalize(args.book_query)
    for book in _read_records("inventory.json"):
        if query in (_normalize(book["book_id"]), _normalize(book["title"])):
            return {
                "status": "ok",
                "book": book,
                "in_stock": book["quantity"] > 0,
            }
    return {
        "status": "not_found",
        "book_query": args.book_query,
        "message": "Không tìm thấy sách. Hãy hỏi khách mã sách hoặc tên sách đầy đủ, có dấu.",
    }


# Danh sách cho phép: model chỉ đề xuất tên và arguments; code mới thực thi.
TOOLS = {"track_order": track_order, "check_stock": check_stock}
ARGUMENT_MODELS = {
    "track_order": TrackOrderArguments,
    "check_stock": CheckStockArguments,
}

# Metadata cho function calling, chưa gửi tới API model ở mục 3.
TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": name,
            "description": function.__doc__,
            "parameters": ARGUMENT_MODELS[name].model_json_schema(),
        },
    }
    for name, function in TOOLS.items()
]


def execute_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Harness kiểm tra tên và tham số, thực thi rồi trả observation có cấu trúc."""
    if name not in TOOLS:
        return {"status": "unknown_tool", "message": "Tool không có trong danh sách cho phép."}
    try:
        args = ARGUMENT_MODELS[name].model_validate(arguments)
    except ValidationError as exc:
        return {
            "status": "invalid_arguments",
            "errors": [
                {"field": ".".join(map(str, error["loc"])), "message": error["msg"]}
                for error in exc.errors()
            ],
        }
    try:
        return TOOLS[name](**args.model_dump())
    except (OSError, ValueError, KeyError, TypeError):
        return {
            "status": "data_error",
            "message": "Không đọc được dữ liệu tra cứu hợp lệ. Cần kiểm tra file dữ liệu; không bịa kết quả.",
        }
