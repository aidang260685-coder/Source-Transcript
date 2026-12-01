# Thiết kế công cụ ký số hàng loạt từng trang PDF

**Dự án:** Ký số chứng từ xuất từ MISA bằng USB Token SAFE-CA (TS24) **Mã tài liệu:** DD-KYSO-001 · **Phiên bản:** 1.0 · **Ngày:** 01/12/2026 **Mã nguồn kèm theo:** `ky_so_tung_trang.py`

## 1. Mục tiêu và phạm vi

### 1.1 Mục tiêu

Tự động hoá việc ký số các chứng từ được xuất từ phần mềm MISA dưới dạng **một file PDF nhiều trang, mỗi trang là một chứng từ (đơn hàng) độc lập**. Mỗi chứng từ phải có **chữ ký số riêng, hợp lệ, tại cùng một vùng ký cố định**, chỉ nhập mã PIN một lần cho cả lô.

### 1.2 Trong phạm vi

- Tách file PDF nhiều trang thành từng file 1 trang.
- Đặt tên file theo số chứng từ (nếu đọc được từ nội dung trang).
- Ký số từng file bằng USB Token SAFE-CA qua chuẩn PKCS#11.
- Ghi log kết quả, chạy lại được (bỏ qua file đã ký).

### 1.2 Ngoài phạm vi

- Gửi email/luồng trình ký nhiều người (dùng ContractSigning/ComSigning của TS24 nếu cần).
- Ký hoá đơn điện tử, tờ khai thuế, hồ sơ BHXH (dùng phần mềm chuyên dụng của TS24 như iXHD, TaxOnline, iBHXH).
- Ký bằng chứng thư số từ xa (cloud/HSM).
- Giao diện đồ hoạ (phiên bản 1.0 là dòng lệnh).

## 2. Bối cảnh và vấn đề

MISA cho phép export nhiều đơn hàng cùng lúc thành **1 file PDF, mỗi page là 1 đơn hàng**. Vì mỗi trang là một chứng từ riêng, cần có:

1. Chữ ký số **riêng cho từng chứng từ** để có thể gửi/lưu/đối chiếu độc lập.
2. Vùng ký **cố định** vì bố cục các trang giống nhau.
3. Khả năng xử lý **hàng trăm đến hàng nghìn trang** mà không phải thao tác thủ công.

Một chữ ký số trong PDF luôn bao phủ toàn bộ file. Do đó không thể giữ nguyên 1 file nhiều trang mà mỗi trang có chữ ký độc lập có giá trị riêng. Cách đúng là **tách thành từng file 1 trang rồi ký từng file**.

## 3. Yêu cầu

### 3.1 Yêu cầu chức năng

| Mã | Yêu cầu |
| --- | --- |
| FR-01 | Nhận 1 file PDF đầu vào (xuất từ MISA), tách thành N file, mỗi file 1 trang. |
| FR-02 | Đặt tên file theo số chứng từ lấy bằng biểu thức chính quy (regex) cấu hình được; nếu không bắt được thì dùng số trang. |
| FR-03 | Ký số mỗi file với cùng vùng ký `x1,y1,x2,y2` (đơn vị point, gốc góc dưới trái). |
| FR-04 | Chỉ nhập PIN một lần; giữ một phiên PKCS#11 cho cả lô. |
| FR-05 | Liệt kê chứng thư/khoá trên token (`--list`) để lấy `cert_label`. |
| FR-06 | Chạy thử giới hạn số trang (`--limit`). |
| FR-07 | Chạy lại không ký trùng: bỏ qua file đã có trong thư mục đầu ra. |
| FR-08 | Một trang lỗi không làm dừng cả lô; ghi lỗi vào log CSV. |
| FR-09 | Chế độ thử không cần token bằng file `.pfx`. |

### 3.2 Yêu cầu phi chức năng

| Mã | Yêu cầu |
| --- | --- |
| NFR-01 | Chạy trên Windows (nơi cài driver token), Python 3.9 trở lên. |
| NFR-02 | Không lưu PIN trong mã nguồn hay log. |
| NFR-03 | File ký dở (lỗi giữa chừng) bị xoá, không để lại file không hợp lệ. |
| NFR-04 | Log đọc được bằng Excel (CSV, UTF-8 có BOM). |

## 4. Kiến trúc và luồng xử lý

```text
  MISA export (1 PDF, N trang)
            │
            ▼
  [1] Tách trang (pypdf)  ──►  pages/0001_PXK001.pdf ... pages/000N_*.pdf
            │   (đặt tên theo regex số chứng từ, đọc text bằng pdfplumber)
            ▼
  [2] Mở phiên token (PKCS#11, nhập PIN 1 lần)
            │
            ▼
  [3] Với mỗi file: tạo ô chữ ký tại vùng cố định ──► ký (pyHanko)
            │                                       signed/0001_PXK001.pdf ...
            ▼
  [4] Ghi log: signed/log_ky_so.csv  (OK / LOI, ghi chú)
```

### 4.1 Công nghệ sử dụng

| Thành phần | Thư viện | Vai trò |
| --- | --- | --- |
| Tách trang | `pypdf` | Mỗi trang thành 1 file PDF |
| Đọc số chứng từ | `pdfplumber` | Trích text từng trang để bắt regex |
| Ký số PDF | `pyHanko` | Tạo chữ ký PAdES/CMS dạng incremental update |
| Giao tiếp token | `pyHanko[pkcs11]` / `python-pkcs11` | Gọi driver `.dll` của token |

### 4.2 Các hàm chính

| Hàm | Mô tả |
| --- | --- |
| `tach_trang()` | Tách file, đặt tên, trả về danh sách `(số trang, đường dẫn)`. |
| `mo_token()` | Mở phiên PKCS#11 bằng `--dll`, PIN và `--token-label`. |
| `liet_ke_chung_thu()` | In ra label chứng thư và khoá riêng trên token. |
| `tao_signer()` | Tạo signer từ token (`PKCS11Signer`) hoặc từ `.pfx` (chế độ thử). |
| `ky_mot_file()` | Thêm ô chữ ký ở trang 1 tại `--box`, ký và ghi file ra. |
| `main()` | Điều phối, vòng lặp ký, ghi log, tổng kết. |

## 5. Thiết kế chi tiết

### 5.1 Vùng ký

- Khai báo bằng `--box x1,y1,x2,y2`, đơn vị **point** (1 point = 1/72 inch), gốc toạ độ ở **góc dưới trái** của trang.
- Trang A4 khoảng 595 × 842 point.
- Ví dụ khung ở góc dưới phải: `380,40,570,120`.
- Vì mỗi file chỉ có 1 trang nên ô chữ ký luôn đặt ở trang đầu (`on_page=0`).

### 5.2 Đặt tên file

- Mặc định: `0001.pdf`, `0002.pdf`...
- Có `--name-regex`: lấy nhóm bắt đầu tiên (hoặc toàn bộ phần khớp), ví dụ `Số[: ]+(\S+)` cho kết quả `0001_PXK001.pdf`.
- Tiền tố số trang luôn được giữ để tên không bao giờ trùng và giữ đúng thứ tự gốc.
- Ký tự không hợp lệ trong tên file được thay bằng `_`, tên tối đa 80 ký tự.

### 5.3 Phiên token và PIN

- PIN nhập qua `getpass` (không hiện trên màn hình) hoặc biến môi trường `TOKEN_PIN` khi chạy tự động.
- Một đối tượng `PKCS11Signer` dùng chung cho cả lô, nên về nguyên tắc chỉ xác thực một lần.
- **Lưu ý:** một số driver token vẫn hỏi lại PIN cho mỗi lần ký do cấu hình thiết bị. Đây là hành vi của driver, không sửa được trong tool.

### 5.4 Khung ký hiển thị

- Nội dung mặc định: `Ky boi: <tên người ký>` và `Ngay ky: <thời gian>`.
- Hiển thị **không dấu** vì font chuẩn của PDF không có glyph tiếng Việt. Nếu cần có dấu, phải nhúng font TrueType (ví dụ Arial) vào khung ký, xem mục 9.

### 5.5 Log

File `signed/log_ky_so.csv`, cột: `thoi_gian`, `trang`, `file`, `ket_qua` (OK/LOI), `ghi_chu` (nội dung lỗi). Chạy lại sẽ ghi nối tiếp (append).

## 6. Giao diện dòng lệnh

| Tham số | Ý nghĩa | Mặc định |
| --- | --- | --- |
| `input` | File PDF xuất từ MISA | bắt buộc |
| `--dll` | Đường dẫn driver PKCS#11 của token | – |
| `--cert-label` | Label chứng thư trên token (xem bằng `--list`) | – |
| `--key-label` | Label khoá riêng, nếu khác chứng thư | – |
| `--token-label` | Tên token, khi cắm nhiều token | – |
| `--box` | Vùng ký `x1,y1,x2,y2` | `380,40,570,120` |
| `--name-regex` | Regex bắt số chứng từ | không dùng |
| `--pages-dir` | Thư mục chứa file đã tách | `pages` |
| `--out` | Thư mục chứa file đã ký | `signed` |
| `--limit` | Chỉ xử lý N trang đầu (chạy thử) | 0 (tất cả) |
| `--reason`, `--location` | Lý do và nơi ký (tuỳ chọn) | trống |
| `--stamp-text` | Nội dung khung ký, dùng `%(signer)s`, `%(ts)s` | xem mục 5.4 |
| `--pfx` | Chế độ thử dùng file `.pfx` thay token | – |
| `--list` | Liệt kê chứng thư trên token rồi thoát | – |

## 7. Xử lý lỗi và chạy lại

| Tình huống | Xử lý |
| --- | --- |
| Không bắt được số chứng từ ở một trang | Cảnh báo, dùng số trang đặt tên, vẫn ký. |
| Ký lỗi ở một trang (token ngắt, driver lỗi) | Xoá file ký dở, ghi `LOI` vào log, tiếp tục trang sau. |
| Chạy lại sau sự cố | Bỏ qua mọi file đã tồn tại ở thư mục `signed`; chỉ ký phần còn thiếu. |
| PIN sai nhiều lần | Token có thể bị khoá. Không tự thử lại PIN; dừng và liên hệ nhà cung cấp. |
| Thiếu `--cert-label` khi dùng token | Dừng và hướng dẫn chạy `--list`. |

## 8. Bảo mật và tuân thủ

1. **Không ghi PIN vào mã nguồn, log hoặc Git.** Dùng nhập tay hoặc biến môi trường tạm thời.
2. Thư mục `pages/` chứa bản chưa ký, `signed/` chứa bản đã ký. Phân quyền truy cập như dữ liệu chứng từ gốc.
3. File đã ký **không được chỉnh sửa hay ghép lại**, vì sẽ làm mất hiệu lực chữ ký.
4. Chữ ký không kèm dấu thời gian của bên thứ ba (TSA). Thời gian ký lấy từ đồng hồ máy tính, nên cần đồng bộ giờ máy.
5. **Cần xác nhận với kế toán/pháp chế** rằng loại chứng từ MISA này được chấp nhận khi ký theo cách này (đặc biệt nếu là chứng từ phải theo quy định riêng như hoá đơn điện tử).

## 9. Giới hạn đã biết và hướng mở rộng

| # | Nội dung | Ghi chú |
| --- | --- | --- |
| 1 | Khung ký không dấu | Mở rộng: nhúng font Arial qua `GlyphAccessorFactory` của pyHanko. |
| 2 | Chưa có dấu thời gian TSA | Mở rộng: thêm `--tsa <url>` (cần URL dịch vụ từ CA). |
| 3 | Chạy tuần tự một luồng | Với số lượng lớn, token thường không hỗ trợ ký song song; giữ tuần tự. |
| 4 | Vùng ký cố định | Nếu bố cục trang thay đổi (khung dài/ngắn), cần ký theo vị trí chữ neo (ví dụ "Người ký"). |
| 5 | Chưa có giao diện | Mở rộng: GUI đơn giản chọn file, kéo vùng ký, bấm Ký. |
| 6 | Chưa kiểm tra chữ ký sau khi ký | Mở rộng: bước xác thực tự động mọi file đầu ra. |

## 10. Kiểm thử

### 10.1 Đã thực hiện

Chạy thử với PDF giả lập 5 trang (mỗi trang 1 phiếu, có dòng `So: PXK00x`) và chứng thư `.pfx` tự tạo:

- Tách đúng 5 file, đặt tên `0001_PXK001.pdf` đến `0005_PXK005.pdf`.
- Mỗi file có **đúng 1 chữ ký**, xác thực **hợp lệ và nguyên vẹn**.
- Dùng `--limit 4` rồi chạy lại không giới hạn: tool bỏ qua 4 file đã ký và chỉ ký thêm trang 5.

### 10.2 Chưa thực hiện (cần làm trên máy có token)

| Mã | Kịch bản | Tiêu chí đạt |
| --- | --- | --- |
| TC-01 | `--list` với token SAFE-CA thật | In ra đúng `cert_label` của doanh nghiệp. |
| TC-02 | Ký thử 3 trang bằng token | Mở bằng Adobe Reader: chữ ký hợp lệ, đúng vị trí. |
| TC-03 | Kiểm tra số lần hỏi PIN | Chỉ nhập 1 lần cho cả lô (nếu driver cho phép). |
| TC-04 | File MISA thật | Regex bắt đúng số chứng từ; vùng ký không đè nội dung. |
| TC-05 | Lô lớn (ví dụ 500 trang) | Hoàn tất, ghi log đủ, không file lỗi. |
| TC-06 | Rút token giữa chừng | Ghi lỗi, chạy lại tiếp tục đúng phần còn thiếu. |

## 11. Điểm cần xác nhận

Thông tin về phần mềm của TS24 (KySo, Konect24, ContractSigning) trong quá trình khảo sát **chưa được xác minh đầy đủ từ tài liệu chính thức**. Cụ thể:

- Tên file driver PKCS#11 của token SAFE-CA.
- Việc phần mềm TS24 có sẵn tính năng ký PDF hàng loạt với vùng ký cố định hay không.
- Hành vi nhớ PIN của driver.

Nên hỏi trực tiếp TS24 (hotline 19006154) trước khi triển khai chính thức. Nếu TS24 cung cấp công cụ ký lô phù hợp, có thể thay thế hoặc chỉ giữ phần tách trang của tool này.

## 12. Hướng dẫn vận hành

### 12.1 Cài đặt

```bash
pip install "pyhanko[pkcs11]" pypdf pdfplumber
```

Cài phần mềm quản lý thiết bị chữ ký số của TS24, tìm file driver bằng lệnh:

```bat
dir %SystemRoot%\System32\*p11*.dll %SystemRoot%\System32\*pkcs*.dll /b
```

### 12.2 Quy trình chạy

1. Cắm token, chạy `--list` để lấy `cert_label`.
2. Xác định vùng ký `--box` và regex `--name-regex` trên một trang MISA mẫu.
3. Chạy thử `--limit 3`, kiểm tra bằng Adobe Reader.
4. Chạy toàn bộ lô (bỏ `--limit`).
5. Mở `log_ky_so.csv`, xử lý các dòng `LOI` (nếu có) rồi chạy lại.

### 12.3 Lệnh mẫu

```bat
python ky_so_tung_trang.py misa.pdf ^
  --dll "<duong_dan_driver_pkcs11>.dll" ^
  --cert-label "<label>" ^
  --box 380,40,570,120 ^
  --name-regex "Số[: ]+(\S+)" ^
  --limit 3
```

### 12.4 Cấu trúc thư mục

```text
project/
├── ky_so_tung_trang.py
├── misa.pdf              # file đầu vào
├── pages/                # file đã tách (chưa ký)
└── signed/               # file đã ký + log_ky_so.csv
```

## 13. Lịch sử thay đổi

| Phiên bản | Ngày | Nội dung |
| --- | --- | --- |
| 1.0 | 01/12/2026 | Bản thiết kế đầu tiên, ứng với mã nguồn `ky_so_tung_trang.py` v1.0. |
