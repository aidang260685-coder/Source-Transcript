<#
.SYNOPSIS
    Tự động khởi tạo và triển khai bộ khung setup chuẩn (AI Gateway, Governance, UI/UX, Skills) sang dự án mới.
.PARAMETER TargetPath
    Đường dẫn tuyệt đối đến thư mục dự án mới.
.PARAMETER ProjectName
    Tên dự án mới.
.PARAMETER Domain
    Lĩnh vực hoặc mô tả nghiệp vụ của dự án mới.
#>

param (
    [Parameter(Mandatory=$true)]
    [string]$TargetPath,

    [Parameter(Mandatory=$false)]
    [string]$ProjectName,

    [Parameter(Mandatory=$false)]
    [string]$Domain = "Enterprise Web Application"
)

$ErrorActionPreference = "Stop"

# Xác định thư mục nguồn (Source root)
$SourceRoot = (Resolve-Path "$PSScriptRoot\..\..\..").Path

if (-not $ProjectName) {
    $ProjectName = Split-Path $TargetPath -Leaf
}

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "🚀 ĐANG KHỞI TẠO BỘ KHUNG CHUẨN CHO DỰ ÁN MỚI" -ForegroundColor Cyan
Write-Host "   - Dự án: $ProjectName" -ForegroundColor Yellow
Write-Host "   - Lĩnh vực: $Domain" -ForegroundColor Yellow
Write-Host "   - Đích đến: $TargetPath" -ForegroundColor Yellow
Write-Host "   - Nguồn template: $SourceRoot" -ForegroundColor Yellow
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Tạo cấu trúc thư mục đích
Write-Host "`n📁 1. Tạo cấu trúc thư mục chuẩn..." -ForegroundColor Green
$dirs = @(
    "$TargetPath\.agents\rules",
    "$TargetPath\.agents\skills",
    "$TargetPath\.agents\workflows",
    "$TargetPath\.claude",
    "$TargetPath\.cursor\rules",
    "$TargetPath\api",
    "$TargetPath\docs",
    "$TargetPath\scripts\database",
    "$TargetPath\supabase\migrations",
    "$TargetPath\templates\ai-framework"
)

foreach ($d in $dirs) {
    if (-not (Test-Path $d)) {
        New-Item -ItemType Directory -Force -Path $d | Out-Null
    }
}

# 2. Copy toàn bộ templates/ai-framework/
Write-Host "📦 2. Sao chép bộ khung mẫu (templates/ai-framework)..." -ForegroundColor Green
if (Test-Path "$SourceRoot\templates\ai-framework") {
    Copy-Item -Path "$SourceRoot\templates\ai-framework\*" -Destination "$TargetPath\templates\ai-framework" -Recurse -Force
}

# 3. Triển khai AI Agent Governance
Write-Host "🤖 3. Thiết lập AI Agent Governance (.agents, .claude, .cursor)..." -ForegroundColor Green

# Sinh AGENTS.md được cá nhân hóa theo Domain của dự án mới
$agentsMdContent = @"
# Workspace Rules - AI Agent Development & Quality Standards ($ProjectName)

> **Dự án**: $ProjectName
> **Lĩnh vực**: $Domain
> **Design System (SSOT)**: `DESIGN.md`

---

## 🧭 1. Định Tuyến Kỹ Năng (Skill Routing)

Trước khi thực hiện các tác vụ chuyên biệt, AI Agent phải tham khảo và kích hoạt skill tương ứng trong `.agents/skills/`:
- Dùng `cyber-security-expert` cho rà soát an ninh mã nguồn, RLS Supabase, và Release Gate trước khi deploy.
- Dùng `harness-engineering` cho việc xây dựng vòng lặp kiểm chứng độc lập (GATHER -> CURATE -> ACT -> VERIFY -> RETRY) chống ảo giác.
- Dùng `graphify` để tra cứu quan hệ module/hàm/schema qua đồ thị tri thức AST (`graphify-out/`).
- Dùng `ui-ux-pro-max` & `executive-bsc-design` để tối ưu visual hierarchy, responsive layout và dashboard số liệu.
- Dùng `pdf-html-export` để xuất PDF báo cáo A4 độ nét cao không bị lỗi cuộn ngang.
- Dùng `vietnamese-spellcheck` để soát lỗi chính tả và chuẩn hóa hiển thị tiếng Việt trên giao diện.

---

## 📐 2. Quy Tắc Nghiệp Vụ Cốt Lõi

1. **Zero Hardcoding**: Tuyệt đối không hardcode ID, URL, danh mục lựa chọn hoặc tỷ lệ tiến độ trong giao diện. Tất cả cấu hình động phải được quản lý qua API/Database.
2. **Narrow Try/Catch & User Feedback**: Mọi thao tác bất đồng bộ phải có khối try/catch hẹp, có thông báo toast thân thiện, không bao giờ nuốt lỗi im lặng.
3. **Type Safety & No Any**: 100% mã nguồn TypeScript phải có định nghĩa kiểu rõ ràng. Không dùng kiểu `any`.

---

## 🎨 3. Tiêu Chuẩn Giao Diện & Trải Nghiệm (UI/UX Standards)

1. **Bảng Dữ Liệu (Data Tables)**:
   - Luôn có cột **STT (Số thứ tự)** động: `((currentPage - 1) * pageSize) + index + 1`. Chiều rộng cố định 55px.
   - **Thao tác (Actions)**: Chỉ giữ tối đa 1 nút chính (Xem/Sửa). Gom toàn bộ hành động phụ vào `DropdownMenu` với icon `MoreVertical`.
2. **Thanh Công Cụ (Toolbar)**:
   - Nằm trong 1 container duy nhất (`bg-slate-50/50 border border-slate-200/60 rounded-xl p-3`).
   - Tìm kiếm bên trái (`max-w-md`), các nút thao tác bên phải (đồng bộ chiều cao `h-8` hoặc `h-9`, không lồng viền kép).
3. **Đồng Bộ Bo Góc & Combobox**:
   - Tất cả input, select, textarea, button combobox phải có **cùng border-radius** (`0.5rem`).
   - Với danh sách động (Nhân sự, Dự án, Tài nguyên): Luôn dùng **Searchable Combobox** (`cmdk` + `Popover`) thay vì `<Select>` tĩnh.
4. **Số Liệu & Tabular Figures**:
   - Mọi số tiền, tiến độ %, ngày tháng phải áp dụng `font-mono tabular-nums text-right`.

---

## 🔒 4. Kiến Trúc Bảo Mật & Phân Quyền (Security & Access Control)

1. **Frontend không bao giờ lưu trữ Secret Keys**: Tuyệt đối không nhúng `SUPABASE_SERVICE_ROLE_KEY` vào client code.
2. **Row Level Security (RLS)**: 100% bảng dữ liệu trong Supabase phải bật RLS.
3. **SQL Migrations**: Mọi thay đổi cấu trúc bảng phải nằm trong `supabase/migrations/` và có kịch bản rollback.
"@

Set-Content -Path "$TargetPath\.agents\AGENTS.md" -Value $agentsMdContent -Encoding UTF8

# Copy AI_AGENT_RULES.md, rules, workflows
if (Test-Path "$SourceRoot\templates\ai-framework\01-ai-agent-governance\AI_AGENT_RULES.md") {
    Copy-Item -Path "$SourceRoot\templates\ai-framework\01-ai-agent-governance\AI_AGENT_RULES.md" -Destination "$TargetPath\.claude\AI_AGENT_RULES.md" -Force
}
if (Test-Path "$SourceRoot\templates\ai-framework\01-ai-agent-governance\.cursor\rules\ui-audit.mdc") {
    Copy-Item -Path "$SourceRoot\templates\ai-framework\01-ai-agent-governance\.cursor\rules\ui-audit.mdc" -Destination "$TargetPath\.cursor\rules\ui-audit.mdc" -Force
}
if (Test-Path "$SourceRoot\templates\ai-framework\01-ai-agent-governance\.cursor\mcp.json") {
    Copy-Item -Path "$SourceRoot\templates\ai-framework\01-ai-agent-governance\.cursor\mcp.json" -Destination "$TargetPath\.cursor\mcp.json" -Force
}
if (Test-Path "$SourceRoot\.agents\rules") {
    Copy-Item -Path "$SourceRoot\.agents\rules\*" -Destination "$TargetPath\.agents\rules" -Recurse -Force
}

# 4. Triển khai DESIGN.md (SSOT Design System)
Write-Host "🎨 4. Thiết lập DESIGN.md (Executive Navy Palette & 4-Tier Layout)..." -ForegroundColor Green
if (Test-Path "$SourceRoot\templates\ai-framework\05-ui-ux-design-system\DESIGN.md.template") {
    Copy-Item -Path "$SourceRoot\templates\ai-framework\05-ui-ux-design-system\DESIGN.md.template" -Destination "$TargetPath\DESIGN.md" -Force
}

# 5. Triển khai Universal AI Gateway & SQL Migration
Write-Host "🧠 5. Thiết lập Universal AI Gateway (Multi-provider Proxy)..." -ForegroundColor Green
if (Test-Path "$SourceRoot\templates\ai-framework\02-universal-ai-gateway\server.js") {
    Copy-Item -Path "$SourceRoot\templates\ai-framework\02-universal-ai-gateway\server.js" -Destination "$TargetPath\api\ai-proxy.js" -Force
}
if (Test-Path "$SourceRoot\templates\ai-framework\02-universal-ai-gateway\ai_config_schema.sql") {
    Copy-Item -Path "$SourceRoot\templates\ai-framework\02-universal-ai-gateway\ai_config_schema.sql" -Destination "$TargetPath\supabase\migrations\20261130_ai_config_schema.sql" -Force
}

# 6. Sao chép các Skills cốt lõi
Write-Host "🧰 6. Cài đặt các Skills cốt lõi vào .agents/skills/..." -ForegroundColor Green
$coreSkills = @(
    "cyber-security-expert",
    "harness-engineering",
    "graphify",
    "mpp-project-reader",
    "executive-bsc-design",
    "ui-ux-pro-max",
    "ui-ux-design-system",
    "shadcn-ui",
    "pdf-html-export",
    "vietnamese-spellcheck",
    "deploy-to-vercel",
    "code-review",
    "dynamic-theme-engine",
    "print-theme-styling",
    "qr-generation"
)

foreach ($skill in $coreSkills) {
    if (Test-Path "$SourceRoot\.agents\skills\$skill") {
        Copy-Item -Path "$SourceRoot\.agents\skills\$skill" -Destination "$TargetPath\.agents\skills\$skill" -Recurse -Force
    }
}

# 7. Khởi tạo package.json và .env.example (nếu chưa có)
Write-Host "⚙️ 7. Khởi tạo package.json và .env.example..." -ForegroundColor Green
if (-not (Test-Path "$TargetPath\package.json")) {
    $pkgJson = @"
{
  "name": "$($ProjectName.ToLower() -replace '\s+', '-')",
  "private": true,
  "version": "1.0.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build --mode production",
    "preview": "vite preview",
    "lint": "eslint .",
    "typecheck": "tsc --noEmit",
    "ai-proxy": "node api/ai-proxy.js",
    "graph:update": "graphify update .",
    "security:check": "npm audit && npm outdated"
  },
  "dependencies": {
    "@anthropic-ai/sdk": "^0.24.3",
    "@google/generative-ai": "^0.24.1",
    "@hookform/resolvers": "^3.9.0",
    "@radix-ui/react-accordion": "^1.2.0",
    "@radix-ui/react-alert-dialog": "^1.1.1",
    "@radix-ui/react-avatar": "^1.1.0",
    "@radix-ui/react-checkbox": "^1.1.1",
    "@radix-ui/react-dialog": "^1.1.2",
    "@radix-ui/react-dropdown-menu": "^2.1.1",
    "@radix-ui/react-label": "^2.1.0",
    "@radix-ui/react-popover": "^1.1.1",
    "@radix-ui/react-select": "^2.1.1",
    "@radix-ui/react-separator": "^1.1.0",
    "@radix-ui/react-slot": "^1.1.0",
    "@radix-ui/react-switch": "^1.1.0",
    "@radix-ui/react-tabs": "^1.1.0",
    "@radix-ui/react-tooltip": "^1.1.4",
    "@supabase/supabase-js": "^2.58.0",
    "@tanstack/react-query": "^5.56.2",
    "class-variance-authority": "^0.7.1",
    "clsx": "^2.1.1",
    "cmdk": "^1.0.0",
    "cors": "^2.8.5",
    "date-fns": "^3.6.0",
    "dotenv": "^16.4.5",
    "express": "^4.18.2",
    "html2canvas": "^1.4.1",
    "jspdf": "^4.2.1",
    "lucide-react": "^0.462.0",
    "openai": "^4.52.7",
    "papaparse": "^5.5.3",
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "react-hook-form": "^7.53.0",
    "react-router-dom": "^7.15.0",
    "react-to-print": "^3.2.0",
    "recharts": "^2.12.7",
    "sonner": "^1.5.0",
    "tailwind-merge": "^2.5.2",
    "tailwindcss-animate": "^1.0.7",
    "vaul": "^0.9.3",
    "xlsx": "^0.18.5",
    "zod": "^3.23.8"
  },
  "devDependencies": {
    "@types/node": "^22.5.5",
    "@types/react": "^18.3.3",
    "@types/react-dom": "^18.3.0",
    "@vitejs/plugin-react-swc": "^3.5.0",
    "autoprefixer": "^10.4.20",
    "postcss": "^8.4.47",
    "tailwindcss": "^3.4.11",
    "typescript": "^5.5.3",
    "vite": "^5.4.19"
  }
}
"@
    Set-Content -Path "$TargetPath\package.json" -Value $pkgJson -Encoding UTF8
}

if (-not (Test-Path "$TargetPath\.env.example")) {
    $envContent = @"
# =====================================================
# CẤU HÌNH BIẾN MÔI TRƯỜNG CHO $ProjectName
# =====================================================

# 1. Supabase Client & Backend
VITE_SUPABASE_URL=https://your-project.supabase.co
VITE_SUPABASE_ANON_KEY=your-anon-key
SUPABASE_SERVICE_ROLE_KEY=server-only-service-role-key

# 2. Universal AI Gateway & LLM Keys (Server-side Only)
AI_PROXY_PORT=3002
VITE_AI_GATEWAY_URL=http://localhost:3002
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-1.5-flash
OPENAI_API_KEY=your-openai-api-key
ANTHROPIC_API_KEY=your-anthropic-api-key
DEEPSEEK_API_KEY=your-deepseek-api-key

# 3. Security
ALLOWED_ORIGINS=http://localhost:5173,http://localhost:8080
"@
    Set-Content -Path "$TargetPath\.env.example" -Value $envContent -Encoding UTF8
}

Write-Host "`n🎉 HOÀN TẤT KHỞI TẠO BỘ KHUNG CHO DỰ ÁN MỚI!" -ForegroundColor Cyan
Write-Host "Các bước tiếp theo:" -ForegroundColor Yellow
Write-Host "  1. cd `"$TargetPath`"" -ForegroundColor White
Write-Host "  2. npm install" -ForegroundColor White
Write-Host "  3. cp .env.example .env.local" -ForegroundColor White
Write-Host "  4. npm run dev`n" -ForegroundColor White
