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
- [ ] 2. Định nghĩa schema Pydantic gồm `intent`, `order_id`, `phone`.
- [ ] 3. Viết 2 tool đọc dữ liệu JSON giả: tra đơn hàng và tra tồn kho.
- [ ] 4. Dựng vòng lặp có ngân sách bước và bộ phát hiện lặp.
- [ ] 5. Chạy 3 câu hỏi mẫu và lưu output vào `runs/buoi1.txt`.

Mỗi mục tương ứng với một commit riêng. Hiện tại mới hoàn thành mục 1.
