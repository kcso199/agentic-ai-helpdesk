# Helpdesk Agent — Nhà sách Trang Mới

Bài lab Buổi 1 của lớp Agentic AI: xây dựng Helpdesk Agent tối thiểu cho một doanh nghiệp hư cấu.

## Doanh nghiệp

**Trang Mới** là nhà sách trực tuyến hư cấu, chuyên bán sách văn học, sách kỹ năng và sách công nghệ bằng tiếng Việt. Khách hàng đặt sách online và nhận hàng qua dịch vụ giao hàng.

Helpdesk Agent hỗ trợ tiếp nhận yêu cầu của khách hàng. Trong phạm vi buổi 1, hai chức năng tra cứu dự kiến là kiểm tra trạng thái đơn hàng và kiểm tra tồn kho sách trên dữ liệu JSON giả lập.

## 5 loại yêu cầu khách hàng thường gửi

| STT | Loại yêu cầu | Ví dụ từ khách hàng |
| --- | --- | --- |
| 1 | Tra cứu trạng thái đơn hàng | “Đơn TM1001 của mình đã được giao cho đơn vị vận chuyển chưa?” |
| 2 | Kiểm tra tồn kho sách | “Sách Nhập môn Python còn hàng không?” |
| 3 | Hỏi chính sách giao hàng | “Nhà sách có giao đến Đà Nẵng không, phí giao hàng bao nhiêu?” |
| 4 | Yêu cầu đổi hoặc trả sách | “Sách trong đơn TM1002 bị rách trang, mình muốn đổi cuốn khác.” |
| 5 | Yêu cầu hủy đơn hàng | “Mình muốn hủy đơn TM1003 vì đặt nhầm sách.” |

Các tên sách, mã đơn hàng và tình huống trên chỉ là ví dụ giả lập phục vụ bài học. Việc liệt kê yêu cầu đổi trả và hủy đơn không có nghĩa agent được quyền tự thực hiện các hành động này.

## Tiến độ Lab Buổi 1

- [x] 1. Chọn doanh nghiệp hư cấu và ghi 5 loại yêu cầu khách hàng vào README.
- [x] 2. Định nghĩa schema Pydantic gồm `intent`, `order_id`, `phone`.
- [ ] 3. Viết 2 tool đọc dữ liệu JSON giả: tra đơn hàng và tra tồn kho.
- [ ] 4. Dựng vòng lặp có ngân sách bước và bộ phát hiện lặp.
- [ ] 5. Chạy 3 câu hỏi mẫu và lưu output vào `runs/buoi1.txt`.

Mỗi mục tương ứng với một commit riêng. Hiện tại đã hoàn thành mục 1 và 2.

## Schema phân loại ý định (mục 2)

`schemas.py` định nghĩa `IntentClassification` bằng Pydantic `BaseModel`, `Literal` và `Field`, áp dụng phần Structured Output và Validation trong slide buổi 1 (trang 27–34).

| Trường | Kiểu dữ liệu | Ý nghĩa |
| --- | --- | --- |
| `intent` | Một giá trị trong danh sách cho phép | `order_status`, `stock_check`, `shipping_policy`, `return_request`, `cancel_order`; dùng `unknown` khi chưa rõ hoặc ngoài phạm vi. |
| `order_id` | Chuỗi không rỗng hoặc `null` | Mã đơn khách cung cấp; không có thì trả `null`. |
| `phone` | Chuỗi không rỗng hoặc `null` | Số điện thoại khách cung cấp; không có thì trả `null`. Dùng chuỗi để giữ số 0 đầu. |

Output phải có đủ ba trường. Schema từ chối trường thừa, sai kiểu dữ liệu và intent ngoài danh sách. `null` là giá trị hợp lệ cho thông tin chưa có, khác với việc bỏ quên trường trong output.

### Cài đặt trên Windows PowerShell

Yêu cầu Python 3.10 trở lên. Chạy trong thư mục repository:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Ví dụ kiểm tra output có cấu trúc

Đoạn Python dưới đây minh họa kiểm tra JSON đầu ra giả định của model; chưa gọi LLM hay thực hiện tra cứu:

```python
from schemas import IntentClassification

raw_output = '{"intent":"order_status","order_id":"TM1001","phone":null}'
result = IntentClassification.model_validate_json(raw_output)
print(result.model_dump_json(indent=2))

# Sinh JSON Schema để tích hợp structured output ở bước triển khai agent.
json_schema = IntentClassification.model_json_schema()
```

Nếu output sai, Pydantic phát sinh `ValidationError` để code xử lý. Theo slide, đúng schema chỉ đảm bảo cấu trúc hợp lệ, không đảm bảo model đã hiểu đúng ý định hoặc mã đơn thực sự tồn tại. Mục 2 mới định nghĩa schema; phần gọi model, tool và vòng lặp được triển khai sau.

Tham khảo API: [Pydantic Models](https://pydantic.dev/docs/validation/latest/concepts/models/).
