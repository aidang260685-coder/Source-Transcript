# Codebase Knowledge Graph Navigation Rule (Graphify)

Dự án này sử dụng mô hình đồ thị tri thức mã nguồn thông qua `graphify`:

## Nguyên tắc:
1. Khi nhận câu hỏi về kiến trúc dự án, luồng Harness hoặc các công cụ trong `tools/`:
   - Ưu tiên tra cứu đồ thị tại `graphify-out/graph.json` hoặc wiki tại `graphify-out/wiki/index.md` (khi đã được sinh).
   - Không đọc chay hàng chục file Python mã nguồn nếu quan hệ caller-callee hoặc pipeline 5 pha đã được mô tả trong đồ thị.
2. Sau khi chỉnh sửa hoặc refactor các module lớn trong `harness/` hoặc `tools/`:
   - Chạy lệnh cập nhật đồ thị bằng `graphify update .` để giữ ngữ cảnh luôn đồng bộ.
