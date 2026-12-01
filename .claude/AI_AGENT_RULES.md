# 🤖 AI Agent Governance & File Organization Rules (Source-Transcript)

**Scope**: Claude Code, Cursor, Antigravity, GitHub Copilot.

---

## 🗂️ 1. Quy Tắc Thư Mục Gốc (Root is Sacred)

**Chỉ cho phép các file cấu hình hệ thống nằm ở root:**
- `AGENTS.md`, `GEMINI.md`, `.gitignore`, `.gitattributes`, `README.md`
- Cấu hình IDE: `.cursor/`, `.claude/`, `.agents/`

❌ **TUYỆT ĐỐI CẤM ở thư mục gốc**:
- File test tạm thời (`test_*.py` - phải đặt vào `tests/`)
- Tool/script thực thi (`tools/`)
- File âm thanh, transcript (`doc/ghi_am/`, `doc/transcripts/`)
- Ấn phẩm đầu ra (`output/`)
- Log chu trình (`runs/`)

---

## 📁 2. Phân Cấp Thư Mục Chuẩn Của Dự Án

```
Source-Transcript/
├── .agents/
│   ├── rules/          # Các rules chuyên biệt (music, security, graphify)
│   └── skills.json     # Khai báo registry trỏ về doc/Skill/
├── .cursor/            # Cấu hình rules và MCP cho Cursor IDE
├── .claude/            # Cấu hình AI Agent Governance
├── doc/
│   ├── ghi_am/         # File âm thanh thô (LOCAL ONLY - cấm commit)
│   ├── transcripts/    # File bóc băng & văn bản gốc
│   ├── Skill/          # Kho lưu trữ 11 Skills chuyên biệt + các gói .skill
│   └── glossary.txt    # Từ điển thuật ngữ MISA AMIS, nhân sự KTT
├── harness/            # Vòng lặp 5 pha tự hành (gather, curate, act, verify)
├── tools/              # Các công cụ dòng lệnh (Whisper, PDF export, ký số, scan)
├── tests/              # Bộ test tự động (pytest / unittest)
├── runs/               # Nhật ký chu trình JSONL
└── output/             # Cổng xuất bản biên bản họp HTML/PDF chính thức
```

---

## 🧹 3. Clean As You Go (Dọn dẹp liên tục)

1. Khi tạo script debug tạm thời: Đặt tại `tmp/` hoặc `scratch/` (đã đưa vào `.gitignore`).
2. Xóa bỏ hoặc chuyển vào `tests/` hoặc `tools/` đúng quy hoạch.
3. Không để lại file log rác ngoài thư mục `runs/`.
