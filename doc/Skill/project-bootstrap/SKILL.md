---
name: project-bootstrap
description: Tự động khởi tạo và triển khai bộ khung chuẩn (Universal AI Gateway, AI Agent Governance, UI/UX Design System, 42 Skills, Graphify, Security & Deployment rules) sang bất kỳ thư mục dự án mới nào chỉ bằng một lệnh hoặc yêu cầu đơn giản. Kích hoạt khi người dùng nói 'tạo project mới', 'khởi tạo dự án mới', 'triển khai khung chuẩn sang project', 'scaffold project', 'bootstrap dự án'.
---

# 🚀 Project Bootstrap Skill (Hệ Thống Tự Động Khởi Tạo Dự Án Mới)

Skill này cho phép bạn hoặc AI Agent **nhân bản và thiết lập toàn bộ bộ khung công nghệ chuẩn** (AI Gateway, Agent Governance, UI/UX Design System, Skills, Security, Deployment) sang một dự án mới hoàn toàn tự động chỉ trong vài giây.

---

## 🎯 Khi Nào Kích Hoạt?
Kích hoạt skill này bất cứ khi nào người dùng yêu cầu:
- "Khởi tạo dự án mới tại `<đường_dẫn>`"
- "Triển khai bộ khung chuẩn sang dự án X"
- "Scaffold / bootstrap new project"
- "Tạo project mới từ template của dự án này"

---

## 📋 Quy Trình Thực Hiện Tự Động

### Bước 1: Tiếp nhận thông tin dự án mới
Xác định 3 thông tin cơ bản:
1. **Đường dẫn thư mục đích (`TargetPath`)**: Ví dụ: `D:\Document\SOURCE\project-abc`
2. **Tên dự án (`ProjectName`)**: Ví dụ: `project-abc`
3. **Lĩnh vực nghiệp vụ (`Domain`)**: Quản lý dự án, CRM, E-commerce, HR, ERP, Internal Tool...

### Bước 2: Chạy Script Khởi Tạo Tự Động
Chạy script PowerShell được tích hợp sẵn trong skill:

```powershell
powershell -ExecutionPolicy Bypass -File .agents/skills/project-bootstrap/scripts/bootstrap.ps1 -TargetPath "<ĐƯỜNG_DẪN_DỰ_ÁN_MỚI>" -ProjectName "<TÊN_DỰ_ÁN>" -Domain "<LĨNH_VỰC>"
```

### Bước 3: Nội Dung Tự Động Thiết Lập Vào Dự Án Mới
Script sẽ tự động hoàn tất 100% các thành phần:
1. **Cấu trúc quản trị AI (`.agents/`, `.claude/`, `.cursor/`)**:
   - `AGENTS.md`: Tùy biến theo nghiệp vụ của dự án mới.
   - `AI_AGENT_RULES.md`: Bảo vệ thư mục gốc, phân cấp scripts.
   - `ui-audit.mdc`: Tự động audit table, toolbar, form bo góc trên Cursor IDE.
   - `mcp.json`: Kết nối Supabase & Filesystem MCP.
2. **Thiết kế UI/UX Chuẩn (`DESIGN.md`)**:
   - Bảng màu Executive Navy, CSS HSL Semantic Tokens.
   - Typography Montserrat + Space Grotesk.
   - Bố cục 4 tầng Master Data Layout.
3. **Universal AI Gateway Server (`api/ai-proxy.js`)**:
   - Proxy Node/Express đa nhà cung cấp: Gemini, OpenAI, Claude, DeepSeek, Ollama.
   - SQL Migration lưu trữ providers trong database Supabase (`supabase/migrations/`).
4. **Hệ Sinh Thái Skills Chuyên Biệt**:
   - Tự động copy các skills cốt lõi: `cyber-security-expert`, `harness-engineering`, `graphify`, `ui-ux-pro-max`, `executive-bsc-design`, `shadcn-ui`, `pdf-html-export`, `vietnamese-spellcheck`, `deploy-to-vercel`, `code-review`.
5. **Cấu hình Dependencies (`package.json`) & Biến Môi Trường (`.env.example`)**:
   - Tạo sẵn `package.json` với đầy đủ Radix, Shadcn, TanStack Query, Sonner, Zod, Lucide...
   - Tạo sẵn `.env.example`.
6. **Bộ Khung Tham Khảo Đầy Đủ (`templates/ai-framework/`)**:
   - Giữ lại trọn bộ 8 modules mẫu để đội phát triển tra cứu bất cứ lúc nào.

---

## ⚡ Các Lệnh Sau Khi Khởi Tạo Xong
Sau khi script hoàn thành, hướng dẫn người dùng chạy 3 lệnh sau tại thư mục mới:
```bash
cd <ĐƯỜNG_DẪN_DỰ_ÁN_MỚI>
npm install
cp .env.example .env.local
npm run dev
```
Mọi AI Coding Agent (Cursor, Claude Code, Antigravity) khi mở thư mục dự án mới sẽ tự động tuân thủ 100% quy chuẩn đã được thiết lập.
