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

### 2.1. Luồng dữ liệu tạo Dashboard tổng quan (`/dashboard/`)
Để Dashboard hiển thị hiệu suất (Tháng/Quý/Năm, tỷ lệ hoàn thành, việc cần làm), dữ liệu đi qua 4 khối bắt buộc:
1. **Cơ cấu & Phân quyền (`Thiết lập`)**: Xác định cấp xem/nhập liệu (Công ty / Phòng ban / Cá nhân).
2. **Mục tiêu & KPI (`Bước 4–5`)**: Bản đồ chiến lược bẻ xuống Mô hình Xương cá thành danh sách KPI từng cấp.
3. **Chỉ tiêu (Target) & Tỷ trọng (Weight %) (`Bước 6–7`)**: Gán mức chuẩn 100% và trọng số cho từng KPI.
4. **Kết quả thực tế (Actual) & Action Plan (`Bước 8 & Báo cáo KPIs`)**: Nhập số thực đạt định kỳ để hệ thống tính `% Đạt = Actual / Target` và `Điểm quy đổi = % Đạt × Weight`, tổng hợp lên Dashboard.

### 2.2. Khối dữ liệu Đánh giá hiện trạng (Đầu vào cho Kế hoạch kinh doanh & BSC)
Để BA có đủ căn cứ thiết kế phân hệ lập kế hoạch kinh doanh và nối sang SWOT/BSC, **Bước 1: Đánh giá (`/danh-gia/`)** `[IMG-04]` chuẩn hóa 5 nhóm dữ liệu đầu vào:
1. **Hiện trạng quy mô**: Số lượng chi nhánh, năng lực vận hành hiện tại `[TRANSCRIPT 15:10]`.
2. **Phân khúc khách hàng**: Phân khúc mục tiêu hiện tại vs. định hướng phân khúc tương lai `[TRANSCRIPT 16:04]`.
3. **Đối thủ cạnh tranh & Điểm mạnh đối thủ**: Danh sách đối thủ trực tiếp theo từng nhóm (Tư vấn, Công nghệ, Đào tạo) và điểm mạnh cốt lõi của họ `[IMG-04 @17:00]`.
4. **Lợi thế cạnh tranh của doanh nghiệp**: Các điểm khác biệt tạo giá trị vượt trội so với đối thủ `[IMG-04 @17:00]`.
5. **7 Yếu tố thành công ngành (KSF)**: Tích chọn và chấm điểm định lượng mức độ đáp ứng của doanh nghiệp `[TRANSCRIPT 21:51-23:15]`.
→ **Giá trị cho BA**: Toàn bộ 5 nhóm dữ liệu này được dùng làm ngữ cảnh đầu vào tự động/tham chiếu cho **Bước 2 (SWOT & Tổ hợp chiến lược SO/WO/ST/WT)** và **Bước 3 (Kết quả chiến lược)**.

### 2.3. Các mô hình Xây dựng Chiến lược (SWOT → TOWS → Kết quả chiến lược)
Phần Xây dựng chiến lược (Bước 2–3) vận hành theo chuỗi 3 mô hình liên hoàn:
1. **Ma trận SWOT 4 góc (`/xay-dung-chien-luoc/swot/`, `IMG-05`)**: Phân tách yếu tố nội tại `(S)` Điểm mạnh, `(W)` Điểm yếu và yếu tố bên ngoài `(O)` Cơ hội, `(T)` Thách thức.
2. **Ma trận Tổ hợp Chiến lược TOWS (`/xay-dung-chien-luoc/chien-luoc/`, `IMG-06`)**: Tổ hợp 4 nhóm chiến lược:
   - `SO` (Điểm mạnh × Cơ hội): Tấn công / tăng trưởng.
   - `WO` (Điểm yếu × Cơ hội): Khắc phục điểm yếu để nắm bắt cơ hội.
   - `ST` (Điểm mạnh × Thách thức): Dùng nội lực vượt qua thách thức.
   - `WT` (Điểm yếu × Thách thức): Phòng thủ / giảm thiểu rủi ro.
3. **Chuyển hóa Chiến lược → Kết quả chiến lược (`/ket-qua-chien-luoc/ket-qua/`, `IMG-07`)**: Gắn từng chiến lược với 6 nhóm chỉ tiêu định lượng (Doanh thu & lợi nhuận, Khách hàng, Chuyên gia & mentor, Tỷ lệ KHPM, Chi nhánh & VPĐD, Số lượng member) làm đầu vào cho **Bản đồ chiến lược BSC (`IMG-08`)**.

### 2.4. Mindmap tổng thể hệ thống BSC/KPI (Cho BA & Dev)
```mermaid
flowchart LR
    ROOT["HỆ THỐNG TOPKPI (BSC/KPI)"]
    ROOT --> M1["1. THIẾT LẬP NỀN TẢNG"]
    M1 --> M1a["Cây Bộ phận (Bộ phận / Công ty)"]
    M1 --> M1b["Cây Chức vụ (TGĐ → Nhân viên)"]
    M1 --> M1c["Nhóm quyền (Admin / Trưởng phòng / NV)"]
    M1 --> M1d["Nhân viên & Import Excel"]

    ROOT --> M2["2. CHIẾN LƯỢC & BẢN ĐỒ BSC"]
    M2 --> M2a["B1: Đánh giá (Phân khúc, Đối thủ, 7 KSF)"]
    M2 --> M2b["B2: SWOT (S/W/O/T) → TOWS (SO/WO/ST/WT)"]
    M2 --> M2c["B3: Kết quả chiến lược (6 nhóm chỉ tiêu)"]
    M2 --> M2d["B4: Bản đồ Thành phần → Công ty (8–12 mục tiêu, mũi tên Nhân-Quả)"]

    ROOT --> M3["3. PHÂN BỔ & THỰC THI"]
    M3 --> M3a["B5: Mô hình Xương cá (Công ty → Phòng ban)"]
    M3 --> M3b["B6–7: Đo lường, Target & Tỷ trọng %"]
    M3 --> M3c["B8: Action Plan"]
    M3 --> M3d["B9: Phong cách Lãnh đạo & Văn hóa"]

    ROOT --> M4["4. BÁO CÁO & DASHBOARD"]
    M4 --> M4a["Nhập liệu Actual định kỳ"]
    M4 --> M4b["Tính điểm (% Đạt × Trọng số)"]
    M4 --> M4c["Dashboard Tháng / Quý / Năm"]
```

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

### 3.1. UI & Component Mapping chi tiết (Phân tích cho BA & Dev)
Quan sát từ các khung hình thực tế (`raw_0001` → `raw_0034` và `IMG-01` → `IMG-08`):
- **Màn hình chọn phân hệ (`raw_0003`)**: Sau đăng nhập, hệ thống có 3 phân hệ chính: `KPI/BSC`, `Văn hóa`, `Quy trình`.
- **Dashboard (`/dashboard/`, `IMG-01` / `raw_0006`)**:
  - **Khối Balanced Scorecard (BSC)**: Hiển thị điểm tổng hợp (vd: `87.98%`), `Tỷ trọng 100%`, `Quỹ điểm đạt: 87.98%`.
  - **Khối BSC Overview**: Biểu đồ Radar 4 trục (*Tài chính, Khách hàng, Quy trình, Học hỏi & Phát triển*).
  - **4 Đồng hồ (Gauge Charts)**: Hiển thị % hoàn thành riêng từng góc nhìn BSC.
  - **Bảng Danh sách Dự án & Cột Việc trong ngày**: Theo dõi tiến độ từng dự án/mục tiêu và nhắc việc cá nhân.
- **Ma trận phân quyền (`Nhóm quyền`)**: Popup **Chỉnh sửa nhóm quyền** thiết kế dạng **Ma trận phân quyền (Permission Matrix)** theo từng module/chức năng × hành động (`Xem`, `Thêm`, `Sửa`, `Xóa`, `Export`, `Import`, `Xét duyệt`).
- **Popup Gợi ý Mô hình 7S (nút Bóng đèn ở Bước 1 & SWOT, `IMG-09 @20:20`)**: Khi bấm biểu tượng bóng đèn trên khối *Điểm mạnh/Điểm yếu*, hệ thống mở popup **Mô Hình 7S** gồm 7 nhóm (`1. Strategy`, `2. Structure`, `3. System`, `4. Style`, `5. Staff`, `6. Skills`, `7. Shared Value`) với checkbox chọn và ô nhập nội dung để đẩy thẳng vào danh sách.
  ![Popup Gợi ý Mô hình 7S](images/IMG-09_2020_goi-y-mo-hinh-7s.jpg)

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
