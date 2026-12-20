# Hướng Dẫn Sử Dụng Chi Tiết Phần Mềm Quản Trị BSC/KPI (TopKPI / Topgen)

> **Tài liệu đào tạo & hướng dẫn thao tác từng bước (Step-by-Step)**
> Nguồn: Buổi Pre-Training khóa BSC (`topkpi.toppion.com.vn`), thời lượng 38 phút 55 giây.

---

## Phần 1: Đăng nhập & Làm quen Dashboard tổng quan

1. Mở trình duyệt, truy cập địa chỉ: **`topkpi.toppion.com.vn`**.
2. Nhập **Email Admin** (tài khoản doanh nghiệp đã đăng ký với Ban Tổ Chức) và **Mật khẩu** được cấp, sau đó nhấn **Đăng nhập**.
3. Sau khi đăng nhập thành công, hệ thống mở màn hình **Dashboard**:
   - Đây là màn hình tổng quan giúp **CEO, Trưởng phòng ban và Nhân viên** theo dõi hiệu suất làm việc theo **Tháng / Quý / Năm**, tỷ lệ hoàn thành và danh sách công việc cần làm.
   - Tài khoản mới chưa nhập dữ liệu sẽ hiển thị Dashboard trống (chưa có chỉ số hiệu suất).
4. **Mẹo điều hướng**: Nếu thanh menu bên trái bị thu gọn, nhấn biểu tượng **dấu mũi tên** để mở rộng toàn bộ menu chức năng.

![Dashboard tổng quan](images/IMG-01_0030_dashboard.jpg)

---

## Phần 2: Thiết lập Cơ cấu tổ chức (4 bước nền tảng)

Vào menu bên trái → **Thiết lập → Cơ cấu tổ chức**, thực hiện lần lượt 4 mục sau:

### 2.1. Danh sách Bộ phận (`/to-chuc/bo-phan/`)
1. **Đổi tên công ty**: Nhấp trực tiếp vào tên công ty mặc định (hoặc biểu tượng cây bút) để sửa thành tên doanh nghiệp của bạn.
2. **Thêm phòng ban thủ công (2 cách)**:
   - Nhấn nút **+ Thêm mới** ở góc trên bên phải, hoặc nhấn dấu **`+`** ngay trên dòng đơn vị cha để thêm phòng ban con bên dưới.
   - Chọn **Phòng ban cha** (đơn vị quản lý trực tiếp) và chọn **Loại đơn vị**:
     - **`Bộ phận`**: Dùng cho các phòng ban nội bộ (Hành chính - Nhân sự, Marketing, Kinh doanh, Kế toán...).
     - **`Công ty`**: Dùng cho công ty con trong tập đoàn có ngành nghề khác nhau và cần triển khai BSC/KPI riêng.
   - Để **sửa**, nhấp trực tiếp vào tên phòng ban; để **xóa**, nhấn biểu tượng thùng rác.
3. **Nhập hàng loạt bằng Excel (khuyên dùng khi nhiều phòng ban)**:
   - Nhấn biểu tượng **3 chấm** ở góc trên bên phải → chọn **Import Excel**.
   - Nhấn **Download file Import chuẩn** để tải file mẫu.
   - Điền đầy đủ các cột: *Tên phòng ban, Tên viết tắt (nếu có), Loại (`Bộ phận`/`Công ty`), Số thứ tự, Phòng ban cha*.
   - Nhấn **Choose File** chọn file vừa điền → nhấn **Import** để tải lên hệ thống.

![Quản lý bộ phận và Import Excel](images/IMG-02_0300_quan-ly-bo-phan.jpg)

### 2.2. Danh sách Chức vụ
1. Vào **Cơ cấu tổ chức → Danh sách Chức vụ** để xây dựng cây chức danh từ cấp cao nhất xuống thấp nhất:
   - *Tổng giám đốc → Giám đốc → Trưởng dự án / Trưởng phòng → Phó phòng / Team Leader → Nhân viên*.
2. Tương tự Danh sách Bộ phận, bạn có thể nhấn **+ Thêm mới** / dấu **`+`** dưới cấp cha hoặc dùng **Import Excel** từ file mẫu.

### 2.3. Nhóm quyền (Phân quyền thao tác)
Hệ thống tạo sẵn **3 nhóm quyền mặc định**:
1. **Admin**: Toàn quyền thao tác mọi tính năng trên hệ thống, không bị giới hạn.
2. **Trưởng phòng**: Chỉ thao tác trong phạm vi phòng ban mình phụ trách (làm mô hình xương cá phòng ban, đo lường báo cáo KPI phòng ban, giao chỉ tiêu và phân bổ tỷ trọng cho nhân viên). Không được sửa/xóa bản đồ chiến lược cấp công ty.
3. **Nhân viên**: Chỉ xem thông tin/chỉ tiêu cấp trên giao và báo cáo KPI cá nhân (không được thêm/sửa/xóa cấu trúc).
4. **Tạo nhóm quyền đặc thù**: Nếu doanh nghiệp có *Phó giám đốc, Tổ trưởng, Team Leader* cần quyền khác với 3 nhóm trên, nhấn **+ Thêm mới**, đặt tên nhóm quyền và tích chọn các tính năng được phép sử dụng.

### 2.4. Danh sách Nhân viên (`/to-chuc/nhan-vien/`)
1. Vào **Cơ cấu tổ chức → Danh sách Nhân viên**, nhấn **+ Thêm mới** (hoặc Import Excel).
2. Điền đầy đủ các trường bắt buộc có dấu **`*`**:
   - **Họ và tên**, **Tên truy cập** (có thể dùng Email), **Mật khẩu** đăng nhập cho nhân viên.
   - Chọn **Phân hệ**: Mặc định là `BSC`.
   - Chọn **Chức vụ**, **Bộ phận** và **Nhóm quyền** (`Admin`, `Trưởng phòng`, `Nhân viên` hoặc nhóm tùy chỉnh).
3. Lưu lại để cấp tài khoản cho nhân viên đăng nhập.

![Quản lý nhân viên và Nhóm quyền](images/IMG-03_0900_quan-ly-nhan-vien.jpg)

---

## Phần 3: Triển khai BSC — Bước 1 đến Bước 5

### 3.1. Bước 1: Đánh giá hiện trạng doanh nghiệp (`/danh-gia/`)
Vào menu trái → **Triển khai BSC → 1. Đánh giá**:
1. Nhập thông tin hiện trạng doanh nghiệp (quy mô, số lượng chi nhánh).
2. Nhập **Phân khúc khách hàng** (phân khúc hiện tại và phân khúc mục tiêu trong tương lai).
3. **Sử dụng nút Bóng đèn (Gợi ý) trên từng khối**:
   - Tại khối **Điểm mạnh công ty**: Nhấn biểu tượng **Bóng đèn** để mở **Popup Mô hình 7S** (`Strategy, Structure, System, Style, Staff, Skills, Shared Value`), tích chọn và nhập nội dung rồi nhấn **Chọn**.
   - Tại khối **Yếu tố thành công ngành**: Nhấn biểu tượng **Bóng đèn** để mở **Bảng chấm điểm KSF (Key Success Factors)**, tích chọn và chấm điểm định lượng.
4. Nhập **Đối thủ cạnh tranh**, **Điểm mạnh đối thủ** và **Lợi thế cạnh tranh của doanh nghiệp** bằng cách nhấn dấu **`+`** ở từng khối.
5. Nhấn **Lưu** ở góc trên bên phải để ghi nhận dữ liệu.

![Bước 1 Đánh giá](images/IMG-04_1700_b1-danh-gia.jpg)

### 3.2. Bước 2: Phân tích SWOT & Xây dựng Chiến lược
1. **Phân tích SWOT** (`/xay-dung-chien-luoc/swot/`):
   - Nhấn dấu **`+`** tại 4 ô để nhập chi tiết: **(S) Điểm mạnh công ty**, **(W) Điểm yếu công ty**, **(O) Cơ hội**, **(T) Thách thức**.
   - Nhấn **Lưu**.
![Phân tích SWOT](images/IMG-05_2430_b2-phan-tich-swot.jpg)
2. **Xây dựng Chiến lược** (`/xay-dung-chien-luoc/chien-luoc/`):
   - Hệ thống chia thành 4 nhóm chiến lược: **`SO`**, **`WO`**, **`ST`**, **`WT`**.
   - Nhấn **+ Tạo chiến lược**, tích chọn kết hợp các thẻ ở 2 cột (ví dụ: chọn các điểm yếu `W1..W7` kết hợp với cơ hội `O1..O5` để tạo chiến lược `WO`), đặt **Tên chiến lược** và nhấn **Lưu**.
![Xây dựng chiến lược](images/IMG-06_2830_b2-xay-dung-chien-luoc.jpg)

### 3.3. Bước 3: Kết quả chiến lược (`/ket-qua-chien-luoc/ket-qua/`)
1. Vào **3. Kết quả chiến lược**, chọn từng chiến lược đã tạo ở Bước 2.
2. Nhập các chỉ tiêu **Kết quả chiến lược** tương ứng (ví dụ: *1. Doanh thu & lợi nhuận, 2. Khách hàng, 3. Số lượng chuyên gia & mentor, 4. Tỷ lệ KHPM, 5. Chi nhánh & VPĐD, 6. Số lượng member*) và nhấn **Lưu**.

![Kết quả chiến lược](images/IMG-07_3100_b3-ket-qua-chien-luoc.jpg)

### 3.4. Bước 4: Bản đồ chiến lược / Mục tiêu (`/ban-do-chien-luoc/`)
1. Vào **4. Bản đồ Chiến lược**, thêm mục tiêu vào 4 góc nhìn BSC: **Tài chính → Khách hàng → Quy trình → Học hỏi & Phát triển**.
2. **Nguyên tắc thiết lập mục tiêu chuẩn**:
   - Số lượng khuyến nghị: **8 đến 12 mục tiêu** (không dưới 8, không quá 12).
   - Mỗi mục tiêu nên bắt đầu bằng 1 trong **8 động từ khóa**: *Tăng, Giảm, Tối đa hóa, Cải thiện, Cải tiến, Duy trì, Đảm bảo, Phát triển*.
   - Đảm bảo **quan hệ nhân-quả**: Mục tiêu ở tầng trên (Tài chính) phải có mục tiêu ở các tầng dưới bổ trợ.
3. **Lưu ý khi xóa**: Nếu xóa mục tiêu đã có liên kết với Mô hình xương cá, hệ thống sẽ bật hộp thoại **Xác nhận**; cần kiểm tra kỹ trước khi đồng ý.

![Bản đồ chiến lược](images/IMG-08_3400_b4-ban-do-chien-luoc.jpg)

### 3.5. Bước 5–9: Mô hình Xương cá, Đo lường, Phân bổ Tỷ trọng, Action Plan & Báo cáo *(Ghi nhận từ lời giảng trong video)*
Video chưa demo trực tiếp màn hình của các bước này, nhưng có đề cập cách thực hiện theo phân quyền như sau (người dùng tự đối chiếu và cập nhật thêm ảnh khi thao tác thực tế):
- **Mô hình Xương cá (Bước 5)** `[TRANSCRIPT 37:12]`: Dùng để bẻ nhỏ mục tiêu công ty và KPI công ty chia về cho từng phòng ban.
- **Trách nhiệm của Trưởng phòng (Bước 5–8)** `[TRANSCRIPT 07:38]`:
  1. Xây dựng mô hình xương cá của phòng ban mình.
  2. Thực hiện đo lường và báo cáo KPI của phòng ban.
  3. Giao chỉ tiêu xuống cho nhân viên và phân bổ tỷ trọng cho từng nhân viên.
- **Trách nhiệm của Nhân viên** `[TRANSCRIPT 07:50]`: Xem chỉ tiêu/thông tin cấp trên giao và thực hiện báo cáo KPI cá nhân.
