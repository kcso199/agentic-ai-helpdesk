"""Adapter Chat Completions cho endpoint của người dùng, không có retry ngầm."""

import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

from agent import ModelError, ModelReply, ToolCall


class _Function(BaseModel):
    name: str
    arguments: str


class _ToolCall(BaseModel):
    id: str
    type: str
    function: _Function


class _Message(BaseModel):
    content: str | None = None
    tool_calls: list[_ToolCall] | None = None


class _Choice(BaseModel):
    finish_reason: str
    message: _Message


class _Response(BaseModel):
    choices: list[_Choice]


class APIModel:
    def __init__(self, base_url: str, api_key: str, model: str, *, json_mode: str = "json_schema", timeout: float = 60):
        if not base_url.startswith("https://") or not api_key.strip() or not model.strip():
            raise ValueError("Cần HTTPS base URL, tên model và API key không rỗng.")
        if json_mode not in {"json_schema", "json_object", "prompt"}:
            raise ValueError("LLM_JSON_MODE phải là json_schema, json_object hoặc prompt.")
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.api_key = api_key
        self.model = model
        self.json_mode = json_mode
        self.timeout = timeout

    @classmethod
    def from_env(cls):
        load_dotenv(Path(__file__).resolve().parent / ".env", override=False)
        return cls(
            os.getenv("LLM_BASE_URL", "https://api-fit.hcmus.edu.vn/v1"),
            os.getenv("LLM_API_KEY", ""),
            os.getenv("LLM_MODEL", "Qwen-27B"),
            json_mode=os.getenv("LLM_JSON_MODE", "json_schema"),
        )

    def complete(self, messages, *, tools=None, response_schema=None) -> ModelReply:
        # Gateway Qwen yêu cầu một system message duy nhất ở đầu lịch sử.
        system_parts = [message["content"] for message in messages if message["role"] == "system"]
        conversation = [message for message in messages if message["role"] != "system"]
        payload = {"model": self.model, "stream": False}
        if response_schema is not None:
            # Schema luôn nằm trong prompt, kể cả khi server chưa hỗ trợ constrained output.
            system_parts.insert(0, (
                "Output phải là JSON theo schema: " + json.dumps(response_schema, ensure_ascii=False)
            ))
            if self.json_mode == "json_schema":
                payload["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {"name": "intent_classification", "strict": True, "schema": response_schema},
                }
            elif self.json_mode == "json_object":
                payload["response_format"] = {"type": "json_object"}
        payload["messages"] = (
            [{"role": "system", "content": "\n\n".join(system_parts)}] if system_parts else []
        ) + conversation
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        request = Request(
            self.url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + self.api_key,
                "User-Agent": "TrangMoi-Helpdesk/1.0",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = _Response.model_validate_json(response.read())
        except HTTPError as exc:
            # Chỉ dùng body để phân loại 429; không đưa body/header thô vào log.
            status = exc.code
            try:
                body = exc.read(8192).decode("utf-8", errors="replace").casefold() if status == 429 else ""
            except OSError:
                body = ""
            finally:
                exc.close()
            if status == 429:
                kind = "daily_budget" if "budget has been exceeded" in body else "rate_limit"
                raise ModelError("API HTTP 429", kind=kind) from None
            raise ModelError(f"API HTTP {status}") from None
        except (URLError, OSError, ValueError, ValidationError):
            raise ModelError("Không kết nối được API hoặc response không đúng giao thức.") from None

        if not result.choices:
            raise ModelError("API không trả choices.")
        choice = result.choices[0]
        if choice.finish_reason not in {"stop", "tool_calls"}:
            raise ModelError("API dừng bất thường hoặc output bị cắt ngắn.")
        calls = choice.message.tool_calls or []
        if any(call.type != "function" for call in calls):
            raise ModelError("API trả loại tool không được hỗ trợ.")
        return ModelReply(
            content=choice.message.content,
            tool_calls=[ToolCall(call.id, call.function.name, call.function.arguments) for call in calls],
        )
