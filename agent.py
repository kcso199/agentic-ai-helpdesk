"""Vòng lặp viết tay: model chọn hành động, harness thực thi và quyết định dừng."""

import json
import time
import unicodedata
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Protocol

from pydantic import ValidationError

from schemas import IntentClassification
from tools import ARGUMENT_MODELS, TOOL_SCHEMAS, execute_tool


SYSTEM_PROMPT = """Bạn là trợ lý hỗ trợ khách của nhà sách hư cấu Trang Mới.
Trả lời bằng tiếng Việt. Chỉ dùng dữ liệu tool để khẳng định trạng thái đơn và tồn kho.
Không tự bịa mã đơn, số điện thoại, tên sách, chính sách hoặc kết quả tra cứu.
Thiếu mã đơn hoặc tên/mã sách thì hỏi lại khách. Không bắt buộc số điện thoại để tra đơn.
Không tìm thấy dữ liệu thì hỏi khách kiểm tra thông tin, không gọi lại cùng truy vấn.
Chỉ có quyền tra đơn và tồn kho. Với chính sách giao hàng, đổi trả hoặc hủy đơn,
thông báo chưa hỗ trợ xử lý và đề nghị liên hệ nhân viên; không nói đã tạo ticket hay hủy đơn.
Sau khi nhận đủ kết quả tool, trả lời và kết thúc. Không cần công bố suy luận nội bộ.
"""


class ModelError(Exception):
    """Adapter model dùng lỗi này cho lỗi kết nối hoặc phản hồi API không hợp lệ."""

    def __init__(self, message: str, *, kind: str = "other"):
        super().__init__(message)
        self.kind = kind


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str  # JSON do model sinh; harness phải kiểm tra trước khi chạy.


@dataclass
class ModelReply:
    content: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)


class ChatModel(Protocol):
    def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        tools: list[dict[str, Any]] | None = None,
        response_schema: dict[str, Any] | None = None,
    ) -> ModelReply: ...


@dataclass
class AgentResult:
    stop_reason: str
    answer: str
    model_calls: int
    classification: dict[str, Any] | None
    trace: list[dict[str, Any]]


def _action_key(call: ToolCall, arguments: Any) -> str:
    """Chuẩn hóa action để đổi thứ tự key/hoa thường không né được bộ phát hiện lặp."""
    if call.name in ARGUMENT_MODELS:
        try:
            arguments = ARGUMENT_MODELS[call.name].model_validate(arguments).model_dump()
            arguments = {
                key: unicodedata.normalize("NFC", value).casefold()
                for key, value in arguments.items()
            }
        except ValidationError:
            pass
    return json.dumps([call.name, arguments], sort_keys=True, ensure_ascii=False)


def run_agent(
    question: str,
    model: ChatModel,
    *,
    budget: int = 8,
    repeat_limit: int = 3,
    repeat_window: int = 6,
    max_tools_per_reply: int = 4,
) -> AgentResult:
    """Budget đếm TẤT CẢ lời gọi model, kể cả phân loại và sửa output sai schema."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Câu hỏi không được rỗng.")
    if budget < 1 or repeat_limit < 2 or repeat_window < repeat_limit or max_tools_per_reply < 1:
        raise ValueError("Budget >= 1; repeat_window >= repeat_limit >= 2; max_tools_per_reply >= 1.")

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "system", "content": (
            "Trước tiên phân loại ý định chính của khách theo JSON Schema được cung cấp. "
            "Chỉ trả JSON đủ intent, order_id, phone. Thông tin chưa có phải là null."
        )},
        {"role": "user", "content": question},
    ]
    trace: list[dict[str, Any]] = []
    classification = None
    calls = 0
    rate_limit_retries = 0
    recent_actions: deque[str] = deque(maxlen=repeat_window)

    def finish(reason: str, answer: str) -> AgentResult:
        trace.append({"event": "stop", "reason": reason, "model_calls": calls})
        return AgentResult(reason, answer, calls, classification, trace)

    for step in range(1, budget + 1):
        calls += 1
        phase = "classify" if classification is None else "assist"
        trace.append({"event": "model_call", "step": step, "phase": phase})
        try:
            reply = model.complete(
                messages,
                tools=TOOL_SCHEMAS if classification is not None else None,
                response_schema=IntentClassification.model_json_schema() if classification is None else None,
            )
        except ModelError as exc:
            if exc.kind == "daily_budget":
                return finish("daily_budget_exhausted", "Key đã hết ngân sách ngày. Theo hướng dẫn trường, hạn mức khôi phục lúc 07:00 sáng hôm sau (giờ Việt Nam).")
            if exc.kind == "rate_limit":
                if calls >= budget:
                    return finish("budget_exhausted", "Đã hết ngân sách bước sau lỗi giới hạn tốc độ; không gửi thêm request.")
                if rate_limit_retries >= 3:
                    return finish("rate_limited", "API vẫn giới hạn tốc độ sau 3 lần thử lại có chờ. Đã dừng, hãy thử lại sau.")
                delay = 2 ** rate_limit_retries
                rate_limit_retries += 1
                trace.append({"event": "rate_limit_backoff", "delay_seconds": delay, "retry": rate_limit_retries})
                time.sleep(delay)
                continue
            # Không in exception thô vì có thể chứa thông tin xác thực của provider.
            return finish("model_error", "Không gọi được model. Hãy kiểm tra cấu hình và kết nối API.")

        if classification is None:
            if reply.tool_calls:
                return finish("invalid_response", "Model gọi tool trong bước phân loại; chưa thực hiện tra cứu.")
            messages.append({"role": "assistant", "content": reply.content or ""})
            try:
                classification = IntentClassification.model_validate_json(reply.content or "").model_dump()
            except ValidationError as exc:
                errors = [
                    {"field": ".".join(map(str, error["loc"])), "type": error["type"]}
                    for error in exc.errors()
                ]
                trace.append({"event": "classification_error", "errors": errors})
                messages.append({"role": "user", "content": (
                    "Output chưa đúng schema. Sửa JSON theo các lỗi này: "
                    + json.dumps(errors, ensure_ascii=False)
                )})
                continue
            trace.append({"event": "classification", "data": classification})
            # Thay chỉ dẫn phân loại bằng chỉ dẫn xử lý; không thêm system sau user.
            messages[1] = {"role": "system", "content": (
                "Phân loại đã hợp lệ. Bây giờ xử lý câu hỏi gốc bằng các tool được cung cấp "
                "hoặc trả lời/hỏi lại khách. Không tiếp tục xuất JSON phân loại."
            )}
            continue

        if not reply.tool_calls:
            if not reply.content or not reply.content.strip():
                return finish("invalid_response", "Model trả phản hồi rỗng, chưa thể trả lời khách.")
            return finish("final_answer", reply.content)

        if len(reply.tool_calls) > max_tools_per_reply:
            return finish("tool_limit", "Model đề xuất quá nhiều tool trong một bước; đã dừng trước khi thực thi.")
        ids = [call.id for call in reply.tool_calls]
        if any(not call_id for call_id in ids) or len(set(ids)) != len(ids):
            return finish("invalid_response", "Lời gọi tool thiếu hoặc trùng ID; chưa thực hiện bước này.")
        messages.append({
            "role": "assistant",
            "content": reply.content,
            "tool_calls": [
                {"id": call.id, "type": "function", "function": {
                    "name": call.name, "arguments": call.arguments,
                }}
                for call in reply.tool_calls
            ],
        })
        for call in reply.tool_calls:
            try:
                arguments = json.loads(call.arguments)
            except (ValueError, TypeError):
                arguments = call.arguments
                result = {"status": "invalid_arguments", "message": "Arguments phải là JSON object hợp lệ."}
            else:
                result = None

            key = _action_key(call, arguments)
            recent_actions.append(key)
            if recent_actions.count(key) >= repeat_limit:
                trace.append({"event": "repeated_action", "tool": call.name, "arguments": arguments})
                return finish("loop_detected", "Tra cứu đang lặp lại mà không tiến triển. Đã dừng; cần nhân viên hỗ trợ.")

            if result is None:
                result = execute_tool(call.name, arguments)
            trace.append({
                "event": "tool_result", "step": step, "tool_call_id": call.id,
                "tool": call.name, "arguments": arguments, "result": result,
            })
            messages.append({
                "role": "tool", "tool_call_id": call.id,
                "content": json.dumps(result, ensure_ascii=False),
            })

    return finish("budget_exhausted", "Đã hết ngân sách bước trước khi có câu trả lời cuối. Kết quả tra cứu đã có nằm trong trace.")
