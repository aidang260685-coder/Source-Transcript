# BA & Dev Specification — Hệ thống Quản trị BSC/KPI (TopKPI / Topgen)

> Nguồn phân tích: Video `TOPPION_PRE_TRAINING KHOÁ BSC 21,22.12 HCM.mp4` (38m55s).
> Quy ước nhãn: `[OBS]` quan sát trực tiếp từ UI/âm thanh, `[INF]` suy luận có căn cứ, `[HINT]` gợi ý kỹ thuật cho Dev, `[TBD]` cần BA xác nhận.

## 1. Context & Actor
- **Hệ thống**: TopKPI / Topgen (`topkpi.toppion.com.vn`) `[OBS @00:06]`.
- **Actors**:
  - **Admin**: Toàn quyền cấu hình cơ cấu tổ chức, phân quyền, khởi tạo tài khoản và thiết lập BSC cấp công ty `[OBS @07:00]`.
  - **Trưởng phòng**: Quản trị mô hình xương cá, đo lường KPI và phân bổ tỷ trọng trong phạm vi phòng ban `[OBS @07:12]`.
  - **Nhân viên**: Xem mục tiêu/KPI được giao và báo cáo KPI cá nhân `[OBS @07:50]`.

## 2. Kiến trúc luồng nghiệp vụ tổng thể (9 bước Triển khai BSC)
Quan sát từ thanh điều hướng trái `[IMG-04]`, quy trình triển khai BSC trên hệ thống gồm:
1. **Thiết lập nền tảng**: Cơ cấu tổ chức (Bộ phận, Chức vụ, Nhóm quyền, Nhân viên) `[IMG-02]`, `[IMG-03]`.
2. **Bước 1 — Đánh giá**: Phân khúc, Đối thủ, Điểm mạnh đối thủ, Lợi thế cạnh tranh, Yếu tố thành công ngành `[IMG-04]`.
3. **Bước 2 — Xây dựng Chiến lược**: Phân tích SWOT `[IMG-05]` → Tổ hợp chiến lược SO, WO, ST, WT `[IMG-06]`.
4. **Bước 3 — Kết quả chiến lược**: Gán chỉ tiêu đầu ra (Doanh thu, Lợi nhuận, Khách hàng, Chuyên gia, Chi nhánh, Member) cho từng chiến lược `[IMG-07]`.
5. **Bước 4 — Bản đồ chiến lược / Mục tiêu**: Thiết lập 8–12 mục tiêu trên 4 góc nhìn BSC (Tài chính, Khách hàng, Quy trình, Học hỏi & Phát triển) `[IMG-08]`.
6. **Bước 5–9**: Mô hình Xương cá → Đo lường & chỉ tiêu → Phân bổ Tỷ trọng → Action plan → Phong cách Lãnh đạo & Văn hóa `[IMG-04]`, `[TRANSCRIPT 37:12]`.

## 3. Screen Inventory & Navigation
| Mã | Tên màn hình | Route | Ảnh minh họa |
|---|---|---|---|
| SCR-01 | Dashboard | `/dashboard/` | ![Dashboard](images/IMG-01_0030_dashboard.jpg) |
| SCR-02 | Quản lý bộ phận | `/to-chuc/bo-phan/` | ![Quản lý bộ phận](images/IMG-02_0300_quan-ly-bo-phan.jpg) |
| SCR-04 | Quản lý nhân viên | `/to-chuc/nhan-vien/` | ![Quản lý nhân viên](images/IMG-03_0900_quan-ly-nhan-vien.jpg) |
| SCR-05 | Bước 1: Đánh giá | `/danh-gia/` | ![Bước 1 Đánh giá](images/IMG-04_1700_b1-danh-gia.jpg) |
| SCR-06 | Bước 2: Phân tích SWOT | `/xay-dung-chien-luoc/swot/` | ![Phân tích SWOT](images/IMG-05_2430_b2-phan-tich-swot.jpg) |
| SCR-07 | Bước 2: Xây dựng chiến lược | `/xay-dung-chien-luoc/chien-luoc/` | ![Xây dựng chiến lược](images/IMG-06_2830_b2-xay-dung-chien-luoc.jpg) |
| SCR-08 | Bước 3: Kết quả chiến lược | `/ket-qua-chien-luoc/ket-qua/` | ![Kết quả chiến lược](images/IMG-07_3100_b3-ket-qua-chien-luoc.jpg) |
| SCR-09 | Bước 4: Bản đồ chiến lược | `/ban-do-chien-luoc/` | ![Bản đồ chiến lược](images/IMG-08_3400_b4-ban-do-chien-luoc.jpg) |

## 4. Business Rules (BR-XX)
- **BR-01**: Mỗi doanh nghiệp sử dụng email Admin đã đăng ký với BTC để đăng nhập lần đầu `[TRANSCRIPT 00:55]`.
- **BR-02**: Đơn vị tổ chức chia 2 loại: `Bộ phận` (phòng ban nội bộ) và `Công ty` (công ty con độc lập) `[IMG-02 @03:00]`, `[TRANSCRIPT 03:37]`.
- **BR-03**: Hệ thống có 3 nhóm quyền mặc định (`Admin`, `Trưởng phòng`, `Nhân viên`) và cho phép tạo nhóm quyền tùy chỉnh `[IMG-03 @09:00]`, `[TRANSCRIPT 08:10]`.
- **BR-04**: Yếu tố thành công ngành hỗ trợ tích chọn và chấm điểm định lượng `[TRANSCRIPT 21:51-23:15]`.
- **BR-05**: Bản đồ chiến lược khuyến nghị 8–12 mục tiêu, bắt đầu bằng 8 động từ khóa (`Tăng`, `Giảm`, `Tối đa hóa`, `Cải thiện`, `Cải tiến`, `Duy trì`, `Đảm bảo`, `Phát triển`) `[IMG-08 @34:00]`, `[TRANSCRIPT 33:57]`.
- **BR-06**: Mục tiêu tầng trên (Tài chính) phải được mục tiêu tầng dưới bổ trợ theo quan hệ nhân-quả `[TRANSCRIPT 35:28]`.
- **BR-07**: Xóa mục tiêu trên Bản đồ chiến lược đã liên kết Mô hình xương cá bắt buộc hiển thị hộp thoại xác nhận `[IMG-08 @34:00]`.

## 5. Data & API Hints `[HINT]`
- `[HINT]` Cây bộ phận (`SCR-02`) cần cấu trúc tự tham chiếu `parent_id`, `unit_type` (`DEPARTMENT | COMPANY`), `sort_order`.
- `[HINT]` Chức năng Import Excel (`SCR-02`, `SCR-03`, `SCR-04`) cần endpoint `GET /template` và `POST /import` (validate `.xls/.xlsx`).
- `[HINT]` Bản đồ chiến lược (`SCR-09`) cần ràng buộc khóa ngoại/cảnh báo khi xóa mục tiêu đã gắn `fishbone_nodes`.

## 6. Acceptance Criteria (Given / When / Then)
- **AC-01 (Import bộ phận)**: *Given* Admin tải file Excel mẫu ở `SCR-02`, *When* điền đúng cột và Upload, *Then* cây bộ phận cập nhật đầy đủ các cấp cha-con. *(Negative: file sai định dạng → báo lỗi, không ghi DB)*.
- **AC-02 (Xóa mục tiêu có liên kết)**: *Given* mục tiêu trên `SCR-09` đã nối sang Mô hình xương cá, *When* bấm xóa, *Then* hệ thống bật popup xác nhận trước khi xóa `[IMG-08]`.

## 7. Traceability Matrix
| Business Rule | Nguồn bằng chứng | Acceptance Criteria |
|---|---|---|
| BR-02 | `IMG-02`, `TRANSCRIPT 03:37` | AC-01 |
| BR-07 | `IMG-08` | AC-02 |

## 8. Edge Cases & TBD (Cần BA xác nhận)
- `[TBD]` Chi tiết màn hình Bước 5–9 (Mô hình Xương cá, Đo lường, Phân bổ tỷ trọng, Action plan) chỉ được giới thiệu khái quát ở cuối video, chưa có thao tác chi tiết.
- `[TBD]` Công thức tính điểm tổng hợp trên Dashboard (`/dashboard/`) và cơ chế đồng bộ cache cục bộ ở menu 3 chấm (`SCR-02`).
