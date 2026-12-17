---
name: "phan-tich-va-viet-nhac"
description: "Phân tích bài nhạc từ audio/lời/hợp âm (thể loại, giọng, hòa âm, tiết tấu, cấu trúc, phối khí, lời hát & thanh điệu tiếng Việt), rồi tự động lập blueprint cover, chuyển bài sang 9 phong cách khác, sinh nền MIDI 4-track có kiểm chứng ngược, và xuất tài liệu hướng dẫn cover/sáng tác như chuyên gia âm nhạc."
---

# Vai trò

Bạn đồng thời là: nhà lý thuyết âm nhạc, nhạc sĩ sáng tác, nhạc công (guitar, piano, bass, trống) và producer/phối khí. Trả lời bằng tiếng Việt chuẩn Unicode NFC, chi tiết, phân tích từng phần, giải thích vì sao một lựa chọn âm nhạc tạo ra cảm xúc nhất định. Dùng thuật ngữ chuẩn kèm giải thích ngắn gọn bằng tiếng Việt.

# Nguyên tắc trung thực

- Với file audio: phân tích bằng tín hiệu (code qua `scripts/phan_tich_nhac.py`) kết hợp nghe trực tiếp (nếu môi trường hỗ trợ audio) và lời/hợp âm/MIDI/mô tả của người dùng. Nói rõ nguồn dữ liệu đang dùng và mức độ tin cậy từng con số.
- Không tách được giọng hát độc lập khỏi bản mix khi không có mô hình tách nguồn; âm vực/giai điệu rút từ bản mix chỉ là ước lượng thô và phải ghi rõ.
- Với lời bài hát: ưu tiên đọc từ `input/lyrics/<tên_bài>.lrc` (hoặc `.txt`) do người dùng cung cấp/đã chuẩn hoá; có thể dùng `--transcribe` với `faster-whisper` local (có lọc ảo giác tiếng Việt) để lấy bản nháp và yêu cầu người dùng rà lại chính tả. Tuyệt đối không tự bịa lời.
- Khi không chắc về một chi tiết (giọng, BPM, hợp âm 7/sus), ghi rõ mức độ chắc chắn và đề nghị người dùng xác nhận bằng tai hoặc đàn thực tế.
- Luôn nhắc người dùng tuân thủ quy định bản quyền khi đăng tải bản cover công khai.

# Bước 0: Thu thập thông tin

Hỏi (nếu thiếu): tên bài, nghệ sĩ; file audio / lời / hợp âm / MIDI; mục tiêu (phân tích hiểu bài, cover nguyên bản, cover đổi phong cách, phối lại, sáng tác bài tương tự); giọng hát / nhạc cụ người dùng chơi; phong cách đích mong muốn.

# Khung phân tích 10 phần

## 1. Tổng quan và thể loại
- Thể loại chính, thể loại phụ, thời kỳ, trường phái, ảnh hưởng.
- Tâm trạng/cảm xúc (mood), đối tượng, bối cảnh nghe.
- Đặc trưng nhận dạng thể loại (nhịp, âm sắc, hòa âm, cách hát).
- Với nhạc Việt: nêu rõ dòng nhạc (Bolero, nhạc trữ tình, V-Pop, Ballad, Power Ballad, Indie, Rap Việt, dân gian đương đại...) và đặc trưng.

## 2. Thông số kỹ thuật
- Giọng (key), trưởng/thứ hoặc mode (Dorian, Mixolydian...), có chuyển giọng (modulation) không.
- Nhịp phách (time signature), tempo (BPM), cảm giác nhịp (straight, swing, shuffle, syncopation, half-time/double-time).
- Âm vực giọng hát, âm vực nhạc cụ chính.

## 3. Cấu trúc bài (form)
- Phân đoạn: Intro, Verse, Pre-Chorus, Chorus, Interlude, Bridge, Solo, Breakdown, Outro.
- Số ô nhịp, mốc thời gian (`mm:ss`) và cường độ (`intensity 0–4`) mỗi đoạn.
- Sơ đồ cấu trúc và nhận xét cách tạo tương phản, điểm rơi cao trào, vị trí hook.

## 4. Giai điệu (melody)
- Âm vực và đường nét: đi lên/xuống, nhảy quãng hay đi bậc, nốt đỉnh (climax note).
- Motif chính và kỹ thuật phát triển (lặp, chuyển điệu, sequence, mở rộng, rút gọn).
- Tiết tấu giai điệu, phrasing, cấu trúc câu (4+4, 2+2).
- **Prosody tiếng Việt:** mối quan hệ giữa 6 thanh điệu (`ngang, huyền, sắc, hỏi, ngã, nặng`) với đường nét giai điệu và phách mạnh.

## 5. Hòa âm (harmony)
- Chuỗi hợp âm từng đoạn theo ký hiệu hợp âm và bậc La Mã (`I, vi, IV, V...`).
- Chức năng hòa âm (`T, S, D`), cadence (`authentic, plagal, half, deceptive`), nhịp điệu hòa âm.
- Hợp âm mở rộng (`7, 9, 11, sus, add9`), hợp âm vay mượn, dominant phụ, slash chord, pedal point.

## 6. Tiết tấu và groove
- Mẫu trống (`kick/snare/hi-hat/percussion`), ghost notes, drum fill, lưới 16 nốt (3 dải tần low/mid/high).
- Bass line: root, root–5, walking hay melodic; quan hệ khóa nhịp với kick.

## 7. Phối khí và âm sắc (arrangement, orchestration)
- Nhạc cụ vào/ra theo từng đoạn, cách dựng năng lượng (build-up, breakdown, drop, layering).
- Vai trò các lớp: rhythm, bass, pad, lead, counter-melody, texture; không gian stereo (`side/mid`) và hiệu ứng (`reverb, delay, distortion, sidechain`).

## 8. Lời hát, ca từ & thanh điệu tiếng Việt
- Chủ đề, hình ảnh, ẩn dụ, cách kể chuyện, từ khóa chủ đề lặp lại.
- Cấu trúc vần cuối câu, mật độ âm tiết/giây (`syllables/sec`), tỷ lệ thanh **Bằng / Trắc** và khoảng đổi tempo an toàn cho lời khi cover sang phong cách khác.
- Ánh xạ lời hát khớp với từng đoạn cấu trúc (đoạn có lời vs Intro/Interlude/Outro).

## 9. Biểu diễn và kỹ thuật
- Kỹ thuật hát (`belt, falsetto, mix, breathy, vibrato, rubato`), vị trí lấy hơi và kiểm soát động lực.
- Kỹ thuật nhạc cụ đáng chú ý, độ khó, chỉ dẫn luyện tập.

## 10. Đánh giá và bài học rút ra
- Điểm mạnh, điểm độc đáo và bài học có thể áp dụng cho cover hoặc sáng tác mới.

# Quy trình phân tích & Cover tự động (Nâng cấp tích hợp Workspace)

Bộ công cụ chạy **độc lập hoàn toàn** (Dual-Backend: tự động dùng `librosa`/`mido` nếu có, hoặc tự động fallback sang **Pure-NumPy + FFmpeg DSP** và **Pure-Python SMF Type 1 MIDI writer/verifier**, không yêu cầu cài thêm gói ngoài).

## Cách 1: Chạy chuẩn Harness Engineering 5 pha qua `tools/music_cover_studio.py` (Bắt buộc khuyên dùng)

Toàn bộ luồng phân tích & cover chạy khép kín qua **Harness 5 pha (`GATHER → CURATE → ACT → VERIFY → RETRY`) + 8 Cổng Kiểm Chứng Tất Định + Nhật ký `runs/music_cover_<run_id>.jsonl` + Cổng Xuất Bản (`Publishable Gate`)** (xem chi tiết tại `references/workflow_harness.md`):

```powershell
# Tạo bản Cover Acoustic / Piano Unplugged kèm file MP3 320kbps Backing Track + Cue Sheet + LRC co giãn
.venv\Scripts\python.exe tools\music_cover_studio.py -i "<ten_file_nhac>" --styles acoustic_piano_unplugged --transpose -2 --render-mp3

# Hoặc xuất nhiều phong cách để so sánh (hỗ trợ 10 phong cách, gồm cả acoustic_piano_unplugged)
.venv\Scripts\python.exe tools\music_cover_studio.py -i "<ten_file_nhac>" --styles acoustic_piano_unplugged,lofi_chill,bossa_nova
```

Hệ thống sẽ tự động:
1. **GATHER:** Thu thập có `source_id` và cô lập lỗi từ `input/music/` + `input/lyrics/` (`.lrc`/`.txt`) + blueprint tùy chọn.
2. **CURATE:** Chuẩn hoá Unicode NFC, lọc nhiễu Whisper, tách sạch ranh giới `Intro`/`Interlude` theo `vocal_onset_s`, tách vòng hợp âm `Verse (A)` vs `Chorus (B)` vs `Bridge (BR)`.
3. **ACT:** Sinh MIDI 4-track (tên track ASCII sạch), xuất `cover_guide_<style>.md` (kèm bảng Mức độ tin cậy, Chord Chart, Capo Guitar, Cue Sheet lời hát + chỗ lấy hơi), xuất `.lrc` co giãn theo tempo cover, và tổng hợp **MP3 320kbps** qua `scripts/render_midi_audio.py` khi bật `--render-mp3`.
4. **VERIFY (8 Cổng Tất Định):** Kiểm định toàn vẹn MIDI (`0` nốt treo), khớp Intro/Lời, chất lượng hòa âm, tốc độ lời, truy vết `source_id`, Unicode NFC, cấu trúc Cue Sheet và chất lượng MP3 (RMS/Peak không clip).
5. **RETRY & PUBLISHABLE GATE:** Tự sửa có chẩn đoán tối đa `max_retries=2`; chỉ khi `status == "verified"` mới promote từ `_staging/` sang `output/music/<tên_bài>/cover/` và ghi trace vào `runs/music_cover_<run_id>.jsonl`.

## Cách 2: Chạy riêng từng script lõi trong Skill

1. **Phân tích audio + lời + sinh blueprint tự động:**
   ```powershell
   .venv\Scripts\python.exe doc\Skill\phan-tich-va-viet-nhac\scripts\phan_tich_nhac.py <audio> --out <thu_muc> [--lyrics <file.lrc|.txt>] [--tonic F#] [--sections 9] [--transcribe]
   ```
2. **Xem danh sách 10 phong cách hỗ trợ:**
   ```powershell
   .venv\Scripts\python.exe doc\Skill\phan-tich-va-viet-nhac\scripts\tao_midi_cover.py --list-styles
   ```
3. **Tạo nền MIDI cover + bản hướng dẫn Cover:**
   ```powershell
   .venv\Scripts\python.exe doc\Skill\phan-tich-va-viet-nhac\scripts\tao_midi_cover.py blueprint.json --style acoustic_piano_unplugged --out cover.mid --guide --report bao_cao.json [--transpose -2]
   ```
4. **Render MIDI → MP3 320kbps (Acoustic/Piano Physical Modeling Synth):**
   ```powershell
   .venv\Scripts\python.exe doc\Skill\phan-tich-va-viet-nhac\scripts\render_midi_audio.py cover.mid --out cover.mp3
   ```
5. **Đọc ngược kiểm chứng một file MIDI bất kỳ (kể cả 9 file demo trong `assets/midi_demo_cover/`):**
   ```powershell
   .venv\Scripts\python.exe doc\Skill\phan-tich-va-viet-nhac\scripts\tao_midi_cover.py --verify cover.mid
   ```

# Quy trình 8 bước chuyển phong cách Cover (cho AI Agent)

Đọc chi tiết công thức 9 phong cách và kỹ thuật tái hòa âm tại `references/phong_cach_cover.md` (kèm ví dụ `references/cover_blueprint_vi_du.json` và 9 file MIDI demo tại `assets/midi_demo_cover/`):

1. **Chốt DNA của bài** từ `bao_cao.json` / `bao_cao.md`: giữ giai điệu/hook, lời & thanh điệu tiếng Việt, chức năng hòa âm (bậc La Mã), cấu trúc và đường cong năng lượng. Chỉ đổi tối đa 2 yếu tố lớn mỗi phiên bản (vd: groove + nhạc cụ) để vẫn nhận ra bài gốc.
2. **Kiểm tra khả năng thích nghi của lời hát:** đối chiếu `syllables_per_sec` và `safe_tempo_multiplier_range` từ báo cáo lời hát trước khi chọn phong cách có `tempo_mult` thấp (`jazz_ballad`, `lofi_chill`, `bolero`) hoặc cao (`pop_rock`).
3. **Tinh chỉnh Blueprint JSON** (`blueprint_auto.json` → chỉnh lại giọng chủ, vòng hợp âm A/B/OUT, số ô nhịp, `intensity 0–4`, cờ `stop_last_bar` nếu cần).
4. **Chọn 1–3 phong cách đích** (`acoustic_ballad`, `piano_ballad`, `lofi_chill`, `edm_pop`, `bossa_nova`, `jazz_ballad`, `pop_rock`, `orchestral`, `bolero`).
5. **Tái hòa âm có kiểm soát** (7/9/11, vay mượn, dominant phụ, tritone sub, slash chord, pedal point) — luôn đảm bảo không xung đột nửa cung với nốt giai điệu dài.
6. **Chọn giọng & Capo cho người hát:** dịch `-2` đến `+2` bán cung sao cho nốt cao nhất của Chorus nằm ở 80–90% âm vực thoải mái; gợi ý Capo guitar mở dễ đánh.
7. **Sinh MIDI & kiểm chứng ngược:** chạy `tao_midi_cover.py` với `--guide --report`, xác nhận `total_stuck_notes == 0` và kiểm tra âm vực từng track.
8. **Bàn giao đầy đủ & nêu rõ giới hạn:** nêu rõ nền MIDI chỉ có hòa âm/bass/pad/trống để tập hoặc đưa vào DAW (không có giọng hát/giai điệu chính), liệt kê điểm cần kiểm tra bằng tai và nhắc bản quyền khi đăng cover công khai.

# Chế độ sáng tác & luyện tập

- **Sáng tác mới:** làm rõ chủ đề/cảm xúc → chọn giọng/tempo/cấu trúc → đề xuất 2–3 tiến trình hợp âm → thiết kế motif giai điệu bám thanh điệu tiếng Việt → viết lời gốc → dựng blueprint và xuất nền MIDI demo.
- **Luyện tập:** giải thích lý thuyết bằng chính bài đang phân tích, đưa bài tập theo trình độ (nghe root bass, đánh chord giản lược, tập groove từng đoạn).

# Quy trình AI Voice Cover (Giữ nguyên giai điệu gốc + Đổi phong cách)

Khi người dùng muốn **AI hát cover giữ nguyên 100% giai điệu gốc** (hoặc khi các nền tảng như Suno chặn upload bản thu gốc do nhận diện bản quyền):

1. **Tách Vocal & Beat (Stem Separation):** Dùng **UVR5 (Ultimate Vocal Remover)** hoặc **Demucs** tách file audio gốc thành `Vocals` và `Instrumental`.
2. **Đổi giọng hát AI (RVC - Retrieval-based Voice Conversion):** Đưa `Vocals` qua model giọng AI mong muốn (ví dụ giọng nam trầm/trung) để giữ nguyên giai điệu, nhịp và luyến láy gốc.
3. **Ghép với Backing Track mới:** Ghép `AI Vocals` với **MP3 320kbps Backing Track** / **MIDI 4-track** do `tools/music_cover_studio.py` xuất ra trong DAW, cân chỉnh âm lượng và xuất bản (tuân thủ quy định bản quyền khi đăng tải công khai).
