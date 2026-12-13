"""Structured output cho Helpdesk Agent của nhà sách Trang Mới."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class IntentClassification(BaseModel):
    """Kiểm tra cấu trúc output; không tự phân loại hay xác minh nội dung."""

    model_config = ConfigDict(extra="forbid", strict=True)

    intent: Literal[
        "order_status",
        "stock_check",
        "shipping_policy",
        "return_request",
        "cancel_order",
        "unknown",
    ] = Field(
        description=(
            "Ý định chính: tra đơn, tra tồn kho, hỏi chính sách giao hàng, "
            "đổi trả, hủy đơn. Dùng unknown khi chưa rõ hoặc ngoài phạm vi."
        )
    )
    order_id: str | None = Field(
        description="Mã đơn được khách cung cấp; null nếu không có. Không tự bịa mã đơn.",
        min_length=1,
    )
    phone: str | None = Field(
        description=(
            "Số điện thoại được khách cung cấp, giữ ở dạng chuỗi để bảo toàn "
            "số 0 đầu và dấu +; null nếu không có. Không tự suy đoán."
        ),
        min_length=1,
    )
