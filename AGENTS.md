# QUY TẮC CODEBASE & TIÊU CHUẨN NGÔN NGỮ: HỆ THỐNG CHUYỂN ĐỔI GHI ÂM (.M4A) THÀNH BIÊN BẢN HỌP TIẾNG VIỆT

Tài liệu này (`AGENTS.md`) thiết lập các quy tắc bắt buộc cho toàn bộ codebase trong workspace của dự án. Mọi tác vụ chỉnh sửa code, quản lý Skill, xử lý âm thanh, chuẩn hoá transcript và tạo biên bản họp (Meeting Note) đều phải tuân thủ nghiêm ngặt các nguyên tắc dưới đây.

---

## 00. NGUYÊN TẮC BẢO MẬT & BẢO VỆ DỮ LIỆU NGƯỜI DÙNG (HIGHEST PRIORITY - STRICT)

1. **Bảo mật tuyệt đối thông tin người dùng chia sẻ**:
   - Mọi thông tin nhạy cảm người dùng cung cấp bao gồm: **mật khẩu, tài khoản, Personal Access Token (PAT), Secret Key, API Key, thông tin cá nhân, bản ghi âm nội bộ và số liệu kinh doanh** CHỈ được dùng trực tiếp cho tác vụ hiện tại.
2. **CẤM tự ý chia sẻ thông tin cho bất kỳ AI Agent nào khác**:
   - **Tuyệt đối KHÔNG** tự ý gửi, chuyển tiếp (qua subagent prompt, message, network request hay log) bất kỳ thông tin bảo mật, mật khẩu hay token nào cho bất kỳ AI Agent, Sub-agent hay bên thứ ba nào khác.
3. **Quy tắc Bắt buộc Xác nhận (User Confirmation Required)**:
   - Trước khi có bất kỳ hành động nào liên quan đến việc ủy quyền, phân phối hoặc sử dụng lại dữ liệu nhạy cảm / thông tin đăng nhập, AI Agent **bắt buộc phải hỏi rõ và nhận được sự đồng ý (CONFIRM) từ người dùng**.
4. **Bảo vệ mã nguồn & Git**:
   - Tuyệt đối không commit token, mật khẩu, file cấu hình chứa thông tin đăng nhập vào Git. Luôn dùng `.gitignore`, biến môi trường hoặc Windows Credential Manager an toàn.

---

## 01. QUY ĐỊNH BẮT BUỘC: TUYỆT ĐỐI KHÔNG HARDCODE (ZERO HARDCODING POLICY)

1. **CẤM Hardcode Đường dẫn Tuyệt đối (No Hardcoded Absolute Paths)**:
   - **Tuyệt đối KHÔNG** hardcode đường dẫn ổ đĩa vật lý (ví dụ: `C:\...`, `D:\...`, `/home/...`, hoặc `d:\Source-Transcript`).
   - **Bắt buộc dùng đường dẫn động / tương đối**: Sử dụng `Path(__file__).resolve().parent.parent` hoặc các biến `BASE_DIR`, `ROOT_DIR` để mã nguồn chạy độc lập và tương thích trên mọi môi trường.
2. **CẤM Hardcode Mật khẩu, Token & Thông tin Bí mật (No Hardcoded Secrets/Credentials)**:
   - **Tuyệt đối KHÔNG** ghi mật khẩu, Personal Access Token (PAT), Secret Key, API Key trực tiếp vào mã nguồn `.py`, `.json` hay file cấu hình được commit lên Git.
   - Mọi thông tin nhạy cảm phải nạp qua **Biến môi trường (`os.getenv(...)`)**, file `.env` (đã khai báo trong `.gitignore`) hoặc tham số dòng lệnh an toàn.
3. **CẤM Hardcode Cấu hình Mạng & IP nội bộ**:
   - Các thông số như Endpoint URL, VPS IP, Port phải được quản lý qua file cấu hình môi trường hoặc tham số CLI (`argparse`).
4. **CẤM Hardcode Số liệu Nghiệp vụ không có bằng chứng**:
   - Mọi số liệu trong biên bản họp hoặc báo cáo bắt buộc phải trích dẫn và truy vết từ dữ liệu gốc (`citations` / `transcripts` / `glossary`).
5. **QUY ĐỊNH FILE DUNG LƯỢNG LỚN (LARGE FILE POLICY - LOCAL ONLY)**:
   - Toàn bộ file có dung lượng lớn (file ghi âm `.m4a`, `.wav`, `.mp3`, video `.mp4`, checkpoint/model weights, dump dữ liệu) **TUYỆT ĐỐI KHÔNG ĐƯỢC COMMIT VÀ PUSH LÊN GIT**.
   - **Chỉ lưu trữ ở local** trên máy để phục vụ xử lý phiên âm và dữ liệu nội bộ.
   - Khi commit & push, bắt buộc loại trừ qua `.gitignore` và kiểm soát qua chốt chặn `tools/check_large_files.py` (ngưỡng tối đa cho phép là **45 MB**).

---

## 0. Quy Tắc Quản Lý & Lưu Trữ Skill (`doc/Skill/`)

1. **Thư mục gốc duy nhất cho mọi Skill trong dự án**:
   - Toàn bộ các Skill của dự án **bắt buộc** được lưu trữ, đọc và cập nhật trực tiếp tại thư mục: **`doc/Skill/`** (đã được đăng ký tự động qua [`.agents/skills.json`](./.agents/skills.json)).
   - **Khi tạo mới bất kỳ Skill nào**: Bắt buộc tạo thư mục con `doc/Skill/<tên-skill>/SKILL.md` (kèm các thư mục `assets/`, `scripts/`, `resources/` nếu có). Tuyệt đối không tạo skill rải rác ở thư mục khác.
   - **Khi đọc và cập nhật Skill**: Luôn đọc từ `doc/Skill/<tên-skill>/`, cập nhật trực tiếp vào thư mục đó, và đồng bộ đóng gói lại file nén `<tên-skill>.skill` (định dạng ZIP archive chứa thư mục `<tên-skill>/`) ngay trong `doc/Skill/`.
2. **Các Skill chuẩn hiện có trong `doc/Skill/`**:
   - [`harness-engineering`](./doc/Skill/harness-engineering/SKILL.md): Vòng lặp tự hành 5 pha (GATHER, CURATE, ACT, VERIFY, RETRY) cùng các chốt chặn an toàn dữ liệu, trần chi phí và cổng xuất bản.
   - [`ktt-transcript-normalizer`](./doc/Skill/ktt-transcript-normalizer/SKILL.md): Nghe trực tiếp file ghi âm (`.m4a`), ưu tiên nguồn theo thứ tự (Prompt buổi họp > Lời tự giới thiệu trong băng > `doc/meeting_context.md` > Danh bạ tra cứu mặc định), không tự bịa transcript khi không nghe được âm thanh, định danh chính xác nhân sự theo từng buổi họp riêng biệt và chuẩn hoá transcript, thuật ngữ hệ thống (`MISA AMIS`), thương hiệu & mã hàng của Công ty TNHH Kiên Thành Tín.
   - [`meeting-note`](./doc/Skill/meeting-note/SKILL.md): Tạo và cập nhật biên bản họp HTML chuẩn in PDF A4 lưu tại `output/` (gồm 3 khung `khung_kickoff.html`, `khung_weekly.html`, `khung_bsc_kpi.html` cho họp Báo cáo Quý / BSC & KPI từng bộ phận kèm đánh giá sau báo cáo của BOD, và `style.css` với letterhead & logo Công ty TNHH Kiên Thành Tín, font Montserrat). Mọi số liệu, % và quyết định của BOD phải gắn mã dẫn chứng `<span data-ref='file#HH:MM:SS'>`, vượt qua 8 cổng kiểm chứng tất định trước khi xuất bản và ghi log vào `runs/`.
   - [`vietnamese-spellcheck`](./doc/Skill/vietnamese-spellcheck/SKILL.md): Kiểm tra và sửa lỗi chính tả, dấu thanh, khoảng trắng, danh xưng giới tính (`Anh`/`Chị`) và kiểm tra Unicode code point (`check_unicode.py`).
   - [`mpp-project-reader`](./doc/Skill/mpp-project-reader/SKILL.md): Đọc, phân tích tiến độ, WBS, critical path và chi phí từ file Microsoft Project (`.mpp`).
   - [`project-bootstrap`](./doc/Skill/project-bootstrap/SKILL.md): Tự động nhân bản và triển khai bộ khung setup chuẩn (AI Gateway, Agent Governance, Skills, Security & Deployment) sang bất kỳ dự án mới nào.
   - [`graphify`](./doc/Skill/graphify/SKILL.md): Tra cứu kiến trúc dự án và quan hệ module thông qua đồ thị tri thức mã nguồn AST (`graphify-out/`).
   - [`cyber-security-expert`](./doc/Skill/cyber-security-expert/SKILL.md): Rà soát an ninh mã nguồn, quét lỗ hổng và kiểm tra Release Gate trước khi xuất bản.
   - [`code-review`](./doc/Skill/code-review/SKILL.md): Tự động review chất lượng mã nguồn Python, script xử lý và harness.
   - [`pdf-digital-signer`](./doc/Skill/pdf-digital-signer/SKILL.md): Thiết kế, chẩn đoán lỗi, kiểm thử và đóng gói công cụ ký số PDF chuẩn pháp lý PAdES/PKCS#7 (USB Token SAFE-CA / PKCS#11, nhúng chuỗi CA, khung chữ ký vector 2 cột tiếng Việt, nhận diện đơn hàng nhiều trang & điểm neo chữ ký bên bán, bản build Windows `.exe` độc lập).
   - [`phan-tich-va-viet-nhac`](./doc/Skill/phan-tich-va-viet-nhac/SKILL.md): Phân tích bài nhạc & lời hát tiếng Việt (tempo, giọng, vòng hợp âm 8 ô nhịp, cấu trúc, groove, 6 thanh điệu & prosody tiếng Việt), tự động lập blueprint cover, tạo nền MIDI 4-track có kiểm chứng ngược cho 9 phong cách cover và xuất hướng dẫn cover chi tiết qua `tools/music_cover_studio.py`.
   - [`video-to-docs-harness`](./doc/Skill/video-to-docs-harness/SKILL.md): Xử lý video đào tạo/hướng dẫn phần mềm dài thành kho tri thức (`kb/`), tài liệu phân tích nghiệp vụ BA/Dev (`BA_Dev_Spec.md`) và hướng dẫn sử dụng có ảnh (`User_Guide.md`), theo mô hình Harness Engineering và Graphify.

---

## 1. Quy tắc Chuẩn Chính Tả & Ngữ Pháp Tiếng Việt

1. **Chuẩn mã hoá & Unicode**:
   - Toàn bộ file mã nguồn (`.py`), cấu hình (`.txt`), tài liệu (`.md`, `.html`) và kết quả đầu ra bắt buộc dùng bảng mã **UTF-8** và chuẩn **Unicode dựng sẵn (NFC - Normalization Form C)**. Tuyệt đối không trộn lẫn ký tự Unicode tổ hợp (NFD) gây lỗi hiển thị dấu hoặc tìm kiếm.
   - Luôn tuân thủ quy trình rà soát của skill [`vietnamese-spellcheck`](./doc/Skill/vietnamese-spellcheck/SKILL.md) trước khi bàn giao tài liệu.
2. **Chính tả Tiếng Việt chuẩn mực**:
   - Kiểm soát và sửa triệt để các lỗi phát âm vùng miền hoặc lỗi nhận dạng âm thanh đồng âm của AI:
     - Lỗi phụ âm đầu: `ch/tr`, `s/x`, `d/gi/r`, `l/n`, `v/d`.
     - Lỗi vần & phụ âm cuối: `c/t` (`iêc/iêt`, `ươc/ươt`, `ac/at`), `n/ng` (`an/ang`, `ên/êng`), `nh/n`, `ch/t`.
     - Lỗi dấu thanh: dấu hỏi (`?`) và dấu ngã (`~`).
   - Sửa các từ ghép Hán-Việt hay bị Whisper nhận sai trong ngữ cảnh công sở (ví dụ: *"phân tịch"* → *"phân tích"*, *"nghiệm thư"* → *"nghiệm thu"*, *"công lợ"* → *"công nợ"*, *"tiến đồ"* → *"tiến độ"*, *"đối xoát"* → *"đối soát"*).
3. **Thuật ngữ chuyên ngành & Tên riêng**:
   - Giữ đúng nguyên dạng viết hoa/viết thường của thuật ngữ kỹ thuật và quản trị (ví dụ: `MISA AMIS`, `CRM`, `ERP`, `BOD`, `KPI`, `OKR`, `SLA`, `UAT`, `go-live`, `master data`, `SQL Server`, `Power BI`).
   - Tự động đối chiếu và cập nhật vào [`doc/glossary.txt`](./doc/glossary.txt).

---

## 2. Quy tắc Danh Xưng & Giới Tính (Gender) Chuẩn Tiếng Việt Công Sở

1. **Chuẩn hoá Danh xưng theo Giới tính (Gender Accuracy)**:
   - Trong biên bản họp tiếng Việt, danh xưng gắn liền với giới tính và vị thế giao tiếp (**Anh** cho Nam, **Chị** cho Nữ; hoặc **Ông / Bà** trong văn bản trang trọng với đối tác/HĐQT). Không dùng `Mr.` / `Ms.` nửa Anh nửa Việt trừ khi người dùng yêu cầu rõ.
   - **Bắt buộc viết hoa danh xưng khi đi kèm tên riêng**: `Anh Hùng`, `Chị Lan`, `Anh Tân (Kho)`, `Anh Khiêm (KT)`.
2. **Chống nhầm lẫn giới tính từ âm thanh (Anti-Misgendering)**:
   - Khi âm thanh `.m4a` nói nhanh hoặc nối âm, AI nhận dạng giọng nói rất dễ nghe nhầm *"anh"* thành *"em/chị"* hoặc ngược lại, hoặc dịch máy từ tiếng Anh (`he/she/they`, `Mr./Ms.`) sang từ thiếu tự nhiên (*"ông ấy/cô ấy/họ"*).
   - **Quy tắc bắt buộc**:
     - Luôn đối chiếu tên nhân sự với **Danh sách thành phần tham dự** (hoặc [`doc/glossary.txt`](./doc/glossary.txt)) để áp đúng danh xưng `Anh` hoặc `Chị` xuyên suốt 100% văn bản.
     - Nếu một nhân sự được nhắc tên trong cuộc họp nhưng chưa rõ giới tính (`Anh` hay `Chị`), tuyệt đối **không tự đoán bừa giới tính** mà phải giữ nguyên tên kèm cờ `[cần xác nhận danh xưng: Anh/Chị <Tên>]` và liệt kê vào mục cần xác nhận cuối bài.
3. **Định dạng Tên + Tag bộ phận**:
   - Trong Biên bản họp (Meeting Note), mọi cá nhân khi được nhắc đến phải tuân theo định dạng: **`<Danh xưng Anh/Chị> <Tên> (<Tag Bộ phận>)`** (ví dụ: `Anh Tân (Kho)`, `Chị Mai (KT)`, `Anh Khiêm (KT)`), nhất quán 100% từ mục Thành phần tham dự đến Bảng phân công và Kết luận.
4. **Chuyển đổi đại từ khẩu ngữ sang văn phong biên bản**:
   - Lược bỏ và chuyển hoá các đại từ xưng hô khẩu ngữ/thân mật trong lời nói trực tiếp (*"mày - tao"*, *"tớ - cậu"*, *"nó"*, *"ông kia"*, *"bà đó"*) thành danh xưng lịch sự chuẩn mực (`Anh/Chị <Tên> (<Tag>)`, `bộ phận <Tag>`, `nhân sự phụ trách`).

---

## 3. Quy tắc Bảo Toàn Sự Thật & Chuẩn Lập Biên Bản Họp (Strict Evidence-Based & Zero Hallucination)

1. **Tuyệt đối không bịa đặt hoặc suy diễn thông tin**:
   - Mọi thông tin, nội dung, số liệu trong biên bản họp **bắt buộc phải lấy chính xác từ file ghi âm cuộc họp (transcript) hoặc do người dùng trực tiếp bổ sung/xác nhận**.
   - **Tuyệt đối KHÔNG** tự ý thêm ý kiến ngoài lề, không tự đưa các điều khoản hợp đồng/thanh toán không được thảo luận vào biên bản, **KHÔNG** tự suy đoán nguyên nhân, **KHÔNG** tự bịa ra **Số liệu, Tiền tệ, Tỷ lệ %, Ngày tháng, Deadline, hoặc Tên người phụ trách**.
   - Nếu thông tin về người thực hiện hoặc hạn hoàn thành (Deadline) không được chốt rõ trong cuộc họp, bắt buộc ghi **`Chưa xác định`** và tổng hợp vào danh sách cần bổ sung ở cuối biên bản.
2. **Quy tắc Gom & Trình bày Súc tích, Đủ ý (Concise & Comprehensive Synthesis)**:
   - Biên bản họp phải được tổng hợp ngắn gọn, mạch lạc, tránh dài dòng lặp lại:
     - Các ý kiến chỉ đạo của Ban Giám đốc (BOD), các lưu ý phát sinh ngoài hợp đồng (như luồng bổ sung, chính sách bảo hành, trạng thái biểu mẫu) **phải được gom trực tiếp vào phần Kết luận hoặc Bảng phân công nhiệm vụ**, không tách thành nhiều mục phụ rườm rà.
     - Lược bỏ các phần không bàn bạc trong cuộc họp (như điều khoản thanh toán, hợp đồng gốc) trừ khi người dùng yêu cầu trích dẫn.
     - Luôn giữ đầy đủ thông tin kỹ thuật cốt lõi, người chịu trách nhiệm và quy trình phối hợp tiếp theo.
3. **Quản lý đoạn âm thanh độ tin cậy thấp (`[??]`)**:
   - Mọi đoạn transcript có gắn thẻ `[??]` (do `avg_logprob` thấp hoặc `compression_ratio` cao) phải được trích xuất riêng kèm mốc thời gian `[HH:MM:SS -> HH:MM:SS]` để người duyệt kiểm tra lại.
   - Nếu đoạn `[??]` chứa con số, ngày tháng hoặc quyết định quan trọng, phải gắn nhãn `[cần kiểm tra - HH:MM:SS]` ngay tại vị trí đó trong biên bản.

---

## 4. Quy tắc Kỹ Thuật & Codebase (`transcribe_batch.py`)

1. **Xử lý âm thanh đầu vào (`.m4a`, `.mp3`, `.wav`...)**:
   - Dùng `ffmpeg` chuyển về WAV mono `16 kHz`, lọc tần số ngoài dải giọng nói (`highpass=f=80,lowpass=f=7600`) và cân bằng âm lượng động (`dynaudnorm`) để bắt rõ giọng người ngồi xa micro.
2. **Cấu hình `faster-whisper` tối ưu cho Tiếng Việt**:
   - Luôn ép `language="vi"`, bật `vad_filter=True` và `condition_on_previous_text=False` để ngăn chặn lỗi lặp câu vô tận.
   - Phải có bộ lọc `is_hallucination()` để loại bỏ các câu ảo giác tiếng Việt kinh điển của Whisper (như *"Hãy subscribe cho kênh..."*, *"Ghiền Mì Gõ"*, *"Cảm ơn các bạn đã theo dõi..."*).
3. **Xử lý Glossary (`doc/glossary.txt`)**:
   - Sắp xếp các cụm từ sửa lỗi (`sai => đúng`) theo thứ tự **từ dài đến ngắn** trước khi chạy Regex để cụm ngắn không cắt hỏng cụm dài.
   - Dùng ranh giới từ hỗ trợ đầy đủ ký tự tiếng Việt có dấu (`(?<![0-9A-Za-zÀ-ỹ_])...(?![0-9A-Za-zÀ-ỹ_])`) thay vì `\b` hay `\w` mặc định dễ lỗi khi từ chứa dấu gạch ngang hoặc ký tự đặc biệt.
   - Khi tạo `initial_prompt`, cắt theo ranh giới từ hoàn chỉnh, không cắt cụt giữa từ.
4. **Tương thích hệ điều hành Windows**:
   - Luôn cấu hình `sys.stdout.reconfigure(encoding="utf-8")` và ghi/đọc mọi file với `encoding="utf-8"`.
   - Đường dẫn mặc định của `glossary.txt` phải tự động tìm theo thư mục chứa script (`Path(__file__).resolve().parent / "glossary.txt"`) để chạy từ bất kỳ thư mục làm việc nào cũng không bị trượt glossary.

---

## 5. Quy tắc Kỹ thuật Xử lý Nhạc & Tạo Video Karaoke / Lyrics (`tools/process_music.py`)

1. **Khớp thời gian (Timing & Lip-Sync)**:
   - Ca sĩ chưa hát thì tuyệt đối không được cho lời bài hát xuất hiện sớm; đoạn dạo đầu (intro) chỉ hiển thị ảnh nền và dải hashtag ở đỉnh.
   - Luôn dùng AI Faster-Whisper / audio onset để chốt chuẩn xác giây bắt đầu của câu đầu tiên (`[00:xx.xx]`).
2. **Quy tắc Chữ ký & Hashtags**:
   - **Chữ ký**: Nếu hình ảnh nền đã có sẵn chữ ký mộc ở góc phải dưới (ví dụ `HOANG AN`), tuyệt đối **KHÔNG chèn thêm chữ ký** đè lên. Nếu hình chưa có chữ ký, mới chèn ở góc dưới bên phải (**Right-Bottom**, Alignment 3, phông Arial thanh mảnh, mờ 75%).
   - **Hashtags**: Dải hashtags mạng xã hội (`#...`) **luôn được giữ lại** (tự động sinh động từ tên bài hát và nghệ sĩ nếu không truyền thủ công), mỗi hashtag được **xuống dòng riêng biệt, canh lề trái** ở góc trên bên trái (**Top-Left**, Alignment 7, lề an toàn 50-75px), dùng **cùng phông chữ Script với lời bài hát và in nghiêng (Italic)**, **cỡ chữ nhỏ hơn lời bài hát (~72% cỡ chữ lyric, mặc định `42px` khi lyric `58px`)** để phân cấp thị giác rõ ràng, **màu chữ đồng bộ cùng màu chữ chạy lyric (`&H0000D7FF`) hoặc tự nhận diện màu/độ sáng vùng ảnh nền góc trên bên trái** để căn chỉnh độ đậm viền và độ tương phản phù hợp, độc lập với việc có hay không có chữ ký.
3. **Phông chữ Script & Kích cỡ**:
   - Bắt buộc dùng phông chữ thuộc **nhóm Script** (thư pháp / chữ thảo nghệ thuật như `Dancing Script` trong `tools/fonts/DancingScript-Regular.ttf`) cho các video nhạc tâm trạng, ballad, acoustic.
   - Phông chữ phải hỗ trợ 100% tiếng Việt có dấu (Unicode NFC). Cỡ chữ chuẩn lời bài hát là **`58px`** (luôn lớn hơn rõ rệt so với caption/hashtag `42px`), chữ ban đầu màu trắng sáng và chuyển màu vàng neon từng từ khi ca sĩ hát qua.
4. **Nạp font FFmpeg qua `fontsdir`**:
   - Khi lọc phụ đề qua filter `ass`, luôn thêm `:fontsdir='.../tools/fonts'` để FFmpeg libass nhận diện chính xác font Script nội bộ mà không bị lỗi hiển thị.
5. **Chính sách file nhẹ**:
   - Luôn nén MP3 320kbps cho nhẹ trước khi xử lý, toàn bộ file media lớn chỉ lưu trữ ở local và kiểm soát qua `tools/check_large_files.py`.

