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

## 3. Screen Inventory & Navigation (45 Routes / 5 Nhóm Menu)

> Cập nhật từ rà soát trực tiếp trên `https://topkpi.toppion.com.vn/` `[OBS]`.

### 3.0. Global Shell & Header Controls
- **Top Bar / Header**:
  - **Organization Selector (`Tổ chức`)**: Hiển thị tổ chức đang chọn (vd: `Công ty TNHH Kiên Thành Tín`), kèm bộ chọn **Năm (`2026`)** hoặc **Giai đoạn (`Giai đoạn 1`)** tùy ngữ cảnh màn hình.
  - **Active Tabs Indicator**: Nút hiển thị số tab đang mở (vd: `3 tab đang mở`).
  - **App Switcher (`appstore`)** & **Thông báo (bell icon)**.
  - **User Account Menu**: Mở drawer `Tài khoản` gồm: thông tin user & vai trò (`Admin`), `Thay đổi Mật khẩu`, `Ngôn ngữ · Tiếng Việt`, switch `Ẩn header khi cuộn`, và `Đăng xuất`.
- **Sidebar Footer**: Link `License` (`/thiet-lap/license/`), nút `Clear Cache`, và `Version`.
- **Floating Support**: Nút `TICKET` (`Mở hỗ trợ`) cố định góc dưới phải.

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

#### Danh mục đầy đủ 5 nhóm Menu Sidebar `[OBS]`
1. **Tổng quan**: `Bảng kế hoạch` (`/bang-ke-hoach/`), `Dashboard` (`/dashboard/`).
2. **Triển Khai BSC**:
   - `1 · Đánh giá` (`/danh-gia/`)
   - `2 · Xây dựng Chiến lược`: `Phân tích SWOT` (`/xay-dung-chien-luoc/swot/`), `Xây dựng Chiến lược` (`/xay-dung-chien-luoc/chien-luoc/`)
   - `3 · Kết quả chiến lược`: `Lựa chọn chiến lược` (`/ket-qua-chien-luoc/lua-chon/`), `Kết quả chiến lược` (`/ket-qua-chien-luoc/ket-qua/`)
   - `4 · Bản đồ Chiến lược`: `Thành phần` (`/ban-do-chien-luoc-thanh-phan/`), `Công ty` (`/ban-do-chien-luoc/`)
   - `5 · Mô hình Xương cá` (`/buoc5/`)
   - `6 · Đo lường & chỉ tiêu` (`/buoc6/`)
   - `7 · Phân bổ Tỉ trọng` (`/buoc7/`)
   - `8 · Action plan` (`/du-an/`)
3. **Báo Cáo**: `Báo Cáo KPIs` (`/bao-cao-kpis/`), `Xét duyệt báo cáo` (`/xet-duyet-bao-cao/`), `Thống kê báo cáo KPI` (`/thong-ke-bao-cao-kpis/`), `KPI không đạt` (`/thong-ke-kpi-khong-dat/`), `Tổng hợp` (`/tong-hop-ca-nhan/`).
4. **Thiết Lập**:
   - `Cơ cấu tổ chức`: `Danh Sách Bộ Phận` (`/to-chuc/bo-phan/`), `Danh Sách Chức vụ` (`/to-chuc/chuc-vu/`), `Danh Sách Nhân Viên` (`/to-chuc/nhan-vien/`), `Nhóm quyền` (`/role-group/`), `Quyền xét duyệt` (`/role-approve/`)
   - `Cấu hình Email`: `Thời gian gửi mail` (`/cau-hinh-email/thoi-gian-gui-mail/`), `Cấu hình SMTP` (`/cau-hinh-email/cau-hinh-smtp/`), `Email Template` (`/cau-hinh-email/mau-mail/`)
   - `Thư viện KPIs`: `KPIs Chung` (`/kpi-chung/`), `KPIs ngoại lệ` (`/kpi-ngoai-le/`), `KPIs IPOO` (`/kpiipoo/`), `Danh sách KPIs` (`/thu-vien-kpi/`), `Ngắt hiệu suất KPI` (`/hieu-suat-kpi/`)
   - `Cấu hình`: `Giai đoạn` (`/giai-doan/`), `Công thức KPI` (`/kpi-cong-thuc/`), `Cấu hình toàn cục` (`/cau-hinh-chung/`), `Thiết lập license` (`/thiet-lap/license/`)
   - `Danh Sách Đơn Vị` (`/thiet-lap/don-vi-do-luong/`)
   - `Chuyển dữ liệu` (`/chuyen-du-lieu/`)
   - `Thiết lập API`: `API đồng bộ dữ liệu` (`/thiet-lap/api-sync-data/`), `API cơ cấu tổ chức` (`/thiet-lap/api-co-cau/`), `Thông báo đồng bộ cơ cấu` (`/thiet-lap/api-co-cau/thong-bao/`), `Whitelist API URL` (`/thiet-lap/api-url-whitelist/`)
   - `Thiết lập ngôn ngữ`: `Ngôn ngữ` (`/thiet-lap/languages/`)
5. **Hệ thống**: `File Logs` (`/logfiles/`), `Hướng dẫn sử dụng` (`/huong-dan/`), `Có gì mới` (`/whats-new/`).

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

### 3.2. Đặc tả UI & Component chi tiết từng phân hệ (Rà soát thực tế) `[OBS]`

#### A. Tổng quan
- **Dashboard (`/dashboard/`)**: Toolbar (`Reload`, `Layout toggle`, `Bộ lọc` [khoảng thời gian + tần suất `Tháng/Quý/6 Tháng/Năm`], `Download`, `Báo Cáo BSC`); khi chưa có dữ liệu hiển thị empty state `Chưa có mục tiêu` + CTA `Bước tiếp theo` và card `Việc trong ngày`.
- **Bảng kế hoạch (`/bang-ke-hoach/`)**: Bộ lọc năm + `Cập nhật lại dữ liệu`; 7 KPI summary cards (`Tổng công việc`, `Đang triển khai`, `Đã kết thúc`, `Bắt đầu hôm nay`, `Kết thúc hôm nay`, `Chưa triển khai`, `Trễ tiến độ`); bảng cây phân cấp theo 3 giai đoạn (`XÂY DỰNG CHIẾN LƯỢC`, `TRIỂN KHAI BSC CÔNG TY VÀ PHÒNG BAN`, `TRIỂN KHAI BSC PHÒNG BAN VÀ NHÂN VIÊN`) với cột `Triển khai`, `Bắt đầu`, `Kết thúc`, `Thành phần tham dự`, `Hoàn thành`, `Tổng`, `Báo cáo`.

#### B. Triển Khai BSC (8 bước)
- **Bước 1 (`/danh-gia/`)**: Chọn `Giai đoạn`, toggle `Tổng quan` / `Chi tiết`, nút `Lưu`; 6 khối đánh giá (`Điểm mạnh công ty`, `Bức tranh tầm nhìn`, `Yếu tố thành công ngành`, `Điểm mạnh đối thủ`, `Đối thủ`, `Lợi thế cạnh tranh của doanh nghiệp`).
- **Bước 2 (`/xay-dung-chien-luoc/swot/`, `/chien-luoc/`)**: Ma trận SWOT 4 góc `(S/W/O/T)` và 4 card chiến lược `SO / WO / ST / WT` kèm nút `Tạo chiến lược`.
- **Bước 3 (`/ket-qua-chien-luoc/lua-chon/`, `/ket-qua/`)**: Header lợi thế cạnh tranh + `Lưu`; chọn và gán kết quả cho từng chiến lược SO/WO/ST/WT.
- **Bước 4 (`/ban-do-chien-luoc-thanh-phan/`, `/ban-do-chien-luoc/`)**: Chọn năm/giai đoạn, danh sách lợi thế cạnh tranh và vùng vẽ Bản đồ chiến lược.
- **Bước 5 (`/buoc5/`)**: Chọn năm + `Lưu`, không gian thiết kế Mô hình Xương cá.
- **Bước 6 (`/buoc6/`)**: Chọn năm + `Lưu` + `KPI ngoại lệ`, bảng 15 cột (`Phương diện`, `Mục tiêu`, `KPI`, `Định nghĩa`, `Đơn vị`, `Loại KPI`, `Min`, `Ngưỡng chấp nhận`, `Chỉ tiêu 2026`, `Max`, `Bộ phận cung cấp dữ liệu`, `Tần suất báo cáo`, `Hình thức tính`, `Loại báo cáo`, `Ghi chú`).
- **Bước 7 (`/buoc7/`)**: Chọn năm, ma trận phân bổ tỉ trọng `%` cho mục tiêu và KPI.
- **Bước 8 (`/du-an/`)**: `Báo cáo nhanh`, tab vai trò (`Việc phụ trách`, `Việc đã giao`, `Việc hỗ trợ`), 6 card thống kê (`Tổng dự án`, `Tổng ngân sách` VNĐ, `Đã hoàn thành`, `Chưa bắt đầu`, `Đang triển khai`, `Trễ tiến độ`) và panel `Dự án - Tiến độ` (`Tạo dự án`).

#### C. Báo Cáo
- **Báo Cáo KPIs (`/bao-cao-kpis/`)**: Nút `Thống kê báo cáo KPIs`, `Báo cáo nhanh`, `Báo cáo từ API`; 2 tab (`KPIs Phụ Trách`, `KPIs Cung Cấp Dữ Liệu`); 6 bộ đếm trạng thái và bảng 15 cột nhập `Thực tế`, `Thực tế Chờ duyệt`, `Min / Ngưỡng / Chỉ tiêu / Max`.
- **Xét duyệt báo cáo (`/xet-duyet-bao-cao/`)**: Lọc `Phòng ban`, `Nhân viên`, `Tìm mục tiêu / KPI`, kỳ báo cáo, `Người xét duyệt`; tab trạng thái (`Chờ duyệt`, `Chờ tôi duyệt`, `Đã duyệt`, `Không duyệt`, `Tất cả`); toggle `Nhóm / Không nhóm`, `Mở rộng / Thu gọn`.
- **Thống kê báo cáo KPI (`/thong-ke-bao-cao-kpis/`) & Tổng hợp (`/tong-hop-ca-nhan/`)**: Switch `Bộ phận / Nhân viên`, tìm kiếm, checkbox `Chọn tất cả`, cây đơn vị và nút `Xem báo cáo`.
- **KPI không đạt (`/thong-ke-kpi-khong-dat/`)**: 8 card thống kê cảnh báo, bộ lọc `Phạm vi` & `Nguyên nhân`, bảng 6 cột (`KPI`, `Phụ trách`, `Phạm vi`, `Kỳ liên tiếp`, `Nguyên Nhân`, `Thao tác`).

#### D. Thiết Lập
- **Cơ cấu tổ chức**:
  - `Bộ phận` (`/to-chuc/bo-phan/`): `Thêm mới`, `Tái cơ cấu`, bảng có `SyncID`, `Nhân sự nhập dữ liệu`, `Loại`.
  - `Chức vụ` (`/to-chuc/chuc-vu/`): `Thêm mới`, bảng phân trang (`Tên`, `Mô tả`, `SyncID`, `Trạng thái`, `Thao tác`).
  - `Nhân viên` (`/to-chuc/nhan-vien/`): Hiển thị quota license (`BSC 1 / 10 user`), bảng 16 cột (`Họ & tên`, `Chức vụ`, `Bộ phận`, `Nhóm quyền`, `Ngày áp dụng KPI`, `Phân hệ`, `SyncID`, ...).
  - `Nhóm quyền` (`/role-group/`): Tab theo phân hệ (`BSC`, `Văn hóa`, `Quy trình`).
  - `Quyền xét duyệt` (`/role-approve/`): Bảng cấu hình `Module`, `Xét duyệt theo`, `Cấp xét duyệt`.
- **Cấu hình Email**: `Thời gian gửi mail` (lịch chạy theo `Function`), `Cấu hình SMTP` (form + `Test cấu hình` + bảng gợi ý provider), `Email Template` (11 mẫu hệ thống sẵn có).
- **Thư viện KPIs**: `KPIs Chung`, `KPIs ngoại lệ` (bảng 15 cột), `KPIs IPOO`, `Danh sách KPIs`, `Ngắt hiệu suất KPI` (bảng lưới `T1`–`T12` theo `Trưởng phòng`).
- **Cấu hình**: `Giai đoạn`, `Công thức KPI`, `Cấu hình toàn cục` (cảnh báo KPI 3 kỳ liên tiếp, ngày khóa báo cáo toàn cục/hàng tháng, quy tắc ngắt 15 ngày, 2 bảng thang điểm & màu đồng hồ BSC), `Thiết lập license` (nhập key, xem hạn dùng & số user).
- **Danh Sách Đơn Vị (`/thiet-lap/don-vi-do-luong/`)**: Giao diện Master-Detail (danh sách trái + form `Chi tiết` phải: `Tên Đơn Vị`, `Loại`, `Hình thức tính`).
- **Chuyển dữ liệu (`/chuyen-du-lieu/`)**: Cảnh báo ghi đè không hoàn tác + chọn `Từ Năm *` → `Đến Năm *` + 6 nhóm dữ liệu (`Mục tiêu/Xương cá/KPIs`, `Báo cáo KPIs`, `Tỉ trọng`, `Action Plan`, `KPI IPOO`, `KPI Chung`).
- **Thiết lập API**: `API đồng bộ dữ liệu`, `API cơ cấu tổ chức`, `Thông báo đồng bộ cơ cấu` (card `Mới / Thay đổi / Cảnh báo / Thiếu trên API` + lịch sử & chi tiết đợt đồng bộ), `Whitelist API URL`.
- **Ngôn ngữ (`/thiet-lap/languages/`)**: Đã có route nhưng vùng `main` hiện chưa render nội dung `[OBS]`.

#### E. Hệ thống
- **File Logs (`/logfiles/`)**: `Test kết nối` (hiển thị latency ms), lọc `Tất cả / Theo tổ chức`, cây `Menu Chức năng`, khoảng ngày, bảng 5 cột (`Type`, `Mới`, `Cũ`, `Người cập nhật`, `Thời gian`).
- **Hướng dẫn sử dụng (`/huong-dan/`)**: Ô tìm kiếm + 2 tab (`Video hướng dẫn`, `Hướng dẫn thao tác`).
- **Có gì mới (`/whats-new/`)**: Tìm kiếm + lọc loại (`Tất cả`, `Mới`, `Cải tiến`, `Sửa lỗi`) + lọc phân hệ.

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
- `[OBS]` Trang `/thiet-lap/languages/` hiện chỉ render khung shell/header, vùng `main` trống (cần Dev kiểm tra route/component).
- `[OBS]` Một số asset phụ từ domain ngoài (`finder.toppion.com.vn` cho CKEditor/file-manager và `tickets.toppion.com.vn`) trả lỗi kết nối/script khi tải trang, cần kiểm tra cấu hình môi trường.

## 9. Dữ liệu & Mẫu có sẵn trên Hệ thống (Pre-seeded Templates) `[OBS]`

> Trích xuất ở chế độ chỉ xem từ `https://topkpi.toppion.com.vn/` (tài khoản `Công ty TNHH Kiên Thành Tín`).

### 9.1. Bước 1: Đánh giá (`/danh-gia/` — `Giai đoạn 1`)
- **Điểm mạnh công ty (5 mục)**:
  1. Thương hiệu riêng (`KYO`, `WIN`, `YAMATACHI`, `TAKA`) sản xuất theo mô hình OEM: chủ động nguồn hàng, chất lượng và giá bán; có phòng lab kiểm định chất lượng.
  2. Mạng lưới hơn 500 đại lý toàn quốc, phủ mạnh thị trường nông – lâm – ngư nghiệp.
  3. Danh mục rộng hơn 3.500 mã vòng bi, dây curoa, sản phẩm bôi trơn; phân phối thêm `MICHELIN`, `NACHI`, `ASAHI`.
  4. Bán đa kênh: đại lý, kênh OEM cho nhà máy và doanh nghiệp chế tạo máy, TMĐT/online (TikTok).
  5. Hơn 14 năm hoạt động (từ 2012), đạt ISO 9001; BSC công ty và phòng ban đã chuẩn hóa, đang số hóa trên AMIS.
- **Yếu tố thành công ngành (7 mục)**: `Sẵn hàng đủ mã, giao nhanh`; `Chất lượng ổn định, nguồn gốc và chứng từ rõ ràng`; `Giá cạnh tranh nhờ chủ động nguồn hàng`; `Mạng lưới phân phối phủ rộng, chính sách kênh ổn định`; `Tư vấn kỹ thuật, chọn mã thay thế tương đương`; `Quản trị tồn kho và vốn lưu động hiệu quả với hàng nghìn mã`; `Thương hiệu được thợ, kỹ thuật viên tin dùng`.
- **Điểm mạnh đối thủ (3 mục)**: Thương hiệu quốc tế (uy tín, chỉ định hãng, hỗ trợ kỹ thuật); Hàng Trung Quốc giá rẻ (giá thấp, nguồn cung dồi dào); Shop TMĐT (giá thấp, livestream, giao nhanh, bán lẻ trực tiếp).
- **Đối thủ (3 nhóm)**: Kênh OEM/nhà máy (`SKF`, `NSK`, `Gates`, `Bando`…); Kênh đại lý (nhà nhập khẩu, OEM khác, hàng TQ giá rẻ); Kênh TMĐT (Shopee, TikTok Shop).
- **Lợi thế cạnh tranh (3 mục)**: Giá cạnh tranh nhờ chủ động nguồn hàng; Mạng lưới phân phối phủ rộng, chính sách kênh ổn định; Thương hiệu được thợ, kỹ thuật viên tin dùng.
- **Quy mô & Thị phần (`Chi tiết`)**: Khung so sánh Hiện tại (`2026`) vs. Tương lai (`2029`) với các trường Doanh thu, Lợi nhuận, Số đại lý, Số khách hàng nhà máy.

### 9.2. Danh sách Đơn vị đo lường (`/thiet-lap/don-vi-do-luong/`)
- **Loại `Số`**: `#` (`Hình thức tính: Tổng`), `%`, `Tỷ đồng`, `USD`, `Thùng`, `Triệu đồng`, `Ngày`, `Giờ`, `Phút`, `VNĐ`, `Thời gian hoàn thành` *(lưu ý: dữ liệu hiện có trùng lặp `Thùng` 3 lần, `Tỷ đồng` 2 lần)*.
- **Loại `Thang đo`**: `Yes/no`.

### 9.3. Email Template (`/cau-hinh-email/mau-mail/` — 11 mẫu hệ thống `v1`)
1. `Đăng ký thành viên mới` — Thông báo đăng ký thành viên mới
2. `Yêu cầu báo cáo KPIs` — Nhắc người dùng gửi báo cáo KPIs
3. `Bắt đầu học Đào tạo BSC` — Thông báo bắt đầu khóa học
4. `Kết thúc học Đào tạo BSC` — Thông báo hoàn thành khóa học
5. `Bắt đầu bảng kế hoạch` — Thông báo bắt đầu bảng kế hoạch
6. `Kết thúc bảng kế hoạch` — Thông báo kết thúc bảng kế hoạch
7. `Bắt đầu công việc Action plan` — Thông báo bắt đầu Action plan
8. `Kết thúc công việc Action plan` — Thông báo kết thúc Action plan
9. `Báo cáo công việc Action plan` — Thông báo báo cáo Action plan
10. `Khôi phục mật khẩu` — Email khôi phục mật khẩu
11. `Xác nhận khôi phục mật khẩu` — Email xác nhận khôi phục mật khẩu

### 9.4. Thư viện KPIs & Công thức (`/thu-vien-kpi/`, `/kpi-chung/`, `/kpi-cong-thuc/`)
- Hiện tại cả 3 màn hình đều **chưa có dữ liệu mẫu** (`0` bản ghi).

---

## 10. Bổ sung Đặc tả Kỹ thuật cho BA & Dev `[HINT]`

### 10.1. Data Model / ERD (Core Tables & Relationships)
- **Tổ chức & Phân quyền**:
  - `departments (id, parent_id, name, short_name, unit_type[DEPARTMENT|COMPANY], data_entry_user_id, sync_id, status)`
  - `positions (id, name, description, sync_id, status)`
  - `employees (id, full_name, phone, position_id, department_id, role_group_id, work_start_date, kpi_apply_date, status, sync_id)`
  - `role_groups (id, module[BSC|CULTURE|PROCESS], name, permissions_json)`
  - `approval_roles (id, name, module, approve_by[DEPARTMENT|POSITION|USER], approval_levels)`
- **Chiến lược & Bản đồ BSC**:
  - `assessments (id, period_id, section[STRENGTH|VISION|KSF|COMPETITOR_STRENGTH|COMPETITOR|ADVANTAGE], content, sort_order)`
  - `swot_items (id, period_id, quadrant[S|W|O|T], content, source_7s_group)`
  - `tows_strategies (id, period_id, group[SO|WO|ST|WT], title, is_selected)`
  - `strategy_maps (id, year, level[COMPONENT|COMPANY], perspective[FINANCE|CUSTOMER|PROCESS|LEARNING], objective_name, parent_objective_id)`
- **KPI, Báo cáo & Action Plan**:
  - `kpi_definitions (id, year, objective_id, name, definition, unit_id, kpi_type, formula_id, frequency[MONTH|QUARTER|HALF_YEAR|YEAR], calc_method, report_type, provider_dept_id, owner_id)`
  - `kpi_targets (id, kpi_id, period_key, weight_pct, min_val, threshold_val, target_val, max_val)`
  - `kpi_actuals (id, kpi_id, period_key, actual_val, pending_val, completion_pct, score, status[DRAFT|PENDING|APPROVED|REJECTED], submitted_by, submitted_at)`
  - `kpi_approvals (id, actual_id, level, approver_id, decision[APPROVED|REJECTED], comment, decided_at)`
  - `kpi_cutoffs (id, kpi_id, year, month_1..month_12, is_cutoff, reason, updated_by)`
  - `action_plans (id, year, kpi_id, title, owner_id, assigner_id, supporter_ids, budget_vnd, start_date, end_date, progress_pct, status)`

### 10.2. Calculation Engine (Công thức & Quy tắc nghiệp vụ)
- **Tỷ lệ hoàn thành KPI (`% Đạt`)**:
  - Chuẩn thuận (càng cao càng tốt): `% Đạt = Actual / Target × 100%` (giới hạn trần theo `Max` nếu có cấu hình).
  - Chuẩn nghịch (càng thấp càng tốt, vd: tỷ lệ lỗi, chi phí): `% Đạt = Target / Actual × 100%` (hoặc nội suy tuyến tính giữa `Min` và `Max`).
- **Điểm quy đổi & Tổng hợp Dashboard**:
  - `Điểm KPI = % Đạt × Tỷ trọng (Weight %)`
  - `Điểm Góc nhìn BSC = ∑(Điểm KPI thuộc góc nhìn)`
  - `Điểm Tổng hợp Công ty = ∑(Điểm 4 góc nhìn BSC)` (khớp với `Quỹ điểm đạt` trên `/dashboard/`).
- **Quy tắc Ngắt hiệu suất & Cảnh báo (`/cau-hinh-chung/`)**:
  - **Cảnh báo 3 kỳ liên tiếp**: Tự động gắn cờ trên `/thong-ke-kpi-khong-dat/` nếu KPI có `% Đạt < Ngưỡng chấp nhận` hoặc `Quá hạn chưa báo cáo` trong 3 kỳ liên tiếp.
  - **Ngắt hiệu suất 15 ngày / Ngày khóa báo cáo**: Sau ngày khóa hàng tháng hoặc quá hạn 15 ngày, hệ thống khóa nhập liệu hoặc đánh dấu ngắt hiệu suất cho kỳ tương ứng.

### 10.3. API Contract (Core Endpoints)
- **Cơ cấu & Đồng bộ**:
  - `GET /api/org/departments`, `POST /api/org/departments/import`
  - `POST /api/sync/org-structure` (đối chiếu `SyncID`, trả về `Mới / Thay đổi / Cảnh báo / Thiếu trên API`)
- **KPI & Báo cáo**:
  - `GET /api/kpis/assigned?period=...` (màn hình `/bao-cao-kpis/`)
  - `POST /api/kpis/{id}/report` (nhập `actual_val`, chuyển trạng thái `PENDING`)
  - `POST /api/kpis/report-from-api` (nút `Báo cáo từ API`)
  - `POST /api/approvals/{actual_id}/decide` (`APPROVED | REJECTED` + `comment`)
- **Chuyển dữ liệu năm**:
  - `POST /api/data-transfer` (`from_year`, `to_year`, `modules[]` — yêu cầu xác nhận ghi đè).

### 10.4. Acceptance Criteria bổ sung (AC-03 → AC-06)
- **AC-03 (Báo cáo & Xét duyệt KPI)**: *Given* Nhân viên nhập `Actual` tại `/bao-cao-kpis/` và bấm gửi, *When* Trưởng phòng/Người xét duyệt bấm `Duyệt` tại `/xet-duyet-bao-cao/`, *Then* `Thực tế Chờ duyệt` chuyển thành `Thực tế`, hệ thống tính lại `% Đạt` và cập nhật lên `/dashboard/`.
- **AC-04 (Cảnh báo KPI không đạt)**: *Given* một KPI không đạt ngưỡng hoặc quá hạn 3 kỳ liên tiếp, *When* mở `/thong-ke-kpi-khong-dat/`, *Then* KPI hiển thị trong danh sách cảnh báo kèm đúng `Phạm vi`, `Kỳ liên tiếp` và `Nguyên nhân`.
- **AC-05 (Phân quyền theo Module)**: *Given* Admin cấu hình `Nhóm quyền` tại `/role-group/` với quyền `Xem` (không có `Sửa/Xóa`), *When* user thuộc nhóm đó truy cập màn hình tương ứng, *Then* các nút `Thêm mới / Lưu / Xóa` bị ẩn hoặc vô hiệu hóa.
- **AC-06 (Chuyển dữ liệu năm)**: *Given* Admin chọn `Từ Năm 2026` → `Đến Năm 2027` và tích chọn `Mục tiêu, Xương cá, KPIs`, *When* xác nhận `Lưu`, *Then* dữ liệu cấu trúc được sao chép sang năm 2027 mà không làm mất dữ liệu năm 2026.

### 10.5. Tài liệu PDF tham chiếu mới trong `docs/`
- Nhóm Bước 1: `Buoc_1_Buc_Tranh_Tam_Nhin.pdf`, `Buoc_1_Diem_Manh_Cong_Ty.pdf`, `Buoc_1_Diem_Manh_Doi_Thu.pdf`, `Buoc_1_Doi_Thu.pdf`, `Buoc_1_Loi_The_Canh_Tranh.pdf`, `Buoc_1_Yeu_To_Thanh_Cong_Nganh.pdf`.
- Nhóm Bước 2 (SWOT): `Buoc 2.2.1 - Diem manh.pdf`, `Buoc 2.2.2 - Diem yeu.pdf`, `Buoc 2.2.3 - Co hoi.pdf`, `Buoc 2.2.4 - Thach thuc.pdf`.
- Tài liệu nền tảng: `TailieuBSC.pdf`.

---

## 11. Các Mô hình & Nguyên tắc Chuẩn từ Tài liệu BSC (`TailieuBSC.pdf`) `[OBS]`

### 11.1. Mô hình 10 Bước Xây dựng BSC/OKRs/KPIs của TOPPION Group
- Bổ sung **Bước 10: Hiệu chỉnh** (rà soát phù hợp thực tế và biến động môi trường kinh doanh) vào chu trình 9 bước hiện tại trên web app.

### 11.2. Các Mô hình Phân tích Chiến lược (Bước 1–2)
- **Mô hình VRIO (Bước 1)**: Chấm điểm Yếu tố thành công ngành / Lợi thế cạnh tranh theo 4 tiêu chí: `V` (Value/Giá trị), `R` (Rare/Hiếm), `I` (Costly to Imitate/Tốn nguồn lực bắt chước), `O` (Properly Organized/Tính sẵn sàng hệ thống) → Tổng điểm.
- **Bộ 3 Mô hình Phân tích SWOT (Bước 2)**:
  - **7S** (`Strategy, Structure, System, Style, Staff, Skills, Shared Value`): Phân tích nội tại `(S)` & `(W)`.
  - **PEST** (`Political, Economic, Social, Technological`): Phân tích vĩ mô `(O)` & `(T)`.
  - **5 Áp lực cạnh tranh (Michael Porter 5 Forces)**: Đối thủ trong ngành, Đối thủ tiềm năng, Nhà cung cấp, Khách hàng, Sản phẩm thay thế → Phân tích ngành `(O)` & `(T)`.
- **11 Loại Chiến lược thường dùng**: Hội nhập (Dọc tới, Dọc lùi, Ngang), Phát triển (Thị trường, Sản phẩm, Thâm nhập), Đa dạng hóa (Đồng tâm, Không đồng tâm), Phòng thủ (Củng cố, Rút gọn, Từ bỏ).

### 11.3. 4 Nguyên tắc Validate Đường dẫn trên Bản đồ Chiến lược (Bước 4)
1. **Nguyên tắc 01**: Đường dẫn từ dưới chỉ nối lên phương diện ngay trên hoặc trên 1 bậc (không vượt quá 2 bậc).
2. **Nguyên tắc 02**: Một mục tiêu phải có đường dẫn từ dưới lên và đường dẫn lên trên nó.
3. **Nguyên tắc 03**: Không vẽ đường dẫn giữa các mục tiêu cùng một phương diện (cùng hàng ngang).
4. **Nguyên tắc 04**: Không vẽ đường dẫn từ trên xuống dưới.

### 11.4. Mô hình Xương cá & Phân bổ Phòng ban (Bước 5)
- Công thức: `Mục tiêu = CSF + KPIs` (khuyến cáo `5–8 CSF` / tổ chức, bắt đầu bằng 8 động từ khóa).
- **Ràng buộc phân bổ**: Mỗi CSF có 1 hoặc nhiều bộ phận phụ trách; nếu `> 1` bộ phận phụ trách thì phải có **ít nhất 1 KPI cho mỗi bộ phận tương ứng**.

### 11.5. Mô hình IPOO, SMART & KPI Thuận/Ngược (Bước 6)
- **IPOO**: `Input` (Đầu vào) → `Process` (Quy trình) → `Output` (Đầu ra) → `Outcome` (Kết quả).
- **SMART**: Specific, Measurable, Achievable, Realistic, Time-bound.
- **KPI Thuận vs. KPI Ngược**:
  - `KPI Thuận`: Kết quả càng cao càng tốt (`Min` là số nhỏ nhất, thường `= 0`).
  - `KPI Ngược`: Kết quả càng thấp càng tốt (`Min` là số lớn nhất).
  - Nếu `Thực tế < Ngưỡng chấp nhận` → không đủ điều kiện tính hiệu suất; nếu `Thực tế > Max` → hệ thống tính bằng `Max`.

### 11.6. Quy tắc Validate Phân bổ Tỷ trọng (Bước 7)
- **Cấp Công ty**: Tổng 4 phương diện = `100%`; Tổng các mục tiêu trong phương diện = tỷ trọng phương diện; Tổng các KPI trong mục tiêu = tỷ trọng mục tiêu.
- **Cấp Phòng ban**:
  - Tổng 4 phương diện của 1 phòng ban = `100%`.
  - Phòng ban phụ trách chính 1 phương diện → phương diện đó phải `≥ 50` điểm tỷ trọng.
  - Phòng ban phụ trách chính 2 phương diện → tổng 2 phương diện đó phải `≥ 70` điểm tỷ trọng.
  - Trung bình tất cả phòng ban không được lệch quá `+/- 5` so với tỷ trọng phương diện cấp Công ty.

### 11.7. Mô hình Văn hóa, Phát triển Nhân tài & Họp Quý (Bước 9)
- **12 Loại hình Văn hóa Doanh nghiệp** (nhóm Xây dựng, Thụ động/Phòng thủ, Thúc ép/Phòng thủ).
- **MVA 70/20/10** (Xây dựng văn hóa tổ chức) & **Leadership Development System** (`Source → Alignment → Development → Recognition`).
- **Cấu trúc Cuộc họp Quý BSC/KPIs**: 4 bước (CEO báo cáo kết quả công ty → Trưởng phòng báo cáo & CEO góp ý → Hỗ trợ hệ thống/chính sách → Việc gấp đột xuất).

---

## 12. Thiết kế Database & Dữ liệu mẫu Kế hoạch BSC 2027 (Supabase/PostgreSQL)

- **Migration Schema**: `supabase/migrations/20261221000001_bsc_2027_schema.sql` (trong dự án `email-automator-candidate-flow`), gồm 11 bảng chuẩn hóa:
  - `bsc_periods`, `bsc_units`
  - `bsc_assessments`, `bsc_swot_items`, `bsc_tows_strategies`
  - `bsc_strategy_objectives`, `bsc_objective_links`, `bsc_fishbone_csfs`
  - `bsc_kpis`, `bsc_kpi_actuals`, `bsc_action_plans`
- **Seed Data Kế hoạch BSC 2027**: `supabase/migrations/20261221000002_bsc_2027_seed.sql`:
  - Khởi tạo giai đoạn `GD1-2027` cho `Công ty TNHH Kiên Thành Tín` (Mục tiêu 2027: Doanh thu `135 tỷ VNĐ`, Lợi nhuận `12%`).
  - Nạp đầy đủ dữ liệu thực tế Bước 1–3 (`6 S`, `8 W`, `7 O`, `3 T`, `3` chiến lược `SO-1`, `SO-2`, `WO-1`), kèm 8 mục tiêu Bản đồ chiến lược (`100%`), 8 KPI mẫu (`100%`) và 2 Action Plan 2027.
