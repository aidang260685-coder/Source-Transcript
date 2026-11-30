# Thiết kế công cụ quản lý tiến độ dự án: bản hoàn chỉnh (Chính thức)

Phiên bản: **2.2**, ngày **30/11/2026**.  
Trạng thái: **Đã chốt kiến trúc chính thức để bàn giao đội phát triển (AI Dev & Human Dev)**.  
Cập nhật so với bản 2.1: Chuẩn hóa 100% hạ tầng trên nền tảng **Vercel + Supabase (Serverless & BaaS)** tương đồng hoàn toàn với kiến trúc hiện tại của công ty:
- **Loại bỏ hoàn toàn nhu cầu thuê VPS riêng**; chi phí vận hành $0.
- **Frontend & Serverless API:** Triển khai trên **Vercel** (`/api/...`, Node.js 20).
- **Cơ sở dữ liệu, Định danh & Lưu trữ:** Sử dụng **Supabase** (PostgreSQL 16+, Supabase Auth SSO, Supabase Storage, `pg_cron`).
- **Xuất PDF báo cáo:** Ứng dụng mô hình **Client-side PDF** (`html2canvas` + `jsPDF` / `react-to-print`), loại bỏ Puppeteer/Chromium server nặng nề.
- **Tác vụ nền:** Tự động hóa qua **Supabase `pg_cron`** (chạy Stored Procedure trực tiếp trong database) và **Vercel Cron**.

---

## Mục lục

1. Tóm tắt và phạm vi dự án
2. Bối cảnh, giả định và các quyết định đã chốt
3. Kiến trúc hệ thống trên nền tảng Vercel + Supabase
4. Mô hình dữ liệu, RLS và các Migration
5. Đặc tả Import và Export MS Project (MSPDI XML)
6. Quy tắc cập nhật tiến độ, tính toán WBS và chỉ số RAG
7. Bộ máy lập lịch siêu nhẹ, Critical Path và Lịch Calendar
8. Đặc tả Gantt, Timeline và Màn hình tương tác
9. Hệ thống màn hình báo cáo tiến độ (R1 – R8)
10. Đánh giá kết quả, chất lượng bàn giao và duyệt đóng dự án
11. Quy chuẩn in và xuất báo cáo (Client-side PDF & Storage)
12. Cơ chế tích hợp hệ thống có sẵn, Danh mục và Người dùng
13. Ma trận vai trò, phân quyền bảo mật (RLS)
14. Phân kỳ tính năng: P0, P1, P2
15. Các bài toán hóc búa và nhật ký quyết định kiến trúc (ADR)
16. Harness Engineering, bộ tài liệu dự án và quy tắc Repo
17. Chiến lược kiểm thử tự động (Sensors & Golden Tests)
18. Checklists khởi tạo dự án mới cho Dev (Vercel + Supabase)

---

## 1. Tóm tắt và phạm vi dự án

Công cụ web nội bộ phục vụ khoảng 50 người, chuyên trách quản lý tiến độ, cấu trúc phân rã công việc (WBS) và kiểm soát thực thi dự án. Cấu trúc dữ liệu tương thích 1:1 với chuẩn XML của Microsoft Project (MSPDI).

### 1.1 Ba trục năng lực cốt lõi (Bản P0)
1. **Quản lý & Cập nhật tiến độ:** Cây công việc WBS đa cấp, phân công tài nguyên, cập nhật tiến độ theo Assignment, cộng dồn trọng số, cảnh báo dịch lịch.
2. **Trực quan hóa:** Biểu đồ Gantt tương tác (hiển thị % hoàn thành, đường status date, đường găng Critical Path, thanh so sánh Baseline), dải Timeline tổng quan phục vụ điều hành.
3. **Báo cáo, Đánh giá & Bàn giao:** Báo cáo định kỳ (Mẫu A), đánh giá kết thúc dự án (Mẫu B), nghiệm thu Deliverable theo tiêu chí chất lượng, ghi nhận phê duyệt ngoài hệ thống của Lãnh đạo kèm mã băm chống giả mạo, xuất PDF/Excel.

### 1.2 Quyết định kiến trúc nền tảng (Stack Vercel + Supabase)
- **Hạ tầng triển khai:** 100% **Serverless & BaaS**. Không cần thuê hay duy trì máy chủ VPS:
  - **Giao diện & API:** **Vercel** (React + Vite + Serverless Functions).
  - **Cơ sở dữ liệu & Dịch vụ nền tảng:** **Supabase** (PostgreSQL 16+, Supabase Auth, Storage, `pg_cron`).
- **Tích hợp lỏng (Loosely Coupled):** Đăng nhập qua Supabase Auth (SSO Google Workspace / Microsoft Entra ID hoặc OAuth2 hệ thống Core), đồng bộ danh mục một chiều qua Vercel Serverless API.
- **Quy tắc trao đổi MS Project (MSPDI):** File XML ghi đè phần kế hoạch; Tool sở hữu tuyệt đối phần tiến độ (% hoàn thành, actual work, actual dates) và Baseline do Tool tạo ra.
- **Định dạng xuất:** PDF (A4 dọc/ngang xuất trực tiếp tại trình duyệt bằng `html2canvas` + `jsPDF`), Excel (dữ liệu chi tiết), PNG (ảnh Gantt/Timeline). Tuyệt đối không làm Word.
- **Ngoài phạm vi bản đầu (P0):** Cân bằng tài nguyên tự động, đồng bộ 2 chiều liên tục thời gian thực, đọc trực tiếp file nhị phân `.mpp`, liên kết liên dự án, chấm công chi tiết theo giờ, chữ ký số pháp lý.

---

## 2. Bối cảnh, giả định và các quyết định đã chốt

| Chủ đề | Trạng thái chốt | Chi tiết kỹ thuật |
| --- | --- | --- |
| **Quy mô** | 50 người dùng | Tải nhẹ, kiến trúc Serverless trên Vercel + Supabase đáp ứng thoải mái và hoàn toàn miễn phí. |
| **Hạ tầng & Hosting** | **Vercel + Supabase** | Không cần thuê VPS; Zero-server management; Tận dụng kinh nghiệm triển khai hiện tại của công ty. |
| **Stack công nghệ** | Chuẩn hóa | Frontend: React + Vite + Tailwind + Shadcn UI; Backend: Vercel Serverless Functions (Node.js 20); Database: Supabase PostgreSQL 16+. |
| **Đội ngũ phát triển** | AI Dev + Lead giám sát | Bắt buộc thiết lập khung **Harness Engineering** (`AGENTS.md`, `INVARIANTS.md`, `make check`). |
| **Tương tác MS Project** | Import/Export XML | Đọc/ghi XML trực tiếp qua Vercel Serverless Function (xử lý RAM < 500ms). |
| **Cập nhật tiến độ** | Tự cập nhật phân công | Thành viên tự nhập % tay theo Assignment; không tự động tính % từ ngày trôi qua; không cần duyệt tiến độ hàng ngày (ghi journal). |
| **Duyệt đóng dự án** | Duyệt ngoài hệ thống | CEO không cần tài khoản tool; duyệt trên bản in giấy/email; Thư ký/PM ghi nhận điện tử kèm ảnh bằng chứng upload lên Supabase Storage; kiểm soát Dual-control. |
| **Xuất báo cáo PDF** | **Client-side Render** | Sử dụng `html2canvas` + `jsPDF` render ngay tại trình duyệt máy khách; upload file kết quả lên Supabase Storage. Không cần Puppeteer. |
| **Lịch Calendar** | Xem trong app + Feed `.ics` | Vercel Function phục vụ endpoint `.ics` tokenized (read-only) để nhân sự add vào Google Calendar / Outlook. |

---

## 3. Kiến trúc hệ thống trên nền tảng Vercel + Supabase

Toàn bộ hệ thống vận hành trên mô hình **Serverless Jamstack + Backend-as-a-Service (BaaS)**, phân tách mạch lạc giữa Trình duyệt, Serverless Edge và Database:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              TRÌNH DUYỆT NGƯỜI DÙNG (CLIENT)                            │
│  - Single Page Application (React 18 + Vite + Shadcn UI + Tailwind CSS)                │
│  - Engine Lập lịch & Critical Path (TypeScript thuần chạy trực tiếp trên Client)       │
│  - Bộ máy xuất PDF Client-side (html2canvas + jsPDF / react-to-print)                  │
│  - DHTMLX / SVAR Gantt Component & Executive Timeline Widget                           │
└──────────────────┬──────────────────────────────────────────────────┬──────────────────┘
                   │ HTTPS / Webhook                                  │ Supabase JS SDK
                   ▼                                                  ▼
┌──────────────────────────────────────┐          ┌──────────────────────────────────────┐
│           VERCEL PLATFORM            │          │           SUPABASE PLATFORM          │
│                                      │          │                                      │
│  [Static Edge Network]               │          │  [PostgreSQL 16+ Database]           │
│  - Host Bundle HTML, CSS, JS         │          │  - Bảng lõi MSPDI & JSONB mở rộng    │
│  - CDN phân phối toàn cầu            │          │  - Row Level Security (RLS) policies │
│                                      │          │  - Trigger chống sửa đổi báo cáo     │
│  [Serverless Functions: /api/*]      │          │                                      │
│  - /api/mspdi/import (Parse & Diff)  │◄────────►│  [Supabase Auth (GoTrue)]            │
│  - /api/mspdi/export (Build XML)     │          │  - SSO Google / Microsoft / Core     │
│  - /api/calendar/feed/:token.ics     │          │  - Quản lý JWT & Session             │
│  - /api/sync/job-titles (Sync Core)  │          │                                      │
│                                      │          │  [Supabase Storage]                  │
│  [Vercel Cron]                       │          │  - Bucket: project-files (XML)       │
│  - Kích hoạt /api/cron/snapshot đêm  │          │  - Bucket: report-pdfs (Báo cáo đã ký)│
└──────────────────────────────────────┘          │  - Bucket: approval-evidence (Ảnh)   │
                                                  │                                      │
                                                  │  [Supabase pg_cron]                  │
                                                  │  - Snapshot tiến độ 00:00 hàng đêm   │
                                                  └──────────────────────────────────────┘
```

### 3.1 Phân bổ trách nhiệm thành phần
1. **Trình duyệt (React SPA):** Chịu trách nhiệm tương tác UI, render Gantt, chạy thuật toán tính toán hiển thị đường găng, và render PDF báo cáo trực tiếp bằng canvas/vector.
2. **Vercel Serverless Functions (`/api/*`):** Đóng vai trò là backend xử lý các tác vụ nghiệp vụ có bảo vệ: nạp/xuất file XML MS Project, cung cấp feed `.ics`, tiếp nhận webhook đồng bộ nhân sự từ Core System.
3. **Supabase PostgreSQL:** Nơi lưu trữ duy nhất của toàn bộ dữ liệu, thi hành phân quyền bảo mật qua Row Level Security (RLS) và bảo vệ tính bất biến của báo cáo bằng Database Trigger.
4. **Supabase Storage:** Lưu trữ tệp tin nhị phân (file XML dự án, bản scan PDF báo cáo, hình ảnh bằng chứng phê duyệt của CEO).
5. **Supabase `pg_cron`:** Tự động chạy lệnh SQL Stored Procedure lúc 00:00 mỗi đêm để ghi bản ghi `progress_snapshot` vào database.

---

## 4. Mô hình dữ liệu, RLS và các Migration

### 4.1 Bảng lõi chuẩn MSPDI (Data Model Core)
Cấu trúc các bảng bám sát thực thể XML của MS Project:

* `project`: Thông tin dự án, UID generator counter, `status_date`, `auto_shift_mode` (`warn`/`auto`), `cost_enabled` (boolean), `lifecycle` (`running`, `evaluating`, `pending_approval`, `closed`, `archived`), cài đặt RAG.
* `calendar`, `calendar_week_day`, `calendar_exception`: Lịch làm việc chuẩn, giờ làm trong ngày, các ngày nghỉ lễ/nghỉ bù.
* `task`: Cấu trúc cây công việc:
  * Khóa chính: `(project_id, uid)`. Cột `id` làm số thứ tự hiển thị (STT).
  * Ngày tháng: `early_start`, `early_finish`, `late_start`, `late_finish`, `actual_start`, `actual_finish`.
  * Thời lượng & Công việc: `duration_minutes`, `work_minutes`, `percent_complete`.
  * Đường găng: `critical` (tool tính), `total_slack_minutes`, `msp_critical` (từ file), `msp_total_slack_minutes`.
  * Mở rộng: `msp_extra` (JSONB - lưu nguyên vẹn các tag XML lạ), `custom_fields` (JSONB).
* `task_link`: Liên kết phụ thuộc (`project_id`, `task_uid`, `predecessor_uid`, `type` [FF, FS, SF, SS], `lag_minutes`).
* `resource`: Tài nguyên nhân sự hoặc thiết bị (`project_id`, `uid`, `name`, `type`, `email`, `cost_rate`).
* `assignment`: Phân công công việc:
  * `(project_id, uid, task_uid, resource_uid)`.
  * Phần kế hoạch: `work_minutes`, `units`, `start_date`, `finish_date`.
  * Phần tiến độ (Tool sở hữu): `percent_work_complete`, `actual_work_minutes`, `remaining_work_minutes`, `actual_start`, `actual_finish`, `last_updated_by`, `last_updated_at`.
* `task_baseline`: Lưu thông số baseline 0 đến 10 (`project_id`, `task_uid`, `baseline_number`, ngày bắt đầu, ngày kết thúc, work).
* `import_batch`, `import_row`: Lưu log các lần nạp XML, hash file SHA-256, dữ liệu diff và bản sao lưu để rollback.

### 4.2 Các Migration bổ sung (0001 - 0006)

* **Migration 0001 (`0001_scope_update.sql`):**
  * Tích hợp với `auth.users` của Supabase qua bảng `app_user` (`id` tham chiếu `auth.users.id`).
  * Bảng phân quyền `project_member`, bảng ánh xạ `user_resource`.
  * Bảng cộng tác: `journal` (audit log chi tiết), `task_comment`, `notification`, `saved_view`, `calendar_feed`.
* **Migration 0002 (`0002_reports.sql`):**
  * Bảng `baseline_set` (quản lý metadata baseline, cờ `source` = `'tool'` hoặc `'file'`).
  * Bảng `project_report`: Báo cáo định kỳ và báo cáo kết thúc. Lưu toàn bộ số liệu đóng băng dạng JSONB, mã băm `content_sha256`, `pdf_url`, `pdf_sha256`.
  * Bảng `progress_snapshot`: Lưu chỉ số tiến độ hàng đêm phục vụ vẽ biểu đồ S-curve.
  * Bảng danh mục `delay_reason`: Danh mục lý do trễ tiến độ.
  * *Trigger bảo vệ tính bất biến:* Cho phép xóa bản nháp (`lifecycle = 'draft'`), chỉ chặn sửa/xóa khi trạng thái là `pending_approval` hoặc `frozen`.
* **Migration 0003 (`0003_approval_quality.sql`):**
  * Quản lý sản phẩm bàn giao: `deliverable` (trạng thái nghiệm thu, người nghiệm thu, số lần làm lại).
  * Tiêu chí chấm điểm: `deliverable_criterion` (thang điểm 1-5, trọng số, nhận xét). View `deliverable_score` tự động tính điểm trung bình có trọng số.
  * Bảng phê duyệt: `report_approval`. Khóa dự án khi đang chờ duyệt.
* **Migration 0004 (`0004_company_catalog.sql`):**
  * Bảng `company_profile`: Tên công ty, địa chỉ, logo dạng base64/Storage URL, tên và chức danh người duyệt mặc định (CEO).
  * Bảng `job_title`: Danh mục chức danh chuẩn hóa.
  * Bắt buộc chụp lại họ tên và chức danh (Snapshot text) tại thời điểm ký vào `report_approval`.
* **Migration 0005 (`0005_offline_approval.sql`):**
  * Hỗ trợ luồng duyệt ngoài hệ thống: Thêm cột `approval_channel` (`paper`, `email`, `meeting`), `recorded_by_user_id`, `decision_date`, `evidence_url` (link ảnh lưu trong Supabase Storage).
  * Ràng buộc cứng: Cấm người ghi nhận duyệt trùng với người lập báo cáo (`CHECK (recorded_by_user_id <> creator_user_id)`).
* **Migration 0006 (`0006_job_title_external.sql`):**
  * Thêm cột `source` (`'external'` hoặc `'manual'`), `external_id` trên bảng `job_title`.
  * Trigger cấm xóa chức danh có nguồn gốc external; khi hệ thống ngoài ngừng dùng thì chỉ cập nhật `is_active = false`.

### 4.3 Chính sách bảo mật hàng (Row Level Security - RLS) trên Supabase
* **Quyền xem:** Mọi thành viên dự án (`project_member`) đều được xem task, lịch, baseline.
* **Quyền xem chi phí:** Cấu hình Policy RLS trên bảng `resource` và `assignment`: Chỉ cho phép đọc cột `cost_rate`, `cost` nếu `auth.uid()` là Admin hoặc có `role = 'pm'` trong `project_member`.
* **Quyền sửa tiến độ:** Thành viên chỉ được phép `UPDATE` trên bảng `assignment` tại đúng các dòng mà `resource_uid` được map với chính `auth.uid()` của họ qua bảng `user_resource`.

---

## 5. Đặc tả Import và Export MS Project (MSPDI XML)

Xử lý hoàn toàn trong **Vercel Serverless Function** (`/api/mspdi/import` và `/api/mspdi/export`). Vì file XML dự án cho 50 người thường dưới 5MB, việc parse XML bằng thư viện `fast-xml-parser` trong RAM chỉ tốn **dưới 500ms**, tối ưu hoàn hảo cho Serverless.

### 5.1 Quy tắc ghi đè vàng (Data Overwrite Matrix)

| Hạng mục dữ liệu | File XML ghi đè Tool? | Ghi chú quy tắc |
| :--- | :---: | :--- |
| **Cấu trúc cây WBS, Tên task, Cấp độ thụt lùi** | **CÓ** | Khớp theo `uid`. Nếu uid lạ thì fallback theo mã WBS (có cảnh báo). |
| **Ngày kế hoạch, Duration, Ràng buộc, Mối liên kết** | **CÓ** | Cập nhật lại toàn bộ lịch dự kiến theo file. |
| **Phân công Assignment (Phần Kế hoạch)** | **CÓ** | Cập nhật resource, đơn vị (units), work kế hoạch. |
| **Trường tùy chỉnh có trong file XML** | **CÓ** | Ánh xạ vào `custom_fields`. |
| **Các trường tiến độ (% hoàn thành, Actual Work, Actual Dates)** | **KHÔNG** | **Tool sở hữu tuyệt đối**. Nếu file có % mới, Tool sẽ bỏ qua và hiển thị cảnh báo trên màn hình diff. |
| **Trạng thái nội bộ (`tool_status`, `tool_data`)** | **KHÔNG** | Bảo lưu dữ liệu nội bộ của hệ thống web. |
| **Baseline nội bộ (`source = 'tool'`)** | **KHÔNG** | Tuyệt đối không để file đè mất baseline đã chốt trong hệ thống. |
| **Baseline từ file (`source = 'file'`)** | **CÓ** | Ghi vào các slot trống (0-10). Nếu trùng slot với tool, mặc định bỏ qua hoặc lưu sang slot trống khác. |
| **Task có trong Tool nhưng thiếu trong file** | **KHÔNG XÓA** | Đưa vào danh sách "Thiếu trong file", người dùng phải xác nhận thủ công nếu muốn xóa. |

### 5.2 Quy trình nạp dữ liệu (Import Pipeline)
1. **Nạp & Tính toán Diff:** Frontend upload file -> Gọi Serverless API -> Tính SHA-256 -> Đọc XML -> Tạo bản ghi `import_batch` và các dòng `import_row` (phân loại: *Mới*, *Đổi*, *Không đổi*, *Thiếu trong file*).
2. **Xem trước (Preview UI):** Giao diện dạng cây bảng: giá trị cũ gạch ngang, giá trị mới bôi đậm. Bộ lọc thông minh: lọc nhanh các task bị dời ngày > 5 ngày, task bị giảm %...
3. **Thực thi trong Transaction:** Áp dụng toàn bộ thay đổi được chọn trong 1 database transaction duy nhất. Lưu snapshot trạng thái cũ để phục vụ nút **Hoàn tác (Rollback)**.
4. **Lưu trữ file gốc:** Tự động lưu file XML gốc vào bucket `project-files` trên Supabase Storage.

---

## 6. Quy tắc cập nhật tiến độ, tính toán WBS và chỉ số RAG

### 6.1 Nhập tiến độ ở cấp Assignment
- Tiến độ được cập nhật bởi chính người được phân công (hoặc PM / Task Owner nếu task chưa gán ai).
- Nhập % thực tế bằng tay (từ 0 đến 100%). **Không gợi ý tự động % từ số ngày đã trôi qua**.
- **Công thức tính giờ tự động:**
  $$\text{Actual Work} = \text{Work} \times \% \text{ Hoàn thành}$$
  $$\text{Remaining Work} = \text{Work} - \text{Actual Work}$$
- **Tự động điền ngày thực tế:**
  - Lần đầu tiên % > 0: Tự động gán `actual_start` = Ngày hiện tại (cho phép sửa tay).
  - Khi đạt 100%: Tự động gán `actual_finish` = Ngày hiện tại.
  - Nếu hạ từ 100% xuống dưới 100%: Xóa `actual_finish` và ghi cảnh báo vào `journal`.

### 6.2 Công thức cộng dồn tiến độ (WBS Roll-up)
- **Task lá có phân công:**
  $$\%_{\text{Task}} = \frac{\sum (\text{Work}_{\text{Assignment}} \times \%_{\text{Assignment}})}{\sum \text{Work}_{\text{Assignment}}}$$
  *(Nếu tổng Work = 0, tính trung bình cộng đơn giản).*
- **Task cha (Summary Task):**
  $$\%_{\text{Task cha}} = \frac{\sum (\text{Work}_{\text{Task con}} \times \%_{\text{Task con}})}{\sum \text{Work}_{\text{Task con}}}$$
  *(Nếu thiếu thông tin Work của task con, tính theo trọng số Duration ngày làm việc).*
- **Task chỉ hoàn thành (100% - Trạng thái Done) khi và chỉ khi TẤT CẢ các assignment con đạt 100%.**

### 6.3 Quản lý Baseline và Chỉ số tiến độ
- Hỗ trợ chuẩn 11 Baseline (Baseline 0 là mốc kế hoạch gốc được phê duyệt lúc bắt đầu dự án; Baseline 1..10 là các mốc điều chỉnh kế hoạch sau này).
- **% Kế hoạch tại Status Date:** Tính tỷ lệ thời gian làm việc đã trôi qua giữa `baseline_start` và `baseline_finish` so với `status_date` của dự án (nằm trong khoảng 0 đến 100%), sau đó gộp trọng số theo Work.
- **Tỷ lệ tiến độ (Schedule Performance):**
  $$\text{Tỷ lệ tiến độ} = \frac{\% \text{ Hoàn thành thực tế}}{\% \text{ Kế hoạch tại Status Date}}$$

### 6.4 Ngưỡng RAG tiêu chuẩn

| Trục đánh giá | Xanh (Good) | Vàng (Warning) | Đỏ (Critical) |
| :--- | :--- | :--- | :--- |
| **Tiến độ thời gian** | Trễ $\le 5\%$ thời lượng baseline VÀ Tỷ lệ tiến độ $\ge 0.95$ | Trễ $\le 15\%$ HOẶC Tỷ lệ tiến độ $\ge 0.85$ | Trễ $> 15\%$ HOẶC Tỷ lệ tiến độ $< 0.85$ |
| **Phạm vi (Scope)** | Tỷ lệ task lá hoàn thành $\ge 95\%$ | Hoàn thành từ $85\%$ đến dưới $95\%$ | Hoàn thành dưới $85\%$ |
| **Chất lượng bàn giao** | Điểm trung bình $\ge 4.0$ VÀ không có Deliverable nào bị Từ chối | Điểm trung bình $\ge 3.0$ | Điểm $< 3.0$ HOẶC có Deliverable bị Từ chối |

* **RAG Tổng:** Mặc định lấy theo **màu xấu nhất** trong 3 trục. PM có quyền ghi đè kèm lý do bắt buộc (in đậm trên trang đầu báo cáo).

---

## 7. Bộ máy lập lịch siêu nhẹ, Critical Path và Lịch Calendar

### 7.1 Module Lập lịch TypeScript thuần (Isomorphic Scheduler)
Không cần một engine cồng kềnh, thuật toán lập lịch được đóng gói thành một thư viện TypeScript thuần (`src/lib/scheduler.ts`), chạy được cả trên **Client React** lẫn **Vercel Serverless Function**:
- **Tốc độ:** Xử lý 3.000 task trong **dưới 50ms**.
- **Nghiệp vụ:**
  - Forward Pass tính `Early Start`, `Early Finish`.
  - Backward Pass tính `Late Start`, `Late Finish`.
  - Tính `Total Slack = Late Start - Early Start`. Task có `Total Slack <= 0` được đánh dấu `critical = true`.
  - Trừ ngày nghỉ lễ (`calendar_exception`) và ngày cuối tuần theo `calendar`.
- **Cơ chế Sensor đối chiếu:** Sau mỗi lần import từ MS Project, hàm tự động so sánh cờ `critical` và `total_slack` do Tool tính với giá trị gốc trong file XML (`msp_critical`, `msp_total_slack_minutes`) để cảnh báo sai lệch.

### 7.2 Tích hợp Lịch cá nhân (.ics Feed)
- Xử lý qua Vercel Serverless Function: `GET /api/calendar/feed/:token.ics`.
- Query dữ liệu task từ Supabase theo token bảo mật, sinh file định dạng iCalendar (`text/calendar`) trả về cho ứng dụng Google Calendar / Apple Calendar / Outlook.

---

## 8. Đặc tả Gantt, Timeline và Màn hình tương tác

### 8.1 Thư viện Gantt Web
- Định hướng sử dụng: **DHTMLX Gantt** hoặc **SVAR Gantt**.
- Tận dụng module lập lịch nội bộ (Mục 7) để tính toán ngày và cờ critical, sau đó đẩy trực tiếp xuống cấu hình hiển thị của thư viện Gantt.
- **Tiêu chuẩn tương tác:** Phím tắt theo thói quen MS Project: Enter (sửa ô), Esc (hủy), Alt + Mũi tên phải/trái (Thụt lùi cấp WBS / Tăng cấp), Ctrl + Z (Hoàn tác).

### 8.2 Dải Timeline điều hành (Executive Timeline)
- Thiết kế riêng biệt, đặt ở đầu dashboard hoặc trang báo cáo.
- Nội dung: Chỉ hiển thị các Milestone trọng yếu, các Task tổng cấp 1, hoặc các task có cờ `show_on_timeline = true`.
- Hiển thị trực quan: Đường kẻ dọc đỏ `Status Date`, đường kẻ xanh `Hôm nay`, thanh task tô màu theo trạng thái (Xanh: Đúng hạn, Vàng: Nguy cơ, Đỏ: Trễ).

### 8.3 Màn hình "Việc của tôi" (Mobile-first)
- Giao diện tối ưu cho màn hình điện thoại di động:
  - Danh sách công việc được phân công gom nhóm theo: *Quá hạn*, *Hôm nay cần làm*, *Sắp tới*.
  - Thanh trượt hoặc ô nhập nhanh % hoàn thành (0 - 100%), nút bấm "Đánh dấu hoàn thành", ô nhập ghi chú ngắn.

---

## 9. Hệ thống màn hình báo cáo tiến độ (R1 – R8)

| Mã màn hình | Tên màn hình | Nội dung & Chức năng trọng tâm | Phân kỳ |
| :---: | :--- | :--- | :---: |
| **R1** | **Dashboard Dự Án** | Thẻ KPI: % Thực tế so với Kế hoạch, RAG status, Số ngày trễ tổng thể, Task quá hạn, Milestone sắp tới, Top 5 task trễ nhất. Bộ chọn Status Date. | **P0** |
| **R2** | **Báo Cáo Tình Trạng Kỳ** | Chọn kỳ (Tuần/Tháng) -> Xem trước Mẫu A -> Nhập nhận định PM -> Chốt báo cáo (Freeze data) -> Xuất file PDF. Lưu trữ lịch sử các bản đã chốt. | **P0** |
| **R3** | **Danh Sách Theo Dõi** | 3 tab dữ liệu: *Quá hạn*, *Sắp đến hạn (N ngày)*, *Chưa cập nhật tiến độ (> K ngày)*. Xuất Excel chi tiết. | **P0** |
| **R4** | **Bảng Mốc Milestone** | Lưới theo dõi toàn bộ milestone: Ngày kế hoạch, Ngày dự báo, Ngày thực tế, Độ lệch ngày, Trạng thái (Đạt đúng hạn, Đạt trễ, Chờ, Quá hạn, Nguy cơ). | **P0** |
| **R5** | **So Sánh Baseline** | Biểu đồ Gantt 2 thanh song song: Thanh mờ bên dưới (Kế hoạch gốc Baseline), Thanh màu bên trên (Thực tế hiện tại). Lọc nhanh các task lệch tiến độ. | **P0** (1 baseline)<br>**P1** (đa baseline) |
| **R6** | **Tiến Độ Theo Nhân Sự** | Tổng hợp theo từng Resource: Số task được giao, % hoàn thành bình quân, số task trễ hạn, số task chưa cập nhật. (Không dùng xếp loại thi đua cá nhân). | **P0** |
| **R7** | **Đường Cong S-curve** | Biểu đồ lũy kế % Kế hoạch vs. % Thực tế theo trục thời gian, dựng từ bảng snapshot `progress_snapshot`. | **P1** |
| **R8** | **Portfolio Đa Dự Án** | Bảng tổng hợp toàn bộ dự án công ty: Cột RAG, % Tiến độ, Ngày trễ, Milestone tiếp theo, Timeline gom cụm cho Ban Lãnh đạo. | **P1** |

---

## 10. Đánh giá kết quả, chất lượng bàn giao và duyệt đóng dự án

### 10.1 Vòng đời dự án & Khóa dữ liệu
Vòng đời chuyển trạng thái: `Đang chạy (Running)` -> `Đang đánh giá (Evaluating)` -> `Chờ duyệt đóng (Pending Approval)` -> `Đã đóng (Closed)`.  
* **Quy tắc khóa cứng:** Khi dự án ở trạng thái `Pending Approval` hoặc `Closed`, RLS Supabase tự động khóa toàn bộ thao tác `UPDATE/DELETE` trên bảng `task` và `assignment`.

### 10.2 Quy trình 5 bước Đánh giá đóng dự án (Màn hình E1)
1. **Kiểm tra điều kiện tiên quyết (Pre-flight Checks):** Tự động quét 100% task lá phải hoàn thành/hủy, không còn xung đột lịch, 100% Deliverables đã chấm điểm.
2. **Tổng hợp chỉ số tự động:** Tính toán trễ hạn tổng thể, tỷ lệ milestone đúng hạn, số lần đổi lịch (từ journal), RAG 3 chiều.
3. **Phân tích nguyên nhân trễ & Nghiệm thu chất lượng:** Gán lý do trễ từ danh mục `delay_reason`, rà soát bảng điểm Deliverables.
4. **Nhận định của Quản lý dự án:** Nhập bài học kinh nghiệm, kiến nghị bàn giao, ghi đè RAG nếu cần.
5. **Đóng băng & Gửi duyệt:** Bấm "Gửi duyệt" -> Đóng băng số liệu, tính `content_sha256`, khóa dự án và sinh **Bản in chờ duyệt (Mẫu B)**.

### 10.3 Quản lý Chất lượng bàn giao (Deliverables - Q1 & Q2)
- Mỗi dự án khai báo danh mục Sản phẩm bàn giao (`deliverable`) gắn với Milestone nghiệm thu.
- Tiêu chí nghiệm thu (`deliverable_criterion`): Chấm điểm từ 1 đến 5.
- Điểm chất lượng dự án = Trung bình có trọng số của các sản phẩm bàn giao (bỏ deliverable hủy).

### 10.4 Cơ chế Phê duyệt ngoài hệ thống (Offline Approval)
CEO xem xét trên bản in giấy/email, thư ký/PM ghi nhận vào hệ thống:

```
┌──────────────┐      ┌─────────────────────────┐      ┌─────────────┐      ┌───────────────────────────┐
│   BƯỚC 1     │      │         BƯỚC 2          │      │   BƯỚC 3    │      │          BƯỚC 4           │
│ PM gửi duyệt ├─────►│ In "Bản in chờ duyệt"   ├─────►│ Lãnh đạo    ├─────►│ Người ghi nhận nhập       │
│ Khóa dự án   │      │ (Có Watermark DRAFT &   │      │ xem xét     │      │ quyết định vào Tool       │
│ Tính SHA-256 │      │  Mã băm content_sha256) │      │ (Giấy/Email)│      │ (Kèm ảnh chụp bằng chứng) │
└──────────────┘      └─────────────────────────┘      └─────────────┘      └─────────────┬─────────────┘
                                                                                          │
                                ┌─────────────────────────────────────────────────────────┴─────────────┐
                                ▼                                                                       ▼
                   [Trường hợp: ĐƯỢC DUYỆT]                                                [Trường hợp: BỊ TỪ CHỐI]
               - Báo cáo chuyển thành FROZEN                                           - Báo cáo quay về DRAFT
               - Dự án chính thức CLOSED                                               - Mở khóa dự án để sửa
               - Sinh Bản in PDF chính thức (Có Khối ký điện tử)                       - Lý do từ chối hiện đầu trang
```

* **Kiểm soát Dual-Control:** Người ghi nhận duyệt bắt buộc phải khác người lập (`recorded_by_user_id <> creator_user_id`).
* **Bằng chứng đính kèm:** Bắt buộc upload ảnh chụp email hoặc file scan biên bản có chữ ký của CEO lên Supabase Storage bucket `approval-evidence`.
* **Khối ký điện tử:** Trang cuối báo cáo Mẫu B in rõ tên, chức danh người lập, người duyệt (chụp tại thời điểm thao tác), tên thư ký ghi nhận, thời gian và mã băm `content_sha256`.

---

## 11. Quy chuẩn in và xuất báo cáo (Client-side PDF & Storage)

Khác với thiết kế cũ dùng Puppeteer nặng nề trên server, hệ thống **chuẩn hóa phương thức xuất PDF Client-side** giống hệt dự án hiện tại:

### 11.1 Cơ chế xuất PDF Client-side (`html2canvas` + `jsPDF`)
1. **Render template HTML chuẩn in A4:** Giao diện xem trước được thiết kế theo tỷ lệ khung hình A4 dọc (cho văn bản) hoặc A4 ngang (cho Gantt/bảng rộng), nhúng font chuẩn tiếng Việt (Montserrat).
2. **Kết xuất bằng Trình duyệt:** Thư viện `html2canvas` chụp vùng giao diện HTML độ phân giải cao (scale 2x để nét chữ sắc sảo khi in), sau đó `jsPDF` chia trang tự động (`pdf-html-export` pattern).
3. **Lưu trữ & Băm:**
   * Trình duyệt tự động đẩy file PDF (dạng Blob) lên **Supabase Storage** bucket `report-pdfs`.
   * Tính mã SHA-256 của file PDF và cập nhật vào `project_report.pdf_sha256`.
   * Người dùng có thể bấm tải trực tiếp hoặc gửi link PDF cho các bên liên quan.

### 11.2 Hai mẫu báo cáo quy chuẩn
1. **Mẫu A: Báo cáo Tình trạng Định kỳ (1 - 2 trang A4 dọc)**
   - Đầu trang: Logo công ty, Tên dự án, Kỳ báo cáo, Status date, Người lập, Huy hiệu màu RAG tổng.
   - Thẻ tóm tắt chỉ số tiến độ & Milestone.
   - Dải Timeline thu nhỏ thể hiện vị trí ngày báo cáo.
   - Bảng công việc hoàn thành trong kỳ, bảng các mục quá hạn/nguy cơ, bảng mốc Milestone tiếp theo.
   - Nhận định, đề xuất tháo gỡ của PM.
2. **Mẫu B: Báo cáo Đánh giá Kết thúc Dự án (Tài liệu nhiều trang)**
   - Trang 1: Bìa trang trọng.
   - Trang 2: Tóm tắt điều hành (Executive Summary), RAG 3 chiều, kết luận chung.
   - Trang 3: Mục tiêu, phạm vi và phân tích WBS.
   - Trang 4-5: Biểu đồ Timeline/Gantt tổng thể, bảng mốc Milestone kế hoạch vs thực tế.
   - Trang 6: Phân tích trễ hạn và biểu đồ phân bổ nguyên nhân.
   - Trang 7: Bảng đánh giá chất lượng sản phẩm bàn giao và điểm tiêu chí.
   - Trang 8: Bài học kinh nghiệm & Khuyến nghị chuyển giao.
   - Phụ lục: Danh sách task đầy đủ, lịch sử các lần đổi kế hoạch, nhật ký duyệt.
   - **Trang cuối: Khối ký ghi nhận điện tử chuẩn mực**.

---

## 12. Cơ chế tích hợp hệ thống có sẵn, Danh mục và Người dùng

### 12.1 Đăng nhập & Định danh (Supabase Auth)
- Sử dụng **Supabase Auth** làm tầng xác thực:
  - Hỗ trợ đăng nhập SSO qua Google Workspace / Microsoft Entra ID của công ty.
  - Bảng `app_user` ánh xạ 1:1 với `auth.users.id`.
  - Phân quyền dự án qua bảng `project_member`.

### 12.2 Đồng bộ Danh mục Chức danh (`job_title`)
- Bảng `job_title` trong Supabase đóng vai trò là bản sao chỉ đọc (`source = 'external'`).
- **Endpoint Vercel Serverless Function:** `POST /api/sync/job-titles` (được bảo vệ bằng Secret API Token):
  - Hệ thống Core gọi vào endpoint này (hoặc Cron chạy định kỳ) để đẩy danh sách chức danh mới nhất vào Supabase.
  - Trigger Database cấm xóa chức danh external; chức danh ngừng dùng chỉ cập nhật `is_active = false`.

### 12.3 Tự động hóa tác vụ nền (Supabase `pg_cron`)
- Kích hoạt extension `pg_cron` trực tiếp trên Supabase Dashboard.
- Tạo lịch chụp snapshot tiến độ hàng đêm:
  ```sql
  SELECT cron.schedule(
    'nightly-progress-snapshot',
    '0 0 * * *', -- Đúng 00:00 mỗi đêm
    $$CALL sp_generate_daily_progress_snapshots()$$
  );
  ```
  *(Thực thi trực tiếp trong cơ sở dữ liệu, không tốn tài nguyên server).*

---

## 13. Ma trận vai trò, phân quyền bảo mật (RLS)

| Hành động & Chức năng | Quản trị viên (Admin) | Quản lý dự án (PM) | Thành viên (Member) | Người xem (Viewer) | Người ghi nhận duyệt |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Xem tiến độ, Gantt, Dashboard | Có | Có | Có | Có | Có |
| Xem thông tin Chi phí & Đơn giá | Có | Có | **KHÔNG** | **KHÔNG** | **KHÔNG** |
| Thêm/Sửa/Xóa Task, Liên kết, Lịch | Có | Có | KHÔNG | KHÔNG | KHÔNG |
| Import / Export file MS Project | Có | Có | KHÔNG | KHÔNG | KHÔNG |
| Lưu Baseline dự án | Có | Có | KHÔNG | KHÔNG | KHÔNG |
| Cập nhật % Assignment của chính mình | Có | Có | **CÓ** | KHÔNG | KHÔNG |
| Cập nhật % Assignment của người khác | Có | Có | KHÔNG | KHÔNG | KHÔNG |
| Khai báo Deliverables, Chấm điểm | Có | Có | KHÔNG | KHÔNG | KHÔNG |
| Lập báo cáo, Gửi duyệt đóng dự án | Có | Có | KHÔNG | KHÔNG | KHÔNG |
| Ghi nhận quyết định duyệt của Lãnh đạo | **CÓ** *(nếu không lập)* | KHÔNG | KHÔNG | KHÔNG | **CÓ** *(nếu không lập)* |
| Mở lại dự án đã đóng | **CÓ** *(bắt buộc lý do)* | KHÔNG | KHÔNG | KHÔNG | KHÔNG |
| Cấu hình Thông tin công ty & Danh mục | **CÓ** | KHÔNG | KHÔNG | KHÔNG | KHÔNG |

* **Bảo vệ RLS:** Supabase RLS đảm bảo người dùng chỉ đọc được các cột chi phí nếu role là Admin hoặc PM. Thành viên thường bị chặn ở tầng Database, không thể hack qua DevTools.

---

## 14. Phân kỳ tính năng: P0, P1, P2

### 14.1 Phiên bản P0 (MVP Hoàn chỉnh - Làm ngay trên Vercel + Supabase)
* **Lõi Tiến độ & Lập lịch:** Cây WBS đa cấp, sửa tại chỗ (in-line edit), thụt/lùi cấp; 4 loại quan hệ liên kết và độ trễ; Module TypeScript tự tính ngày, Slack, Critical Path nội bộ kèm Sensor cảnh báo; Cập nhật tiến độ theo Assignment, cộng dồn trọng số, dịch lịch có xem trước.
* **Gantt & Trực quan:** Biểu đồ Gantt (thanh %, đường status date, critical path đỏ, thanh baseline mờ, zoom Ngày/Tuần/Tháng/Quý); Dải Timeline điều hành; Lịch trong app và link feed `.ics` chỉ đọc; Màn hình "Việc của tôi" trên Mobile.
* **Trao đổi MS Project:** Import file XML có xem trước diff và rollback theo batch (chạy qua Vercel Function); Export file XML tương thích MS Project.
* **Báo cáo & Đóng dự án:** Dashboard R1, Báo cáo kỳ R2 (Mẫu A), Danh sách theo dõi R3, Bảng milestone R4, So sánh Baseline R5 (1 baseline), Tiến độ nhân sự R6; Đánh giá kết thúc E1 (Mẫu B); Quản lý Deliverables Q1 và chấm điểm nghiệm thu Q2; Luồng ghi nhận duyệt Offline có kiểm soát Dual-control và khối ký điện tử; Quản lý hồ sơ công ty và đồng bộ danh mục chức danh; Xuất PDF Client-side lưu trữ vào Supabase Storage.
* **Nền tảng:** Đăng nhập Supabase Auth (SSO/Local), RLS Database, Ghi vết Journal, Thông báo Email/Slack, Supabase `pg_cron` snapshot hàng đêm.

### 14.2 Phiên bản P1 (Nâng cao năng suất - Sau bản đầu 1-2 tháng)
* Đính kèm tệp tin đa định dạng trên từng Task vào Supabase Storage.
* Hỗ trợ so sánh đa Baseline (Baseline 0 vs Baseline 1..n).
* Biểu đồ đường cong S-curve lũy kế (R7) và Bảng tổng hợp đa dự án Portfolio (R8).
* Chế độ xem bảng Kanban theo trạng thái công việc.
* Đánh giá giữa kỳ tại Milestone (loại `checkpoint`, không khóa dự án).
* Tạo mẫu dự án (Project Templates) và sao chép dự án nhanh.
* Tự động gửi email báo cáo định kỳ qua Supabase Edge Functions / Resend.

### 14.3 Phiên bản P2 (Mở rộng quy mô - Khi có nhu cầu lớn)
* Đọc trực tiếp định dạng nhị phân `.mpp` thông qua backend integration engine (MPXJ).
* Quản lý tài chính dự án chuyên sâu: Kế hoạch ngân sách, chi phí thực tế, chỉ số EVM.
* Hệ thống chấm công chi tiết hàng ngày (Timesheet) để mở khóa phân tích chênh lệch giờ công thực tế.
* Cân bằng tài nguyên tự động (Resource Leveling), lập lịch theo nỗ lực (Effort-driven).
* Tích hợp chữ ký số pháp lý (PKI / Token USB / SmartCA).

---

## 15. Các bài toán hóc búa và nhật ký quyết định kiến trúc (ADR)

| Mã ADR | Chủ đề quyết định | Quyết định được chọn | Lý do & Lợi ích |
| :---: | :--- | :--- | :--- |
| **ADR-01** | **Hạ tầng triển khai** | **Vercel + Supabase (Serverless/BaaS)** | Tận dụng 100% kinh nghiệm và hạ tầng sẵn có của công ty, chi phí $0, không cần cài đặt hay duy trì VPS. |
| **ADR-02** | **Cơ sở dữ liệu** | **Supabase PostgreSQL 16+** | Hỗ trợ tuyệt vời kết hợp quan hệ và JSONB; có sẵn RLS bảo mật phân quyền; có sẵn `pg_cron` chụp snapshot đêm. |
| **ADR-03** | **Chiến lược Xuất PDF** | **Client-side (`html2canvas` + `jsPDF`)** | Loại bỏ hoàn toàn Puppeteer server; render nhanh chóng trên máy khách, giữ nguyên font tiếng Việt, upload trực tiếp lên Storage. |
| **ADR-04** | **Quyền sở hữu dữ liệu XML** | **File ghi đè Plan, Tool giữ Progress** | Loại bỏ rủi ro mất dữ liệu thực tế khi PM nạp lại file kế hoạch điều chỉnh từ MS Project. |
| **ADR-05** | **Engine Lập lịch** | **Module TypeScript Isomorphic** | Chạy được cả Client và Serverless Function; tính toán 3.000 task chỉ mất < 50ms. |
| **ADR-06** | **Tính bất biến Báo cáo** | **Trigger Database + Hash SHA-256** | Báo cáo sau khi chốt hoặc gửi duyệt là tài liệu pháp lý nội bộ bất biến, không thể bị sửa lén. |
| **ADR-07** | **Phê duyệt Lãnh đạo** | **Offline Approval + Dual Control** | Phù hợp 100% với văn hóa làm việc thực tế của BOD; lưu vết điện tử minh bạch kèm ảnh bằng chứng trên Storage. |

---

## 16. Harness Engineering, bộ tài liệu dự án và quy tắc Repo

Áp dụng phương pháp luận **Harness Engineering** để dẫn dắt các tác tử trí tuệ nhân tạo (AI Coding Agents) phát triển phần mềm chuẩn xác:

### 16.1 Cấu trúc Repository chuẩn (Tương thích Vercel + Supabase)
```text
├── README.md                 # Hướng dẫn chạy dev & deploy Vercel
├── AGENTS.md                 # Chỉ dẫn nghiệp vụ cho AI Dev
├── INVARIANTS.md             # Bộ quy tắc bất biến cấm vi phạm (Luật cứng)
├── Makefile                  # Điểm chạm thực thi: make check, make test...
├── vercel.json               # Cấu hình Vercel Serverless Functions, Rewrites, Headers
├── .agents/skills/           # Các kỹ năng chuyên sâu của agent (Supabase, UI, PDF...)
├── docs/                     # Tài liệu thiết kế hệ thống có version control
│   ├── architecture/         # Sơ đồ kiến trúc, ADR-01..07, Data model
│   ├── mspdi/                # Bảng mapping chi tiết thẻ XML và logic chuyển đổi
│   └── api/                  # Hợp đồng API
├── supabase/
│   ├── migrations/           # 0001_scope.sql -> 0006_job_title.sql
│   └── seed.sql              # Dữ liệu khởi tạo (Lịch chuẩn, Chức danh mẫu)
├── api/                      # Vercel Serverless Functions
│   ├── mspdi/
│   │   ├── import.ts         # Parse XML & tính Diff
│   │   └── export.ts         # Sinh file XML MSPDI
│   ├── calendar/
│   │   └── [token].ics.ts    # Cung cấp iCalendar feed
│   └── sync/
│       └── job-titles.ts     # Đồng bộ chức danh từ Core
├── src/
│   ├── components/           # UI Components (Shadcn UI, Gantt, Timeline)
│   ├── lib/
│   │   ├── supabase.ts       # Supabase Client khởi tạo
│   │   ├── scheduler.ts      # Engine tính lịch & Critical Path (TS thuần)
│   │   └── pdf-export.ts     # Bộ xuất PDF Client-side (html2canvas + jsPDF)
│   └── views/                # Các màn hình R1..R8, E1, Q1, Q2
└── tests/
    ├── fixtures/mspdi/       # Tập hợp các file XML MS Project thật làm Golden Test
    └── sensors/              # Bộ test đối chiếu kết quả tính với MS Project
```

---

## 17. Chiến lược kiểm thử tự động (Sensors & Golden Tests)

Mọi quy tắc nghiệp vụ quan trọng đều phải được bảo vệ bằng các kịch bản kiểm thử tự động (Sensors) tích hợp vào lệnh `make check`:

1. **Bộ Golden-file MSPDI Test:**
   * Thu thập ít nhất 5 file XML MS Project mẫu từ thực tế: Có liên kết phức tạp, có ngày nghỉ lễ đặc biệt, có baseline.
   * Kịch bản: Import vào hệ thống -> Export ra file mới -> Import ngược lại. Đảm bảo dữ liệu không bị thất thoát (`msp_extra` bảo lưu 100%) và không bị lệch ngày.
2. **Kiểm thử Thuật toán Lập lịch (Schedule Engine Sensor):**
   * Chạy unit test so sánh kết quả tính `total_slack` và cờ `critical` của module `scheduler.ts` với kết quả gốc trong file mẫu MS Project.
3. **Kiểm thử Bất biến Báo cáo (Immutability Sensor):**
   * Tạo báo cáo -> Chuyển sang `pending_approval` hoặc `frozen`.
   * Cố tình gửi lệnh UPDATE/DELETE trực tiếp bằng Supabase Client vào bảng `project_report`: Database Trigger bắt buộc phải chặn và ném lỗi ngoại lệ.
4. **Kiểm thử Luồng Duyệt Offline:**
   * Thử nghiệm trường hợp người ghi nhận duyệt trùng với người tạo báo cáo: Database Check Constraint bắt buộc phải chặn đứng.
   * Kiểm tra mã `content_sha256` trên bản in PDF có khớp 100% với chuỗi băm của payload dữ liệu JSON đóng băng.

---

## 18. Checklists khởi tạo dự án mới cho Dev (Vercel + Supabase)

Dành cho Tech Lead / Senior Dev khi bắt đầu khởi tạo dự án:

### Danh mục hành động kỹ thuật (Action Items)
- [ ] **Bước 1: Khởi tạo Git Repo độc lập** với cấu trúc thư mục chuẩn tại Mục 16.1 (`src/`, `api/`, `supabase/`).
- [ ] **Bước 2: Tạo Project mới trên Supabase** (lấy `SUPABASE_URL` và `SUPABASE_ANON_KEY`).
- [ ] **Bước 3: Nạp và kiểm tra bộ Migration SQL (`0001` đến `0006`)** trực tiếp qua Supabase SQL Editor hoặc Supabase CLI; cấu hình các RLS Policies.
- [ ] **Bước 4: Tạo 3 Storage Buckets trên Supabase:** `project-files`, `report-pdfs`, `approval-evidence` (đặt chế độ Private kèm Policy truy cập).
- [ ] **Bước 5: Kích hoạt `pg_cron` trên Supabase** để chạy Stored Procedure snapshot tiến độ 00:00 hàng đêm.
- [ ] **Bước 6: Tạo file `vercel.json`** cấu hình rewrites và Serverless Functions tương tự dự án hiện tại.
- [ ] **Bước 7: Viết module `src/lib/scheduler.ts`** và chạy Unit Test đối chiếu với 3 file XML mẫu trong `tests/fixtures/mspdi/`.
- [ ] **Bước 8: Cài đặt DHTMLX Gantt / SVAR Gantt** và tích hợp bộ xuất PDF client-side (`html2canvas` + `jsPDF`).

---
*Tài liệu này là căn cứ kỹ thuật chính thức và duy nhất cho toàn bộ quá trình xây dựng công cụ Quản lý Tiến độ Dự án phiên bản 2.2 trên nền tảng Vercel + Supabase.*
