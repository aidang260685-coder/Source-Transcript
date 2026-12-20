# Progress Log — TOPPION_PRE_TRAINING KHOÁ BSC 21,22.12 HCM

## Đã xong
- Khởi tạo cấu trúc thư mục `output/TOPPION_PRE_TRAINING_BSC/`
- Tách `evidence/audio.mp3` & `evidence/audio.wav` (16kHz mono)
- Cắt 257 khung hình chuyển cảnh (`evidence/frames/raw_0001.jpg` .. `raw_0257.jpg`)
- Phiên âm `evidence/transcript.md` (446 dòng, tiếng Việt có mốc `[mm:ss]`)

## Đang làm
- Lập `evidence_log.csv` và `kb/SEG-01.md`, `kb/SEG-02.md`, `kb/SEG-03.md`

## Bị chặn / TBD
- `tesseract` và `graphify` chưa cài đặt trên máy; dùng Vision trực tiếp đọc ảnh và Python tạo `graphify-out/graph.json` + `GRAPH_REPORT.md` làm phương án thay thế.

## Việc kế tiếp
- Đối chiếu transcript + ảnh chụp màn hình từng segment
- Xuất `docs/BA_Dev_Spec.md`, `docs/User_Guide.md`, `docs/Training_Guide.md` và chạy `verify/verify.py`
