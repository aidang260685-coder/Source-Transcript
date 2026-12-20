# SEG-01 | 00:00-11:45 | Đăng nhập, Dashboard tổng quan & Thiết lập cơ cấu tổ chức

## Entities
- [System] Phần mềm Topgen / TopKPI (`topkpi.toppion.com.vn`) [OBS @00:06]
- [Role] Admin (toàn quyền hệ thống) [OBS @07:00]
- [Role] Trưởng phòng (chỉ thao tác phòng ban mình: xương cá, đo lường, phân bổ tỷ trọng) [OBS @07:12]
- [Role] Nhân viên (xem thông tin cấp trên giao, báo cáo KPI cá nhân) [OBS @07:50]

## Relations
- Role:Admin --quản_lý--> Screen:SCR-02 Quản lý bộ phận [OBS @02:11]
- Role:Admin --gán_quyền--> Role:Trưởng phòng, Nhân viên [OBS @08:36]

## Screens
- SCR-01 Dashboard (`/dashboard/`) [IMG-01 @00:30] hiển thị hiệu suất tháng/quý/năm cho CEO, trưởng phòng, nhân viên.
- SCR-02 Quản lý bộ phận (`/to-chuc/bo-phan/`) [IMG-02 @03:00] cây bộ phận (loại: Bộ phận / Công ty), thêm thủ công hoặc Import/Export Excel.
- SCR-03 Danh sách chức vụ [TRANSCRIPT 05:56] cây chức danh từ Tổng giám đốc xuống Nhân viên.
- SCR-04 Quản lý nhân viên (`/to-chuc/nhan-vien/`) [IMG-03 @09:00] Họ tên, Email, Tên truy cập, Mật khẩu, Chức vụ, Bộ phận, Nhóm quyền, Ngày áp dụng KPI.

## Rules
- BR-01 Mỗi doanh nghiệp dùng email Admin đăng ký với BTC để đăng nhập lần đầu [TRANSCRIPT 00:55] [OBS]
- BR-02 Phân loại đơn vị gồm 2 loại: `Bộ phận` (phòng ban nội bộ) và `Công ty` (công ty con độc lập) [TRANSCRIPT 03:37] [OBS]
- BR-03 Có 3 nhóm quyền mặc định (Admin, Trưởng phòng, Nhân viên); có thể tạo nhóm quyền tùy chỉnh [TRANSCRIPT 08:10] [OBS]
