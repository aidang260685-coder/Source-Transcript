# Quy trình Harness Engineering & Workflow cho Phân tích & Cover Nhạc

Tài liệu này mô tả kiến trúc 5 pha chuẩn **Harness Engineering** áp dụng cho hệ thống phân tích âm nhạc, lời hát tiếng Việt và tạo bản cover đa phong cách (`harness/music_cover/` + `tools/music_cover_studio.py`).

## 1. Sơ đồ luồng 5 pha + Cổng Xuất Bản

```mermaid
flowchart LR
    G["1. GATHER\nAudio + Lyrics + Blueprint\n(source_id, cô lập lỗi)"] --> C["2. CURATE\nNFC, tách Intro theo onset,\ntách vòng Verse(A)/Chorus(B)"]
    C --> A["3. ACT\nDSP + MIDI 4-track +\nGuide + LRC + MP3 320k"]
    A --> V["4. VERIFY\n8 Cổng Kiểm Chứng\nTất Định Độc Lập"]
    V -->|"Đạt 100% Blocker"| P["PUBLISHABLE GATE\nPromote -> output/\nGhi runs/*.jsonl"]
    V -->|"Lỗi Blocker"| R["5. RETRY\nChẩn đoán & tự sửa\n(max_retries=2)"]
    R -->|"Chưa dậm chân"| C
    R -->|"Vượt trần / Lặp lỗi"| E["ESCALATE\nGiữ tại _draft/\nBáo con người duyệt"]
```

## 2. Hợp đồng 5 pha (`harness/music_cover/`)

| Pha | Module | Nhiệm vụ & Tiêu chí đạt |
| :--- | :--- | :--- |
| **GATHER** | `gather.py` | Thu thập nguồn Audio (`input/music/`), Lyrics (`.lrc`/`.txt`), Blueprint; mỗi nguồn gắn `source_id`, `uri`, `collected_at`. Lỗi nguồn phụ không làm sập vòng chạy. |
| **CURATE** | `curate.py` | Chuẩn hoá UTF-8 NFC; lọc ảo giác Whisper; giới hạn ngân sách dòng lời (`max_lyric_lines_in_context`); ghi sổ cái `dropped`; **tách sạch Intro (`0 -> vocal_onset_s`)** khỏi Verse; **tách vòng hợp âm Verse (`A`) vs Chorus (`B`) vs Bridge (`BR`)**. |
| **ACT** | `act.py` | Chạy công cụ trong allowlist (`phan_tich_nhac.py`, `tao_midi_cover.py`, `render_midi_audio.py`) có timeout cứng; xuất kết quả vào vùng `_staging/` (chưa đẩy ra `output/`). |
| **VERIFY** | `verify.py` | Chạy độc lập 8 cổng kiểm chứng tất định (bảng bên dưới). Không tự chấm cảm tính. |
| **RETRY** | `runner.py` | Chẩn đoán cổng lỗi → bật `strict_repair=True` tối đa `max_retries=2`; phát hiện lỗi lặp lại (dậm chân) hoặc vượt trần thời gian (`max_total_seconds=180s`) → dừng và escalate. Ghi nhật ký mọi pha vào `runs/music_cover_<run_id>.jsonl`. |

## 3. Tám Cổng Kiểm Chứng Tất Định (Deterministic Verify Gates)

| Gate ID | Mức độ | Tiêu chí kiểm chứng |
| :--- | :---: | :--- |
| `G1_MIDI_INTEGRITY` | Blocker | File MIDI hợp lệ SMF Type 1, đủ 5 tracks, **`0` nốt treo (`stuck_notes == 0`)**, tên track ASCII sạch không có dấu `?`. |
| `G2_SECTION_LYRIC_ALIGNMENT` | Blocker | Các đoạn `Intro` / `Interlude` (`intensity=0`) không được chứa lời hát có mốc thời gian. |
| `G3_HARMONIC_QUALITY` | Blocker | Tách tối thiểu 2 vòng hợp âm (Verse vs Chorus), mỗi vòng chính có `>= 3` hợp âm khác nhau, không lặp vô lý `>= 4` ô giống nhau liền kề. |
| `G4_VOCAL_TEMPO_SAFETY` | Warning | Mật độ hát sau khi đổi tempo nằm trong khoảng tự nhiên `0.95 – 3.8 âm tiết/giây`. |
| `G5_EVIDENCE_AND_HONESTY` | Blocker | 100% tài liệu Cover Guide có truy vết `source_id` và bảng **Mức độ tin cậy (`Cao/Vừa/Thấp`)**. |
| `G6_UNICODE_NFC` | Blocker | 100% file văn bản (`.md`, `.json`, `.lrc`) chuẩn UTF-8 và Unicode dựng sẵn NFC. |
| `G7_GUIDE_STRUCTURE` | Blocker | Đủ các mục bắt buộc (Thông số, Chord Chart, Groove/Cách hát, Capo Guitar, Bản quyền) và có **Cue Sheet lời hát** khi có file lời. |
| `G8_AUDIO_RENDER` | Blocker | Khi bật `--render-mp3`: file MP3 tồn tại, dung lượng `>= 50 KB`, không im lặng (`RMS >= -40 dB`) và không clip (`Peak <= 0 dB`). |

## 4. Cổng Xuất Bản & Truy vết

* **Publishable Gate:** Chỉ khi **toàn bộ cổng `Blocker` đạt (`publishable=True`, `status="verified"`)**, thư mục `_staging/` mới được promote sang `output/music/<stem>/cover/`. Nếu thất bại sau `max_retries`, dữ liệu được giữ tại `_draft_cover_<run_id>/` kèm lý do `escalation_reason`.
* **Nhật ký đo lường:** Mọi lần chạy đều ghi chi tiết thời gian thực thi, số mục bị loại ở `CURATE`, kết quả 8 cổng `VERIFY` và trạng thái `PUBLISH/ESCALATE` vào `runs/music_cover_<run_id>.jsonl`.
