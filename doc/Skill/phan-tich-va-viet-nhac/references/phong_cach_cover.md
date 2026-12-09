# Công thức Cover và Chuyển Phong Cách

Tài liệu này dành cho AI Agent và người làm nhạc: từ báo cáo phân tích (`bao_cao.json` / `bao_cao.md`), dựng bản kế hoạch cover (`blueprint.json`) và phối lại bài hát ở một trong 9 phong cách khác mà vẫn giữ trọn linh hồn bài gốc và sự tự nhiên của lời hát tiếng Việt.

## 1. Cái gì phải giữ, cái gì được đổi

| Giữ nguyên (DNA của bài) | Được đổi (phong cách) |
| :--- | :--- |
| Giai điệu chính và motif/hook (quãng, nhịp điệu giai điệu, nốt nhấn) | Tempo, cảm giác nhịp (straight / swing / half-time / double-time) |
| Lời hát và prosody (trọng âm lời + hướng 6 thanh điệu tiếng Việt) | Nhạc cụ, âm sắc, texture |
| Vòng hợp âm gốc ở mức chức năng (bậc La Mã: vi – IV – I – V...) | Voicing, hợp âm mở rộng (7/9/11), tái hòa âm có kiểm soát |
| Cấu trúc đoạn và đường cong cảm xúc (nhỏ → dâng → bùng → lắng → đỉnh) | Giọng (key) để hợp âm vực người hát, độ dài Intro / Outro |
| Điểm dừng nhạc / khoảng lặng kịch tính (`stop_last_bar`) | Mẫu trống, bass line, điệu đàn (strumming / arpeggio) |

**Quy tắc kiểm tra:** nếu đổi đồng thời cả giai điệu, vòng hợp âm lẫn nhịp độ thì người nghe sẽ không nhận ra bài gốc. Mỗi phiên bản chỉ nên đổi tối đa **2 yếu tố lớn** (ví dụ: đổi groove + nhạc cụ, hoặc đổi groove + tái hòa âm).

## 2. Từ kết quả phân tích sang Blueprint JSON

| Trường trong `bao_cao.json` | Mục đích sử dụng |
| :--- | :--- |
| `tonic_used`, `key_top` | Chốt giọng gốc. Nếu độ tin cậy thấp, nêu 2 giả thuyết (chính/phụ) và kiểm chứng bằng tai. |
| `tempo_bpm`, `tempo_note` | Tempo gốc; với Ballad cần lưu ý nửa tốc độ (`tempo/2`) để không chọn groove quá dồn. |
| `loop_8bar_consensus`, `loop_roman` | Vòng hợp âm gốc (bộ xương để tái hòa âm). Root bass đáng tin hơn chất lượng hợp âm 7/sus. |
| `sections[*].rms_db`, `centroid_hz`, `side_mid` | Đường cong năng lượng → tự động ánh xạ sang `intensity` 0–4 cho từng đoạn. |
| `groove_16th_grid(0-9)` | Biết bài gốc nhấn ở bước 16th nào để giữ lại 1 điểm nhấn làm "neo" nhận diện. |
| `melody_range_est` | Căn cứ dịch giọng (`--transpose`) hợp âm vực người hát. |
| `lyrics_analysis.syllables_per_sec`, `safe_tempo_multiplier_range` | Kiểm tra xem phong cách đích có làm lời hát bị quá nhanh (líu chữ) hay quá chậm (hụt hơi) không. |
| `lyrics_analysis.bang_trac_ratio_pct`, `tone_distribution_pct` | Định hướng cách luyến láy, giữ dấu thanh tiếng Việt khi đổi phong cách. |

Script `scripts/phan_tich_nhac.py` tự động sinh sẵn **`blueprint_auto.json`**; bạn chỉ cần tinh chỉnh lại vòng hợp âm `A/B/OUT`, số ô nhịp hoặc `intensity` nếu muốn trước khi chạy `scripts/tao_midi_cover.py`.

## 3. Mức cường độ (Intensity) cho từng đoạn

| Mức | Lớp nhạc kích hoạt | Ứng với đoạn |
| :---: | :--- | :--- |
| `0` | Chỉ pad + hợp âm dài rất nhẹ, không trống, không bass | Intro ambient, Interlude, Breakdown, Outro lặng |
| `1` | Pad + hợp âm đàn chính (`comp`) + bass nhẹ | Verse 1, nửa đầu Breakdown |
| `2` | + trống nhẹ (`drums_light`: hi-hat/kick thưa), bass chắc | Verse 2, Pre-Chorus |
| `3` | + trống đầy đủ (`drums_full`), crash đầu đoạn, đệm dày | Chorus 1, Chorus 2 |
| `4` | + lớp tăng cường (`extra`: octave trên/dưới), cao trào tối đa | Final Chorus, Bridge/Outro bùng nổ |

**Quy tắc chuyển đoạn:** hạn chế nhảy vọt 2 mức trừ điểm "drop" có chủ ý; khi `intensity` tăng từ đoạn `>= 2` sang đoạn cao hơn, `tao_midi_cover.py` tự động chèn drum fill 4 nốt 16th ở cuối ô nhịp trước.

## 4. Công thức 9 phong cách Cover (kèm thích nghi lời tiếng Việt)

### 4.1 Acoustic Ballad (`acoustic_ballad`)
- **Tempo:** giữ gốc (`1.0x`) hoặc chậm hơn 5–10 BPM; nhịp straight.
- **Nhạc cụ:** Guitar steel/nylon, bass nhẹ, shaker/cajon, strings pad dịu ở Chorus.
- **Điệu đàn:** Strum 8th (Xuống – Xuống – Lên – Lên – Xuống – Lên) hoặc rải p-i-m-a.
- **Hòa âm:** Giữ nguyên độ mộc, thêm `add9`/`sus2` ở cuối câu. Tránh nhồi quá nhiều hợp âm 7/9.
- **Lời & Cách hát:** Giữ nguyên prosody gốc; hát gần mic, rõ phụ âm cuối, mộc mạc tự sự.

### 4.2 Piano Ballad (`piano_ballad`)
- **Tempo:** chậm hơn ~15% (`0.85x`), có thể rubato nhẹ ở Intro/Bridge.
- **Nhạc cụ:** Grand Piano chủ đạo, Strings pad, Acoustic Bass, trống rất tiết chế.
- **Điệu đàn:** Tay trái giữ root–5/octave, tay phải rải arpeggio 8th; Chorus đẩy lên 1 quãng tám.
- **Hòa âm:** Thêm `9`, `11`, slash chord để bass đi liền bậc (vd: `Bm → Bm/A → Bm/G`).
- **Lời & Cách hát:** Tối ưu cho bài ca từ nhiều hình ảnh trữ tình; nới nhẹ cuối câu để ngân trọn nguyên âm dài.

### 4.3 Lo-fi Chill (`lofi_chill`)
- **Tempo:** ~`0.63x` (khoảng 70–85 BPM), swing 16th (~28%).
- **Nhạc cụ:** Electric Piano (Rhodes), Finger Bass mượt, Warm Pad, trống boom-bap, vinyl noise.
- **Hòa âm:** Nâng cấp sang `m9`, `maj9`, `9`, `m11` để tạo màu ấm và sang.
- **Lời & Cách hát:** Nếu mật độ lời gốc chậm (`< 1.8 âm tiết/giây`), tốc độ `0.63x` có thể hơi thưa → nên hát **half-time hoặc giữ tempo thực tế ~78–85 BPM**; nhả chữ hơi trễ sau beat (laid-back), ít vibrato, không gào ở Chorus.

### 4.4 Dance / EDM Pop (`edm_pop`)
- **Tempo:** `1.0x` (120–128 BPM); kick 4-on-the-floor, clap phách 2–4, synth & bass lệch phách (sidechain pumping).
- **Nhạc cụ:** Lead/Saw Synth stabs, Synth Bass, Warm Pad, Drum Machine.
- **Hòa âm:** Giữ vòng gốc, ngắt nhịp dứt khoát ở Chorus; Bridge làm breakdown chỉ còn pad + giọng.
- **Lời & Cách hát:** Bám chắc phách (on-beat), nhả chữ sắc gọn, giữ dải tần `1–4 kHz` thoáng để không mất chữ tiếng Việt.

### 4.5 Bossa Nova / Latin (`bossa_nova`)
- **Tempo:** ~`0.98x` (110–130 BPM), clave bossa lệch phách.
- **Nhạc cụ:** Guitar nylon, Acoustic Bass (root–5), Flute/Vibraphone pad, Rim click & Hi-hat nhỏ.
- **Hòa âm:** Nâng màu Jazz-Latin: `m9`, `maj9`, `7b9` (dominant dẫn về bậc chủ).
- **Lời & Cách hát:** Hát nhẹ, thư thái, ngắt câu bám theo clave lệch phách thay vì dập cứng phách 2–4 kiểu Pop.

### 4.6 Jazz Ballad / Neo-Soul (`jazz_ballad`)
- **Tempo:** ~`0.55x` (60–75 BPM) với swing 8th (`33%`).
- **Nhạc cụ:** Electric Piano/Rhodes, Upright Walking Bass (root – 5 – 3 – approach), Slow Strings, Ride/Brush drums.
- **Hòa âm:** `ii – V – i` hoá, `m9`, `maj9`, `9`, có thể dùng tritone substitution (`V7 → bII7`).
- **Lời & Cách hát:** Tự do phrasing, kéo lùi câu hát tạo cảm giác sang trọng; khi luyến láy trên hợp âm 9, chú ý không làm đổi thanh điệu dấu hỏi/ngã/huyền.

### 4.7 Pop-Rock / Power Rock (`pop_rock`)
- **Tempo:** nhanh hơn ~10% (`1.1x`), trống rock 8th, snare chắc phách 2–4.
- **Nhạc cụ:** Electric Guitar overdrive đánh Power Chord (`5`), Picked Bass 8th, Strings dày, Full Drum Kit.
- **Hòa âm:** Ép sang Power Chord (`root + 5`) để tránh đục âm khi dùng distortion mạnh.
- **Lời & Cách hát:** Kiểm tra tốc độ lời (`syllables/sec` không vượt quá `3.5`); đẩy nội lực chest/mix belt ở Chorus và Bridge.

### 4.8 Orchestral / Cinematic (`orchestral`)
- **Tempo:** ~`0.9x`, nhiều không gian rubato.
- **Nhạc cụ:** String Ensemble (legato), Cello bass, Slow Strings, Timpani/Bass drum nhấn cao trào.
- **Hòa âm:** Pedal point giữ nốt bass dài, suspension `4–3`, crescendo xuyên suốt bài.
- **Lời & Cách hát:** Giữ cột hơi dài, hát theo đường cong động lực (nhỏ ở Verse → bùng nổ rộng ở Final Chorus).

### 4.9 Bolero / Nhạc trữ tình (`bolero`)
- **Tempo:** ~`0.65x` (70–90 BPM), nhịp 4/4 điệu Bolero/Rumba, chập chùm 3 guitar nylon, clave & bongo.
- **Nhạc cụ:** Guitar nylon rải, Acoustic Bass (root – 5 – root), Strings mượt, Clave & Bongo.
- **Hòa âm:** Giữ gọn gàng, nhấn rõ cadence `V7 → i` ở cuối câu để "rớt nhịp" ngọt.
- **Lời & Cách hát:** Cực kỳ chú trọng **6 thanh điệu tiếng Việt** (đặc biệt dấu hỏi, ngã, huyền và vần mở); dùng vibrato vừa phải và luyến nhẹ vào nốt mục tiêu.

## 5. Kỹ thuật tái hòa âm (Reharmonization)

1. **Mở rộng hợp âm:** thêm `7, 9, 11, 13` (an toàn, giữ nguyên chức năng).
2. **Hợp âm vay mượn (Modal Interchange):** mượn từ trưởng/thứ song song (vd: kết bằng trưởng Picardy `i → I`).
3. **Dominant phụ (Secondary Dominant):** thêm `V7` của hợp âm sắp tới.
4. **Tritone Substitution:** thay `V7` bằng `bII7` cách 3 cung (vd: `F#7 → C7`).
5. **Passing Diminished:** chèn hợp âm giảm nối hai hợp âm cách 1 cung.
6. **Bass đi bậc (Slash Chord):** giữ tay phải, hạ bass từng bậc (`Bm → Bm/A → Bm/G → F#`).
7. **Pedal Point:** giữ 1 nốt bass bất biến qua nhiều hợp âm liên tiếp.

**Quy tắc an toàn:** nốt giai điệu dài (`>= 1 phách`) phải thuộc hợp âm mới hoặc là tension hợp lệ (`9/11/13`); tránh tạo xung đột nửa cung (`b9` ngoài hợp âm dominant).

## 6. Chọn giọng & Capo cho người hát

- Dịch giọng (`--transpose -2..+2`) sao cho nốt cao nhất của Chorus nằm trong **80–90% âm vực thoải mái** của người hát.
- Với guitar: ưu tiên các thế bấm mở (`Em, Am, Dm` cho giọng thứ; `C, G, D, A, E` cho giọng trưởng) kết hợp **Capo** (hệ thống tự động gợi ý trong `cover_guide_<style>.md`).

## 7. Kiểm chứng trước khi thu âm

- Đọc ngược file MIDI bằng `tao_midi_cover.py --verify <file.mid>`: bắt buộc **`total_stuck_notes == 0`**.
- Mở file `.mid` trong DAW (FL Studio, Ableton, Logic, Cubase, BandLab, GarageBand), gán soundfont/VST chất lượng cao và hát nháp theo để xác nhận: vị trí phách 1, số ô nhịp từng đoạn, và độ vừa vặn với lời hát.
- Tuân thủ bản quyền âm nhạc khi xuất bản bản cover công khai.
