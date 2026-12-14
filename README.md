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
- [x] 3. Viết 2 tool đọc dữ liệu JSON giả: tra đơn hàng và tra tồn kho.
- [x] 4. Dựng vòng lặp có ngân sách bước và bộ phát hiện lặp; đã xác minh chạy với API thật.
- [x] 5. Chạy 3 câu hỏi mẫu và lưu output vào `runs/buoi1.txt`.

Mỗi mục tương ứng với một commit riêng. Đã triển khai và chạy đủ 5 mục; kết quả chạy model thật được lưu trong `runs/buoi1.txt`.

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

Nếu output sai, Pydantic phát sinh `ValidationError` để code xử lý. Theo slide, đúng schema chỉ đảm bảo cấu trúc hợp lệ, không đảm bảo model đã hiểu đúng ý định hoặc mã đơn thực sự tồn tại. Mục 2 định nghĩa schema; phần gọi model nằm trong vòng lặp ở mục 4.

Tham khảo API: [Pydantic Models](https://pydantic.dev/docs/validation/latest/concepts/models/).

## Hai tool tra cứu (mục 3)

`tools.py` cung cấp hai tool chỉ đọc trên dữ liệu giả trong `data/`. Toàn bộ sách, đơn hàng và số lượng đều hư cấu.

| Tool | Tham số | Dữ liệu | Kết quả |
| --- | --- | --- | --- |
| `track_order` | `order_id`: mã đơn | `data/orders.json` | Trạng thái và danh sách sách trong đơn. |
| `check_stock` | `book_query`: mã sách hoặc tên đầy đủ | `data/inventory.json` | Thông tin sách, số lượng và cờ `in_stock`. |

Tra cứu bỏ khoảng trắng ở hai đầu và không phân biệt hoa thường. Tên sách cần đầy đủ, có dấu; chưa hỗ trợ tìm gần đúng. Sách có số lượng 0 trả `status: "ok"` và `in_stock: false`, khác với `status: "not_found"` khi không có sách trong dữ liệu.

Áp dụng phần Function Calling và Observation trong slide:

- `TOOL_SCHEMAS` mô tả tên, chức năng và JSON Schema tham số của từng tool.
- `execute_tool(name, arguments)` kiểm tra tên trong danh sách cho phép và dùng Pydantic kiểm tra tham số trước khi thực thi.
- Kết quả là dữ liệu có cấu trúc để gửi lại model ở mục 4. Tool không tìm thấy dữ liệu sẽ hướng dẫn hỏi lại khách; lỗi tham số, tool không tồn tại và lỗi đọc dữ liệu có trạng thái riêng.
- Tool chỉ đọc file JSON, không hủy đơn, đổi trả hay thay đổi tồn kho. Đường dẫn dữ liệu dựa trên vị trí `tools.py`, không phụ thuộc thư mục chạy lệnh.

Chạy thử trực tiếp trong PowerShell tại thư mục repository, không cần API key:

```powershell
.\.venv\Scripts\python.exe -X utf8 -c "import json; from tools import execute_tool; print(json.dumps(execute_tool('track_order', {'order_id': 'TM1001'}), ensure_ascii=False, indent=2))"
.\.venv\Scripts\python.exe -X utf8 -c "import json; from tools import execute_tool; print(json.dumps(execute_tool('check_stock', {'book_query': 'BK002'}), ensure_ascii=False, indent=2))"
```

Chạy kiểm tra tool:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Riêng hai tool của mục 3 không cần gọi model. File `runs/buoi1.txt` chứa kết quả chạy toàn bộ agent ở mục 5.

## Vòng lặp agent và model thật (mục 4)

`agent.py` triển khai vòng lặp viết tay, bám phần mô tả `s1_03` (trang 63) và `s1_04` (trang 74–75) trong slide. Thư mục tài liệu hiện chỉ có PDF, chưa có mã nguồn hai demo gốc.

1. Gửi câu hỏi tới model để phân loại thành JSON, dùng schema của mục 2 để kiểm tra. Output sai schema được yêu cầu sửa trong giới hạn ngân sách.
2. Gửi lịch sử, kết quả phân loại và hai tool schema cho model. Model quyết định gọi tool hay trả lời/hỏi lại khách.
3. Harness kiểm tra tên và tham số tool, thực thi tool và thêm kết quả vào lịch sử bằng `role: tool`, gắn đúng `tool_call_id`.
4. Model đọc observation và chọn hành động tiếp theo. Harness tiếp tục hoặc dừng theo các giới hạn dưới đây.

| Điều kiện | Hành vi |
| --- | --- |
| Model trả nội dung và không gọi tool | Dừng với `final_answer`; nội dung có thể là câu trả lời hoặc câu hỏi xin thêm thông tin. |
| Hết `budget` (mặc định 8 lần gọi model) | Dừng với `budget_exhausted`, báo chưa có câu trả lời cuối; giữ các kết quả đã có trong trace. |
| Cùng `(tool, arguments)` xuất hiện lần thứ 3 trong cửa sổ 6 lần đề xuất tool | Dừng với `loop_detected` trước khi thực thi lần thứ 3, đề nghị nhân viên hỗ trợ. |
| Hơn 4 tool trong một phản hồi | Dừng với `tool_limit` trước khi thực thi phản hồi đó. |
| API trả 429 do giới hạn tốc độ | Harness chờ tăng dần 1, 2, 4 giây, tối đa 3 lần thử lại cho cả phiên; mỗi request vẫn tính vào budget. Nếu còn lỗi, dừng với `rate_limited`. |
| API trả 429 với `Budget has been exceeded` | Dừng ngay với `daily_budget_exhausted`, không thử lại. |
| Lỗi API khác hoặc response API bị cắt ngắn | Dừng với `model_error`. Không có retry API ngầm trong adapter. |
| Nội dung rỗng hoặc tool call ID không hợp lệ | Dừng với `invalid_response`. |

Budget tính cả phân loại, các lần sửa JSON và thử lại sau 429, nên tổng số request model không vượt quá giới hạn. Bộ phát hiện lặp chuẩn hóa thứ tự key, khoảng trắng hai đầu và hoa thường của tham số tra cứu. Đây là bộ phát hiện **trùng action**, không phải bộ đo mọi dạng thiếu tiến triển. Khi dừng và đề nghị nhân viên hỗ trợ, chương trình chỉ báo cho khách, chưa tạo ticket hay thực sự chuyển cuộc hội thoại.

### Cấu hình model

`model.py` gọi `POST /chat/completions` theo giao thức tương thích OpenAI; không gửi request tới dịch vụ OpenAI. Cấu hình theo endpoint được cung cấp:

```dotenv
LLM_BASE_URL=https://api-fit.hcmus.edu.vn/v1
LLM_MODEL=Qwen-27B
LLM_API_KEY=
LLM_JSON_MODE=json_schema
```

Trên máy mới, sao chép `.env.example` thành `.env` nếu chưa có, rồi điền key vào `LLM_API_KEY`. Không ghi key vào mã nguồn hoặc README. `.env` đã được Git bỏ qua; `.env.example` chỉ chứa cấu hình mẫu không có key. Biến môi trường có sẵn được ưu tiên hơn `.env`.

Mặc định `json_schema` yêu cầu server ràng buộc output bằng schema. Nếu server không hỗ trợ chế độ này, đổi `LLM_JSON_MODE` thành `json_object` hoặc `prompt` tùy khả năng của server. Cả ba chế độ đều được Pydantic kiểm tra ở phía ứng dụng; chế độ `prompt` chỉ gửi schema trong chỉ dẫn, không bảo đảm model sinh JSON hợp lệ. Không tự động gửi thêm request để thử chế độ khác.

Hướng dẫn FIT-AI do người học cung cấp xác nhận model `Qwen-27B`, endpoint `/v1/chat/completions` và xác thực Bearer. Request dùng header `User-Agent: TrangMoi-Helpdesk/1.0` theo lưu ý về tường lửa của trường. Khi bị giới hạn tốc độ, client áp dụng exponential backoff như yêu cầu; khi hết ngân sách ngày, dừng và thông báo hạn mức khôi phục lúc 07:00 sáng hôm sau theo hướng dẫn.

Đã chạy thành công 3 câu hỏi bằng API thật với `Qwen-27B`, `LLM_JSON_MODE=json_schema` và native tool calling ngày 14/12/2026. Gateway yêu cầu system message ở đầu lịch sử: adapter gộp chỉ dẫn thành một system message duy nhất; khi chuyển từ phân loại sang xử lý, harness thay chỉ dẫn của giai đoạn trước. Tham khảo thêm [tài liệu Function Calling của Qwen](https://qwen.readthedocs.io/en/latest/framework/function_call.html).

### Chạy agent

Từ thư mục repository, cài thêm dependency và chạy bằng model thật:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -X utf8 main.py "Đơn TM1001 đã giao chưa?"
```

Thử giới hạn ngân sách:

```powershell
.\.venv\Scripts\python.exe -X utf8 main.py "Đơn TM1001 đã giao chưa?" --budget 2
```

Output JSON gồm `classification`, `answer`, `stop_reason`, `model_calls` và `trace`. Trace ghi lời gọi model, kết quả phân loại, tool arguments, tool results và lý do dừng; không ghi API key hay suy luận nội bộ của model. Mã thoát 0 khi có `final_answer`, 1 khi dừng bất thường và 2 khi cấu hình/tham số CLI sai.

CLI luôn gọi model thật, không có chế độ giả lập thay thế âm thầm. Các bài kiểm tra dùng model có kịch bản cố định chỉ để kiểm tra harness và mock HTTP để kiểm tra adapter:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Kết quả chạy 3 câu hỏi (mục 5)

Chạy từng câu bằng `main.py` và xem output trực tiếp trong terminal:

```powershell
.\.venv\Scripts\python.exe -X utf8 main.py "Đơn TM1001 của mình đã giao cho đơn vị vận chuyển chưa?"
.\.venv\Scripts\python.exe -X utf8 main.py "Sách Những ngày đọc sách còn hàng không?"
.\.venv\Scripts\python.exe -X utf8 main.py "Bạn kiểm tra giúp đơn TM9999 của mình đang ở đâu?"
```

Các lệnh sử dụng key trong `.env`, gọi API có tính vào hạn mức của trường và không tự sửa file output đã lưu. Muốn lưu một lượt chạy mới trong PowerShell, thêm `| Out-File -Encoding utf8 runs/buoi1.txt` vào lệnh đầu (ghi đè file), rồi thêm `| Out-File -Encoding utf8 -Append runs/buoi1.txt` vào hai lệnh sau. Khi đó file chứa lần lượt ba output JSON. Kiểm tra từng kết quả trước khi nộp; không coi lỗi API là lượt chạy thành công.

Kết quả lượt chạy ngày 14/12/2026:

| Câu hỏi | Tool | Kết quả thực tế | Số lần gọi model | Điều kiện dừng |
| --- | --- | --- | --- | --- |
| Đơn TM1001 của mình đã giao cho đơn vị vận chuyển chưa? | `track_order` | Đã giao cho đơn vị vận chuyển; đơn gồm 1 cuốn Nhập môn Python. | 3 | `final_answer` |
| Sách Những ngày đọc sách còn hàng không? | `check_stock` | Sách BK002 hết hàng, tồn kho 0. | 3 | `final_answer` |
| Bạn kiểm tra giúp đơn TM9999 của mình đang ở đâu? | `track_order` | Không tìm thấy đơn; đề nghị khách kiểm tra lại mã. | 3 | `final_answer` |

`runs/buoi1.txt` lưu JSON UTF-8 gồm thời điểm chạy (UTC+7), model, endpoint, cấu hình ngân sách, câu hỏi và output thật: phân loại, trace tool, câu trả lời và lý do dừng. File không chứa API key. Ba câu này xác minh luồng thành công, hết hàng và không tìm thấy đơn; ngân sách bước và phát hiện lặp được kiểm tra bằng các test offline có kịch bản cố định.
