# -*- coding: utf-8 -*-
"""
Công cụ Ký Số Hàng Loạt Từng Trang PDF & Đa File (MISA - SAFE-CA USB Token / PFX)
Dự án: KTT Document & Signature Management
Tính năng:
1. Ký chứng từ MISA: Tách 1 file nhiều trang thành từng file riêng và ký từng file.
2. Ký nhiều trang trong cùng 1 file: Ký nháy / đóng dấu lên tất cả các trang hoặc trang chỉ định.
3. Ký hàng loạt nhiều file: Xử lý danh sách nhiều file PDF cùng lúc.
Tuân thủ:
- Zero Hardcoding Policy: Dùng đường dẫn tương đối / tham số cấu hình.
- Tiêu chuẩn bảo mật: Không lưu mã PIN vào mã nguồn, log hoặc registry.
- Chuẩn ký số PDF PAdES (ETSI EN 319 142) qua pyHanko & PKCS#11.
"""

import os
import sys
import re
import csv
import glob
import shutil
import getpass
import argparse
from contextlib import nullcontext
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Tuple, Dict, Any, Callable, Union

from pypdf import PdfReader, PdfWriter
try:
    import pdfplumber
except ImportError:
    pdfplumber = None

from pyhanko.sign import fields, signers
from pyhanko.sign.fields import SigFieldSpec
from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
from pyhanko.sign.signers.pdf_signer import PdfSignatureMetadata

try:
    from pyhanko.sign.pkcs11 import PKCS11Signer
    import pkcs11
    from pkcs11 import Attribute, ObjectClass
    HAS_PKCS11 = True
except ImportError:
    HAS_PKCS11 = False
    PKCS11Signer = None

BASE_DIR = Path(__file__).resolve().parent.parent


def sanitize_filename(name: str, max_len: int = 80) -> str:
    """Loại bỏ ký tự không hợp lệ trong tên file Windows."""
    clean = re.sub(r'[\\/*?:"<>|]', '_', name.strip())
    clean = re.sub(r'\s+', '_', clean)
    return clean[:max_len]


def tach_trang_pdf(
    input_pdf: Path,
    pages_dir: Path,
    name_regex: Optional[str] = None,
    limit: int = 0,
    progress_callback: Optional[Callable[[int, int, str], None]] = None
) -> List[Tuple[int, Path, str]]:
    """
    Tách file PDF nhiều trang thành từng file 1 trang độc lập.
    Đọc text từng trang để bắt số chứng từ theo regex.
    Trả về danh sách: (stt_trang, duong_dan_file_tach, so_chung_tu)
    """
    pages_dir.mkdir(parents=True, exist_ok=True)
    reader = PdfReader(str(input_pdf))
    total_pages = len(reader.pages)
    process_count = min(limit, total_pages) if limit > 0 else total_pages

    extracted_files: List[Tuple[int, Path, str]] = []

    # Mở reader và trích xuất text
    with (pdfplumber.open(str(input_pdf)) if pdfplumber else nullcontext()) as plumber_pdf:
        for idx in range(process_count):
            page_num = idx + 1
            doc_no = ""
            page_obj = reader.pages[idx]

            # 1. Trích xuất text để tìm số chứng từ (thử pypdf trước, fallback sang pdfplumber)
            try:
                page_text = page_obj.extract_text() or ""
                if not page_text and plumber_pdf:
                    page_text = plumber_pdf.pages[idx].extract_text() or ""

                if name_regex and page_text:
                    match = re.search(name_regex, page_text, re.MULTILINE | re.IGNORECASE)
                    if match:
                        doc_no = match.group(1) if match.groups() else match.group(0)
                        doc_no = sanitize_filename(doc_no)
            except Exception:
                doc_no = ""

            # 2. Đặt tên file
            if doc_no:
                filename = f"{page_num:04d}_{doc_no}.pdf"
            else:
                filename = f"{page_num:04d}.pdf"

            out_filepath = pages_dir / filename

            # 3. Ghi trang ra file 1 trang độc lập
            writer = PdfWriter()
            writer.add_page(page_obj)
            with open(out_filepath, "wb") as f_out:
                writer.write(f_out)

            extracted_files.append((page_num, out_filepath, doc_no))

            if progress_callback:
                progress_callback(page_num, process_count, f"Đã tách trang {page_num}/{process_count}: {filename}")

    return extracted_files


# Tiền tố các thư viện hệ thống Windows / MSVC Runtime không bao giờ là driver PKCS#11
_NON_PKCS11_DLL_PREFIXES = (
    "msvcp", "msvcr", "vcruntime", "ucrt", "api-ms-", "ext-ms-",
    "mfc", "concrt", "vcomp", "dbghelp", "crypt32", "bcrypt", "ncrypt",
    "winhttp", "wininet", "ole", "shell", "user32", "kernel", "ntdll",
    "d3d", "dxgi", "opengl", "vulkan", "libcrypto", "libssl", "python",
)


def _la_driver_pkcs11_hop_le(dll_path: Path) -> bool:
    """
    Kiểm tra an toàn một file .dll có thực sự là driver PKCS#11 (Cryptoki) hay không:
    1. Loại trừ các thư viện runtime hệ thống Windows (như msvcp110.dll).
    2. Xác minh tệp có xuất hàm chuẩn Cryptoki 'C_GetFunctionList' (đọc nhị phân, không LoadLibrary).
    """
    if not dll_path.is_file():
        return False

    name_lower = dll_path.name.lower()
    if any(name_lower.startswith(prefix) for prefix in _NON_PKCS11_DLL_PREFIXES):
        return False

    try:
        # Mọi thư viện PKCS#11 chuẩn (SAFE-CA, TS24, VNPT, Viettel, ePass...) đều export C_GetFunctionList
        with open(dll_path, "rb") as f:
            data = f.read()
        return b"C_GetFunctionList" in data
    except OSError:
        return False


def tim_driver_pkcs11_windows() -> List[str]:
    """Tự động tìm kiếm các file driver PKCS#11 thực sự trên Windows (SAFE-CA, TS24, VNPT, Viettel...)."""
    sys_root = Path(os.environ.get("SystemRoot", "C:" + os.sep + "Windows"))
    prog_files = Path(os.environ.get("ProgramFiles", "C:" + os.sep + "Program Files"))
    prog_files_x86 = Path(os.environ.get("ProgramFiles(x86)", "C:" + os.sep + "Program Files (x86)"))

    # Sắp xếp ưu tiên từ SAFE-CA / TS24 trước, sau đó tới các driver PKCS#11 phổ biến khác
    potential_patterns = [
        str(sys_root / "System32" / "*safeca*.dll"),
        str(sys_root / "System32" / "*ts24*.dll"),
        str(prog_files / "SAFE-CA" / "**" / "*.dll"),
        str(prog_files_x86 / "SAFE-CA" / "**" / "*.dll"),
        str(prog_files / "TS24" / "**" / "*.dll"),
        str(prog_files_x86 / "TS24" / "**" / "*.dll"),
        str(sys_root / "System32" / "*pkcs11*.dll"),
        str(sys_root / "System32" / "*p11*.dll"),
        str(sys_root / "System32" / "eps2003csp11*.dll"),
        str(sys_root / "System32" / "eTPKCS11.dll"),
        str(sys_root / "System32" / "wdpkcs*.dll"),
        str(sys_root / "System32" / "*vnpt*p11*.dll"),
        str(sys_root / "System32" / "*viettel*p11*.dll"),
        str(sys_root / "SysWOW64" / "*safeca*.dll"),
        str(sys_root / "SysWOW64" / "*pkcs11*.dll"),
        str(sys_root / "SysWOW64" / "*p11*.dll"),
    ]
    found_dlls: List[str] = []
    seen_lower = set()
    for pat in potential_patterns:
        is_recursive = "**" in pat
        for f in glob.glob(pat, recursive=is_recursive):
            p = Path(f)
            key = str(p.resolve()).lower()
            if key in seen_lower:
                continue
            if _la_driver_pkcs11_hop_le(p):
                seen_lower.add(key)
                found_dlls.append(str(p))
    return found_dlls


def thu_thap_file_pdf_tu_thu_muc(
    folder_path: Path,
    recursive: bool = False,
    exclude_dirs: Optional[List[Path]] = None
) -> List[Path]:
    """
    Quét và thu thập toàn bộ tệp PDF hợp lệ trong một thư mục (có hỗ trợ quét thư mục con).
    Tự động bỏ qua file tạm (*.tmp.pdf) và các thư mục đầu ra bị loại trừ.
    """
    root = Path(folder_path)
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Thư mục không tồn tại hoặc không hợp lệ: {root}")

    excluded_resolved = set()
    for ex in (exclude_dirs or []):
        try:
            excluded_resolved.add(Path(ex).resolve())
        except OSError:
            pass

    iterator = root.rglob("*") if recursive else root.iterdir()
    pdf_files: List[Path] = []

    for item in iterator:
        if not item.is_file():
            continue
        name_lower = item.name.lower()
        if not name_lower.endswith(".pdf") or name_lower.endswith(".tmp.pdf"):
            continue

        try:
            resolved_item = item.resolve()
        except OSError:
            continue

        # Bỏ qua file nằm trong thư mục loại trừ (ví dụ thư mục output/signed)
        if any(
            resolved_item == ex_dir or ex_dir in resolved_item.parents
            for ex_dir in excluded_resolved
        ):
            continue

        pdf_files.append(item)

    pdf_files.sort(key=lambda p: str(p.relative_to(root)).lower())
    return pdf_files


def liet_ke_chung_thu(dll_path: str, pin: str, token_label: Optional[str] = None) -> List[Dict[str, Any]]:
    """Liệt kê các chứng thư và khoá trên USB Token qua PKCS#11."""
    if not HAS_PKCS11:
        raise RuntimeError("Thư viện PKCS#11 chưa được cài đặt. Cần cài đặt pyhanko[pkcs11].")

    lib = pkcs11.lib(dll_path)
    tokens = lib.get_tokens(token_label=token_label) if token_label else lib.get_tokens()
    
    cert_list = []
    for tok in tokens:
        try:
            with tok.open(user_pin=pin) as session:
                certs = session.get_objects({Attribute.CLASS: ObjectClass.CERTIFICATE})
                for c in certs:
                    lbl = c[Attribute.LABEL] if Attribute.LABEL in c else "Không có nhãn"
                    cert_list.append({
                        "token_label": tok.label.strip(),
                        "cert_label": lbl.strip() if isinstance(lbl, str) else str(lbl),
                        "id": c[Attribute.ID].hex() if Attribute.ID in c else ""
                    })
        except Exception as e:
            cert_list.append({
                "token_label": tok.label.strip() if hasattr(tok, 'label') else "Unknown",
                "cert_label": f"Lỗi đọc token: {str(e)}",
                "id": ""
            })
    return cert_list


def tao_signer_pfx(pfx_path: str, pfx_pass: str) -> signers.SimpleSigner:
    """Tạo signer từ file .pfx (Dùng cho môi trường thử nghiệm)."""
    return signers.SimpleSigner.load_pkcs12(
        pfx_file=pfx_path,
        passphrase=pfx_pass.encode('utf-8') if pfx_pass else None
    )


def tao_signer_pkcs11(
    dll_path: str,
    pin: str,
    cert_label: str,
    key_label: Optional[str] = None,
    token_label: Optional[str] = None
) -> PKCS11Signer:
    """Tạo PKCS11Signer từ USB Token."""
    if not HAS_PKCS11 or PKCS11Signer is None:
        raise RuntimeError("pyhanko[pkcs11] chưa khả dụng trên hệ thống.")

    lib = pkcs11.lib(dll_path)
    tokens = list(lib.get_tokens(token_label=token_label) if token_label else lib.get_tokens())
    if not tokens:
        raise RuntimeError(f"Không tìm thấy thiết bị Token phù hợp (label: {token_label or 'Mặc định'}).")

    token = tokens[0]
    session = token.open(user_pin=pin)

    signer = PKCS11Signer(
        pkcs11_session=session,
        cert_label=cert_label,
        key_label=key_label or cert_label
    )
    return signer


def parse_box_coordinates(box_str: str) -> Tuple[int, int, int, int]:
    """Phân tích chuỗi toạ độ 'x1,y1,x2,y2' thành tuple số nguyên hợp lệ."""
    parts = [int(round(float(p.strip()))) for p in box_str.split(",")]
    if len(parts) != 4:
        raise ValueError("Toạ độ vùng ký phải có dạng: x1,y1,x2,y2")
    x1, y1, x2, y2 = parts
    if x1 > x2:
        x1, x2 = x2, x1
    if y1 > y2:
        y1, y2 = y2, y1
    if x1 == x2 or y1 == y2:
        raise ValueError("Kích thước vùng ký phải lớn hơn 0.")
    return x1, y1, x2, y2


def chuyen_doi_box_theo_trang(
    input_file: Path,
    page_index: int,
    box_view: Tuple[int, int, int, int]
) -> Tuple[float, float, float, float]:
    """
    Chuyển đổi toạ độ vùng ký từ hệ toạ độ hiển thị (Visual: gốc dưới-trái trên trang đã áp CropBox & Rotate)
    sang hệ toạ độ PDF gốc (Raw User Space của pyHanko).
    Hỗ trợ đầy đủ khổ lớn (A3, A2, A1, A0), trang xoay 90°/180°/270° và CropBox/MediaBox lệch gốc (0, 0).
    """
    reader = PdfReader(str(input_file))
    if page_index < 0 or page_index >= len(reader.pages):
        return tuple(float(v) for v in box_view)

    page = reader.pages[page_index]
    crop = page.cropbox if page.cropbox is not None else page.mediabox
    llx = float(crop.left)
    lly = float(crop.bottom)
    urx = float(crop.right)
    ury = float(crop.top)
    raw_w = max(1.0, urx - llx)
    raw_h = max(1.0, ury - lly)

    rotation = int(page.get("/Rotate", 0) or 0) % 360
    if rotation in (90, 270):
        view_w, view_h = raw_h, raw_w
    else:
        view_w, view_h = raw_w, raw_h

    vx1, vy1, vx2, vy2 = (float(v) for v in box_view)
    if vx1 > vx2:
        vx1, vx2 = vx2, vx1
    if vy1 > vy2:
        vy1, vy2 = vy2, vy1

    # Kẹp (clamp) an toàn vào bên trong khổ trang thực tế (tránh rớt ngoài trang khi ký trộn A2 & A4)
    bw = min(max(10.0, vx2 - vx1), view_w)
    bh = min(max(10.0, vy2 - vy1), view_h)
    vx1 = max(0.0, min(vx1, view_w - bw))
    vy1 = max(0.0, min(vy1, view_h - bh))
    vx2 = vx1 + bw
    vy2 = vy1 + bh

    def map_point(vx: float, vy: float) -> Tuple[float, float]:
        if rotation == 90:
            return (urx - vy, lly + vx)
        if rotation == 180:
            return (urx - vx, ury - vy)
        if rotation == 270:
            return (llx + vy, ury - vx)
        return (llx + vx, lly + vy)

    p1 = map_point(vx1, vy1)
    p2 = map_point(vx2, vy2)
    rx1, rx2 = min(p1[0], p2[0]), max(p1[0], p2[0])
    ry1, ry2 = min(p1[1], p2[1]), max(p1[1], p2[1])
    return (round(rx1, 2), round(ry1, 2), round(rx2, 2), round(ry2, 2))


def ky_mot_file(
    input_file: Path,
    output_file: Path,
    signer: Any,
    box: Tuple[int, int, int, int],
    page_index: int = 0,
    field_prefix: str = "Signature_KTT",
    reason: Optional[str] = None,
    location: Optional[str] = None
) -> None:
    """
    Ký số 1 trang chỉ định (mặc định page 0) trong file PDF bằng incremental update.
    Tự động chuẩn hóa toạ độ vùng ký cho trang khổ lớn (A3, A2, A1, A0), trang xoay 90°/180°/270° và CropBox lệch gốc.
    """
    output_file.parent.mkdir(parents=True, exist_ok=True)
    temp_out = output_file.with_suffix(".tmp.pdf")
    raw_box = chuyen_doi_box_theo_trang(input_file, page_index, box)
    try:
        with open(input_file, "rb") as inf:
            w = IncrementalPdfFileWriter(inf, strict=False)

            x1, y1, x2, y2 = raw_box
            field_name = f"{field_prefix}_P{page_index + 1}"
            sig_field_spec = SigFieldSpec(
                sig_field_name=field_name,
                on_page=page_index,
                box=(x1, y1, x2, y2)
            )

            meta = PdfSignatureMetadata(
                field_name=field_name,
                reason=reason or "Xác nhận chứng từ",
                location=location or "Công ty TNHH Kiên Thành Tín"
            )

            with open(temp_out, "wb") as outf:
                signers.sign_pdf(
                    pdf_out=w,
                    signature_meta=meta,
                    signer=signer,
                    new_field_spec=sig_field_spec,
                    output=outf
                )

        if temp_out.exists():
            if output_file.exists():
                output_file.unlink()
            temp_out.rename(output_file)

    except Exception as exc:
        if temp_out.exists():
            try:
                temp_out.unlink()
            except OSError:
                pass
        raise exc


def ky_file_nhieu_trang(
    input_file: Path,
    output_file: Path,
    signer: Any,
    box: Tuple[int, int, int, int],
    pages_target: Union[str, List[int]] = "all",
    reason: Optional[str] = None,
    location: Optional[str] = None
) -> int:
    """
    Ký số lên NHIỀU TRANG TRONG CÙNG 1 FILE PDF mà không tách file:
    - pages_target="all": Ký toàn bộ từng trang trong file (ký nháy / đóng dấu tất cả các trang).
    - pages_target="last": Chỉ ký trang cuối cùng.
    - pages_target="first": Chỉ ký trang đầu tiên.
    - pages_target=[0, 2, ...]: Ký các trang cụ thể theo danh sách index (0-based).
    Trả về số lượng trang đã được ký trong file.
    """
    reader = PdfReader(str(input_file))
    total_pages = len(reader.pages)

    if pages_target == "all":
        pages_to_sign = list(range(total_pages))
    elif pages_target == "last":
        pages_to_sign = [total_pages - 1]
    elif pages_target == "first":
        pages_to_sign = [0]
    elif isinstance(pages_target, list):
        pages_to_sign = [p for p in pages_target if 0 <= p < total_pages]
    else:
        pages_to_sign = [total_pages - 1]

    if not pages_to_sign:
        pages_to_sign = [0]

    # Thực hiện ký liên tiếp từng trang qua incremental updates
    output_file.parent.mkdir(parents=True, exist_ok=True)
    cur_input = input_file
    temp_step_files: List[Path] = []

    try:
        for idx, page_idx in enumerate(pages_to_sign):
            step_out = output_file.parent / f"{output_file.stem}_step_{idx}.tmp.pdf"
            temp_step_files.append(step_out)

            ky_mot_file(
                input_file=cur_input,
                output_file=step_out,
                signer=signer,
                box=box,
                page_index=page_idx,
                field_prefix=f"Sig_Page",
                reason=reason,
                location=location
            )
            cur_input = step_out

        # File cuối cùng thành output chính thức
        if temp_step_files:
            final_tmp = temp_step_files[-1]
            if output_file.exists():
                output_file.unlink()
            final_tmp.rename(output_file)
            temp_step_files.pop()

    finally:
        # Dọn dẹp các file trung gian
        for tmp_f in temp_step_files:
            if tmp_f.exists():
                try:
                    tmp_f.unlink()
                except OSError:
                    pass

    return len(pages_to_sign)


def ky_danh_sach_nhieu_file(
    file_paths: List[Path],
    out_dir: Path,
    signer: Any,
    box: Tuple[int, int, int, int],
    pages_target: str = "last",
    reason: Optional[str] = None,
    location: Optional[str] = None,
    progress_callback: Optional[Callable[[int, int, str, str], None]] = None,
    base_input_dir: Optional[Path] = None,
    preserve_structure: bool = True
) -> Dict[str, Any]:
    """
    Ký hàng loạt NHIỀU FILE PDF khác nhau (hoặc toàn bộ file PDF từ 1 thư mục):
    - Mỗi file được ký tại pages_target ("all" / "last" / "first").
    - Nếu truyền base_input_dir & preserve_structure=True: giữ nguyên cấu trúc thư mục con trong out_dir.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    log_csv_path = out_dir / "log_ky_so.csv"
    file_exists = log_csv_path.exists()

    resolved_base = base_input_dir.resolve() if base_input_dir else None

    total_files = len(file_paths)
    success_count = 0
    fail_count = 0
    skipped_count = 0

    with open(log_csv_path, "a", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.writer(csv_file)
        if not file_exists:
            writer.writerow(["thoi_gian", "stt", "file", "so_trang_ky", "ket_qua", "ghi_chu"])

        for idx, pdf_file in enumerate(file_paths):
            stt = idx + 1
            rel_path: Optional[Path] = None
            if resolved_base and preserve_structure:
                try:
                    rel_path = pdf_file.resolve().relative_to(resolved_base)
                except ValueError:
                    rel_path = None

            display_name = str(rel_path).replace("\\", "/") if rel_path else pdf_file.name
            signed_filepath = (out_dir / rel_path) if rel_path else (out_dir / pdf_file.name)

            # Bảo vệ file gốc nếu thư mục xuất trùng thư mục đầu vào
            try:
                if signed_filepath.resolve() == pdf_file.resolve():
                    signed_filepath = signed_filepath.with_name(f"{signed_filepath.stem}_signed.pdf")
            except OSError:
                pass

            signed_filepath.parent.mkdir(parents=True, exist_ok=True)
            timestamp_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            # Bỏ qua nếu file đã ký sẵn
            if signed_filepath.exists():
                skipped_count += 1
                if progress_callback:
                    progress_callback(stt, total_files, display_name, "SKIPPED")
                writer.writerow([timestamp_str, stt, display_name, "-", "SKIPPED", "File đã tồn tại"])
                csv_file.flush()
                continue

            try:
                signed_pages_count = ky_file_nhieu_trang(
                    input_file=pdf_file,
                    output_file=signed_filepath,
                    signer=signer,
                    box=box,
                    pages_target=pages_target,
                    reason=reason,
                    location=location
                )
                success_count += 1
                if progress_callback:
                    progress_callback(stt, total_files, display_name, f"OK ({signed_pages_count} trang)")
                writer.writerow([timestamp_str, stt, display_name, signed_pages_count, "OK", f"Ký {signed_pages_count} trang"])
            except Exception as e:
                fail_count += 1
                err_msg = str(e)
                if progress_callback:
                    progress_callback(stt, total_files, display_name, f"ERROR: {err_msg}")
                writer.writerow([timestamp_str, stt, display_name, 0, "LOI", err_msg])

            csv_file.flush()

    return {
        "total": total_files,
        "success": success_count,
        "failed": fail_count,
        "skipped": skipped_count,
        "log_path": str(log_csv_path),
        "output_dir": str(out_dir)
    }


def thuc_hien_ky_hang_loat(
    input_pdf: Path,
    out_dir: Path,
    pages_dir: Path,
    signer: Any,
    box: Tuple[int, int, int, int],
    name_regex: Optional[str] = None,
    limit: int = 0,
    reason: Optional[str] = None,
    location: Optional[str] = None,
    progress_callback: Optional[Callable[[int, int, str, str], None]] = None
) -> Dict[str, Any]:
    """
    Quy trình MISA:
    1. Tách trang PDF thành các file đơn lẻ.
    2. Bắt số chứng từ để đặt tên file.
    3. Ký từng file theo vùng box.
    4. Ghi log CSV (UTF-8-BOM).
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    pages_dir.mkdir(parents=True, exist_ok=True)

    log_csv_path = out_dir / "log_ky_so.csv"
    file_exists = log_csv_path.exists()

    extracted = tach_trang_pdf(input_pdf, pages_dir, name_regex=name_regex, limit=limit)
    total_files = len(extracted)

    success_count = 0
    fail_count = 0
    skipped_count = 0

    with open(log_csv_path, "a", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.writer(csv_file)
        if not file_exists:
            writer.writerow(["thoi_gian", "trang", "file", "so_chung_tu", "ket_qua", "ghi_chu"])

        for page_num, page_path, doc_no in extracted:
            signed_filename = page_path.name
            signed_filepath = out_dir / signed_filename
            timestamp_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            if signed_filepath.exists():
                skipped_count += 1
                if progress_callback:
                    progress_callback(page_num, total_files, signed_filename, "SKIPPED")
                writer.writerow([timestamp_str, page_num, signed_filename, doc_no, "SKIPPED", "File đã tồn tại"])
                csv_file.flush()
                continue

            try:
                ky_mot_file(
                    input_file=page_path,
                    output_file=signed_filepath,
                    signer=signer,
                    box=box,
                    reason=reason,
                    location=location
                )
                success_count += 1
                if progress_callback:
                    progress_callback(page_num, total_files, signed_filename, "OK")
                writer.writerow([timestamp_str, page_num, signed_filename, doc_no, "OK", "Ký số thành công"])
            except Exception as e:
                fail_count += 1
                note = str(e)
                if progress_callback:
                    progress_callback(page_num, total_files, signed_filename, f"ERROR: {note}")
                writer.writerow([timestamp_str, page_num, signed_filename, doc_no, "LOI", note])

            csv_file.flush()

    return {
        "total": total_files,
        "success": success_count,
        "failed": fail_count,
        "skipped": skipped_count,
        "log_path": str(log_csv_path),
        "output_dir": str(out_dir)
    }


def main():
    """Giao diện dòng lệnh (CLI)."""
    parser = argparse.ArgumentParser(description="Ký số hàng loạt PDF & từng trang bằng USB Token SAFE-CA / PFX.")
    parser.add_argument("input", nargs="*", help="File PDF, danh sách file PDF, hoặc thư mục chứa các file PDF đầu vào")
    parser.add_argument("--mode", choices=["split_misa", "multi_pages", "batch_files"], default="split_misa",
                        help="Chế độ ký: split_misa (tách từng trang theo số chứng từ - file xuất từ MISA), multi_pages (ký mọi trang trong 1 file), batch_files (ký nhiều file / thư mục)")
    parser.add_argument("-r", "--recursive", action="store_true",
                        help="Quét đệ quy các thư mục con khi đầu vào là thư mục")
    parser.add_argument("--pages-target", choices=["all", "last", "first"], default="all",
                        help="Trang cần ký khi dùng multi_pages / batch_files (all = mọi trang, last = trang cuối)")
    parser.add_argument("--dll", help="Đường dẫn driver PKCS#11 (.dll) của token SAFE-CA")
    parser.add_argument("--cert-label", help="Nhãn chứng thư số trên token")
    parser.add_argument("--key-label", help="Nhãn khoá riêng trên token")
    parser.add_argument("--token-label", help="Nhãn của token")
    parser.add_argument("--pin", help="Mã PIN của token")
    parser.add_argument("--box", default="380,40,570,120", help="Toạ độ vùng ký: x1,y1,x2,y2")
    parser.add_argument("--name-regex", default=r"Số[: ]+(\S+)", help="Regex bắt số chứng từ")
    parser.add_argument("--pages-dir", default="pages", help="Thư mục chứa file đã tách")
    parser.add_argument("--out", default="signed", help="Thư mục chứa file đã ký")
    parser.add_argument("--limit", type=int, default=0, help="Giới hạn số trang xử lý")
    parser.add_argument("--reason", default="Xác nhận chứng từ kế toán", help="Lý do ký")
    parser.add_argument("--location", default="Công ty TNHH Kiên Thành Tín", help="Địa điểm ký")
    parser.add_argument("--pfx", help="File .pfx cho chế độ kiểm thử không cần USB token")
    parser.add_argument("--pfx-pass", default="", help="Mật khẩu file .pfx")
    parser.add_argument("--list", action="store_true", help="Liệt kê chứng thư trên token rồi thoát")

    args = parser.parse_args()

    # Tìm driver tự động nếu chưa có
    if not args.dll and not args.pfx:
        dlls = tim_driver_pkcs11_windows()
        if dlls:
            args.dll = dlls[0]

    if args.list:
        if not args.dll:
            print("[!] Lỗi: Cần chỉ định --dll để kết nối tới token.")
            sys.exit(1)
        pin = args.pin or os.getenv("TOKEN_PIN") or getpass.getpass("Nhập mã PIN Token: ")
        try:
            certs = liet_ke_chung_thu(args.dll, pin, args.token_label)
            print("\n=== DANH SÁCH CHỨNG THƯ TRÊN TOKEN ===")
            for c in certs:
                print(f"- Token: {c['token_label']} | Cert: {c['cert_label']} | ID: {c['id']}")
            print("======================================\n")
        except Exception as e:
            print(f"[!] Lỗi khi đọc token: {e}")
            sys.exit(1)
        sys.exit(0)

    if not args.input:
        parser.print_help()
        sys.exit(1)

    box = parse_box_coordinates(args.box)

    # Khởi tạo Signer
    if args.pfx:
        print(f"[*] Chế độ thử nghiệm: Dùng file .pfx: {args.pfx}")
        signer = tao_signer_pfx(args.pfx, args.pfx_pass)
    else:
        if not args.dll or not args.cert_label:
            print("[!] Cần chỉ định --dll và --cert-label khi dùng USB Token.")
            sys.exit(1)
        pin = args.pin or os.getenv("TOKEN_PIN") or getpass.getpass("Nhập mã PIN Token: ")
        signer = tao_signer_pkcs11(dll_path=args.dll, pin=pin, cert_label=args.cert_label)

    out_dir = Path(args.out)

    def print_progress(cur, total, name, status):
        print(f"[{cur}/{total}] {name} -> {status}")

    raw_inputs = [Path(p) for p in args.input]
    input_paths: List[Path] = []
    base_input_dir: Optional[Path] = None

    for p in raw_inputs:
        if p.is_dir():
            if base_input_dir is None and len(raw_inputs) == 1:
                base_input_dir = p
            found_pdfs = thu_thap_file_pdf_tu_thu_muc(
                folder_path=p,
                recursive=args.recursive,
                exclude_dirs=[out_dir]
            )
            input_paths.extend(found_pdfs)
        else:
            input_paths.append(p)

    if not input_paths:
        print("[!] Không tìm thấy tệp PDF nào trong đường dẫn/thư mục đầu vào.")
        sys.exit(1)

    effective_mode = args.mode
    if base_input_dir is not None and effective_mode == "split_misa":
        effective_mode = "batch_files"

    if effective_mode == "batch_files":
        print(f"[*] Bắt đầu ký hàng loạt {len(input_paths)} files...")
        stats = ky_danh_sach_nhieu_file(
            file_paths=input_paths,
            out_dir=out_dir,
            signer=signer,
            box=box,
            pages_target=args.pages_target,
            reason=args.reason,
            location=args.location,
            progress_callback=print_progress,
            base_input_dir=base_input_dir
        )
    elif effective_mode == "multi_pages":
        target_file = input_paths[0]
        out_file = out_dir / target_file.name
        out_dir.mkdir(parents=True, exist_ok=True)
        print(f"[*] Đang ký trên mọi trang của file: {target_file}...")
        cnt = ky_file_nhieu_trang(
            input_file=target_file,
            output_file=out_file,
            signer=signer,
            box=box,
            pages_target=args.pages_target,
            reason=args.reason,
            location=args.location
        )
        print(f"[✓] Đã ký thành công {cnt} trang vào file: {out_file}")
        sys.exit(0)
    else:
        # Mặc định: Tách trang chứng từ MISA
        target_file = input_paths[0]
        pages_dir = Path(args.pages_dir)
        print(f"[*] Chế độ MISA: Tách trang và ký từng chứng từ từ file: {target_file}")
        stats = thuc_hien_ky_hang_loat(
            input_pdf=target_file,
            out_dir=out_dir,
            pages_dir=pages_dir,
            signer=signer,
            box=box,
            name_regex=args.name_regex,
            limit=args.limit,
            reason=args.reason,
            location=args.location,
            progress_callback=print_progress
        )

    print("\n=== KẾT QUẢ KÝ LÔ ===")
    print(f"- Tổng số mục: {stats['total']}")
    print(f"- Thành công: {stats['success']}")
    print(f"- Bỏ qua: {stats['skipped']}")
    print(f"- Lỗi: {stats['failed']}")
    print(f"- Thư mục kết quả: {stats['output_dir']}")
    print(f"- Nhật ký: {stats['log_path']}")
    print("=====================\n")


if __name__ == "__main__":
    main()
