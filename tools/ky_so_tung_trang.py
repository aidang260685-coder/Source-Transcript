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
import ssl
import csv
import glob
import shutil
import struct
import getpass
import argparse
import tempfile
import unicodedata
from contextlib import nullcontext
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional, List, Tuple, Dict, Any, Callable, Union

try:
    from asn1crypto import x509 as asn1_x509
except ImportError:
    asn1_x509 = None

try:
    from cryptography import x509 as crypto_x509
except ImportError:
    crypto_x509 = None

try:
    import fitz  # PyMuPDF - dùng tạo khung chữ ký vector tiếng Việt Unicode sắc nét
except ImportError:
    fitz = None

from pypdf import PdfReader, PdfWriter
try:
    import pdfplumber
except ImportError:
    pdfplumber = None

from pyhanko.sign import fields, signers
from pyhanko.sign.fields import SigFieldSpec
from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
from pyhanko.pdf_utils import layout as pyhanko_layout
from pyhanko.sign.signers.pdf_signer import PdfSignatureMetadata
from pyhanko.stamp import StaticStampStyle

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


def parse_page_selection(spec: Union[str, List[int]], total_pages: int) -> List[int]:
    """
    Phân tích chuỗi hoặc danh sách chọn trang sang danh sách chỉ số 0-based đã sắp xếp, không trùng lặp.
    Hỗ trợ linh hoạt:
    - "all" / "" -> tất cả các trang [0..total_pages-1]
    - "first" -> [0], "last" -> [total_pages-1]
    - Số trang rời rạc (1-based): "1, 10" hoặc "2; 5"
    - Khoảng trang (1-based): "1-2", "1-3, 8-10", "8-" (từ trang 8 đến hết), "-3" (từ trang 1 đến 3)
    - Danh sách index 0-based (List[int]): [0, 2]
    """
    if total_pages <= 0:
        raise ValueError("File PDF không có trang nào.")

    if isinstance(spec, list):
        valid = sorted({int(p) for p in spec if 0 <= int(p) < total_pages})
        if not valid:
            raise ValueError(f"Danh sách trang không hợp lệ (file có {total_pages} trang).")
        return valid

    raw = (str(spec) if spec is not None else "").strip().lower()
    if not raw or raw == "all":
        return list(range(total_pages))
    if raw == "first":
        return [0]
    if raw == "last":
        return [total_pages - 1]

    # Chuẩn hoá dấu gạch ngang Unicode (–, —) và dấu chấm phẩy (;)
    normalized = raw.replace("–", "-").replace("—", "-").replace(";", ",")
    selected_indices = set()

    for part in normalized.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            bounds = token.split("-", 1)
            start_s = bounds[0].strip()
            end_s = bounds[1].strip()
            if not start_s and not end_s:
                raise ValueError(f"Khoảng trang không hợp lệ: '{token}'. Ví dụ đúng: 1-2 hoặc 1, 10.")
            try:
                start_p = int(start_s) if start_s else 1
                end_p = total_pages if (not end_s or end_s in ("last", "cuoi", "cuối")) else int(end_s)
            except ValueError:
                raise ValueError(f"Khoảng trang không hợp lệ: '{token}'. Vui lòng chỉ nhập số (VD: 1-2 hoặc 1, 10).")
            if start_p < 1 or end_p < 1:
                raise ValueError(f"Số trang phải lớn hơn hoặc bằng 1 (lỗi tại '{token}').")
            if start_p > end_p:
                start_p, end_p = end_p, start_p
            if start_p > total_pages:
                raise ValueError(f"Trang {start_p} vượt quá tổng số trang của file ({total_pages} trang).")
            clamped_end = min(end_p, total_pages)
            for p in range(start_p, clamped_end + 1):
                selected_indices.add(p - 1)
        else:
            if token in ("last", "cuoi", "cuối"):
                selected_indices.add(total_pages - 1)
                continue
            if token in ("first", "dau", "đầu"):
                selected_indices.add(0)
                continue
            try:
                p_num = int(token)
            except ValueError:
                raise ValueError(f"Số trang không hợp lệ: '{token}'. Ví dụ đúng: 1, 10 hoặc 1-2.")
            if p_num < 1 or p_num > total_pages:
                raise ValueError(f"Trang {p_num} không tồn tại (file có {total_pages} trang).")
            selected_indices.add(p_num - 1)

    if not selected_indices:
        raise ValueError("Chưa có số trang hợp lệ nào được chọn. Ví dụ đúng: 1, 10 hoặc 1-2.")
    return sorted(selected_indices)


def tach_trang_pdf(
    input_pdf: Path,
    pages_dir: Path,
    name_regex: Optional[str] = None,
    limit: int = 0,
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
    selected_pages: Optional[Union[str, List[int]]] = None
) -> List[Tuple[int, Path, str]]:
    """
    Tách file PDF nhiều trang thành từng file 1 trang độc lập.
    Đọc text từng trang để bắt số chứng từ theo regex.
    Hỗ trợ selected_pages (VD: "1, 10" hoặc "1-2") để chỉ tách các trang chỉ định.
    Trả về danh sách: (stt_trang, duong_dan_file_tach, so_chung_tu)
    """
    pages_dir.mkdir(parents=True, exist_ok=True)
    reader = PdfReader(str(input_pdf))
    total_pages = len(reader.pages)

    if selected_pages is not None and str(selected_pages).strip():
        target_indices = parse_page_selection(selected_pages, total_pages)
        if limit > 0:
            target_indices = target_indices[:limit]
    else:
        process_count = min(limit, total_pages) if limit > 0 else total_pages
        target_indices = list(range(process_count))

    total_selected = len(target_indices)
    extracted_files: List[Tuple[int, Path, str]] = []

    # Mở reader và trích xuất text
    with (pdfplumber.open(str(input_pdf)) if pdfplumber else nullcontext()) as plumber_pdf:
        for step_idx, idx in enumerate(target_indices, 1):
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
                progress_callback(step_idx, total_selected, f"Đã tách trang {page_num} ({step_idx}/{total_selected}): {filename}")

    return extracted_files


# Tiền tố các thư viện hệ thống Windows / MSVC Runtime không bao giờ là driver PKCS#11
_NON_PKCS11_DLL_PREFIXES = (
    "msvcp", "msvcr", "vcruntime", "ucrt", "api-ms-", "ext-ms-",
    "mfc", "concrt", "vcomp", "dbghelp", "crypt32", "bcrypt", "ncrypt",
    "winhttp", "wininet", "ole", "shell", "user32", "kernel", "ntdll",
    "d3d", "dxgi", "opengl", "vulkan", "libcrypto", "libssl", "python",
)


def _kiem_tra_kien_truc_pe_khop(data: bytes) -> bool:
    """
    Nếu tệp là nhị phân Windows PE (bắt đầu bằng 'MZ'), kiểm tra kiến trúc (x64/x86)
    có khớp với tiến trình Python hiện tại hay không để tránh nạp nhầm DLL 32-bit vào app 64-bit.
    """
    if len(data) < 64 or data[:2] != b"MZ":
        return True
    try:
        pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
        if pe_offset + 6 > len(data) or data[pe_offset:pe_offset + 4] != b"PE\x00\x00":
            return True
        machine = struct.unpack_from("<H", data, pe_offset + 4)[0]
        is_64bit_process = sys.maxsize > 2**32
        if is_64bit_process:
            return machine == 0x8664  # IMAGE_FILE_MACHINE_AMD64
        return machine == 0x014C      # IMAGE_FILE_MACHINE_I386
    except Exception:
        return True


def _la_driver_pkcs11_hop_le(dll_path: Path) -> bool:
    """
    Kiểm tra an toàn một file .dll có thực sự là driver PKCS#11 (Cryptoki) hay không:
    1. Loại trừ các thư viện runtime hệ thống Windows (như msvcp110.dll).
    2. Xác minh kiến trúc PE (64-bit/32-bit) tương thích với tiến trình hiện tại.
    3. Xác minh tệp có xuất hàm chuẩn Cryptoki 'C_GetFunctionList' (đọc nhị phân, không LoadLibrary).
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
        if b"C_GetFunctionList" not in data:
            return False
        return _kiem_tra_kien_truc_pe_khop(data)
    except OSError:
        return False


def tim_driver_pkcs11_windows() -> List[str]:
    """Tự động tìm kiếm các file driver PKCS#11 thực sự trên Windows (SAFE-CA, TS24, VNPT, Viettel...)."""
    sys_root = Path(os.environ.get("SystemRoot", "C:" + os.sep + "Windows"))
    prog_files = Path(os.environ.get("ProgramFiles", "C:" + os.sep + "Program Files"))
    prog_files_x86 = Path(os.environ.get("ProgramFiles(x86)", "C:" + os.sep + "Program Files (x86)"))

    # Sắp xếp ưu tiên từ SAFE-CA / SAFEcert / TS24 (64-bit System32 trước), sau đó tới các driver PKCS#11 phổ biến khác
    potential_patterns = [
        str(sys_root / "System32" / "*safe-ca*.dll"),
        str(sys_root / "System32" / "*safe_ca*.dll"),
        str(sys_root / "System32" / "*safeca*.dll"),
        str(sys_root / "System32" / "*safecert*.dll"),
        str(sys_root / "System32" / "*ts24*.dll"),
        str(prog_files / "SAFE-CA" / "**" / "*.dll"),
        str(prog_files_x86 / "SAFE-CA" / "**" / "*.dll"),
        str(prog_files / "SAFEcert" / "**" / "*.dll"),
        str(prog_files_x86 / "SAFEcert" / "**" / "*.dll"),
        str(prog_files / "TS24" / "**" / "*.dll"),
        str(prog_files_x86 / "TS24" / "**" / "*.dll"),
        str(sys_root / "System32" / "*pkcs11*.dll"),
        str(sys_root / "System32" / "*p11*.dll"),
        str(sys_root / "System32" / "eps2003csp11*.dll"),
        str(sys_root / "System32" / "eTPKCS11.dll"),
        str(sys_root / "System32" / "wdpkcs*.dll"),
        str(sys_root / "System32" / "*vnpt*p11*.dll"),
        str(sys_root / "System32" / "*viettel*p11*.dll"),
        str(sys_root / "System32" / "*bkav*p11*.dll"),
        str(sys_root / "System32" / "*fpt*p11*.dll"),
        str(sys_root / "System32" / "*newca*.dll"),
        str(sys_root / "System32" / "*fastca*.dll"),
        str(sys_root / "System32" / "*easyca*.dll"),
        str(sys_root / "SysWOW64" / "*safe-ca*.dll"),
        str(sys_root / "SysWOW64" / "*safe_ca*.dll"),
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


def _safe_pkcs11_attr(obj: Any, attr: Any, default: Any = None) -> Any:
    """
    Đọc thuộc tính PKCS#11 an toàn, tránh dùng toán tử `attr in obj` vốn có thể phát sinh
    AttributeTypeInvalid trên một số driver EnterSafe/Feitian (như Safe-ca_v2.dll).
    """
    try:
        return obj[attr]
    except Exception:
        return default


def _parse_cert_validity(der_bytes: Optional[bytes]) -> Tuple[str, bool, float]:
    """
    Trích xuất hạn hiệu lực (not_after) từ chứng thư X.509 DER.
    Trả về: (chuỗi dd/mm/yyyy, is_expired, timestamp_sort).
    """
    if not der_bytes or crypto_x509 is None:
        return ("", False, 0.0)
    try:
        cert_obj = crypto_x509.load_der_x509_certificate(der_bytes)
        not_after = getattr(cert_obj, "not_valid_after_utc", None)
        if not_after is None:
            not_after = cert_obj.not_valid_after.replace(tzinfo=timezone.utc)
        now_utc = datetime.now(timezone.utc)
        is_expired = not_after < now_utc
        return (not_after.strftime("%d/%m/%Y"), is_expired, not_after.timestamp())
    except Exception:
        return ("", False, 0.0)


def liet_ke_chung_thu(
    dll_path: str,
    pin: Optional[str] = None,
    token_label: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Liệt kê các chứng thư số trên USB Token qua PKCS#11.
    Tự động ưu tiên sắp xếp chứng thư còn hiệu lực (hạn mới nhất) lên đầu danh sách.
    """
    if not HAS_PKCS11:
        raise RuntimeError("Thư viện PKCS#11 chưa được cài đặt. Cần cài đặt pyhanko[pkcs11].")

    lib = pkcs11.lib(dll_path)
    tokens = list(lib.get_tokens(token_label=token_label) if token_label else lib.get_tokens())

    cert_list: List[Dict[str, Any]] = []
    for tok in tokens:
        tok_lbl = tok.label.strip() if hasattr(tok, "label") and isinstance(tok.label, str) else str(getattr(tok, "label", "Unknown"))
        try:
            open_kwargs = {"user_pin": pin} if pin else {}
            with tok.open(**open_kwargs) as session:
                certs = list(session.get_objects({Attribute.CLASS: ObjectClass.CERTIFICATE}))
                for c in certs:
                    raw_lbl = _safe_pkcs11_attr(c, Attribute.LABEL, "Không có nhãn")
                    lbl = raw_lbl.strip() if isinstance(raw_lbl, str) and raw_lbl.strip() else str(raw_lbl or "Không có nhãn")
                    raw_id = _safe_pkcs11_attr(c, Attribute.ID, b"")
                    id_hex = raw_id.hex() if isinstance(raw_id, (bytes, bytearray)) else ""
                    der_val = _safe_pkcs11_attr(c, Attribute.VALUE, None)
                    not_after_str, is_expired, sort_ts = _parse_cert_validity(der_val)

                    display_lbl = lbl
                    if not_after_str:
                        status_txt = f"Hết hạn {not_after_str}" if is_expired else f"Còn hạn {not_after_str}"
                        display_lbl = f"{lbl} ({status_txt})"

                    cert_list.append({
                        "token_label": tok_lbl,
                        "cert_label": lbl,
                        "display_label": display_lbl,
                        "id": id_hex,
                        "not_after": not_after_str,
                        "is_expired": is_expired,
                        "_sort_ts": sort_ts,
                    })
        except Exception as e:
            cert_list.append({
                "token_label": tok_lbl,
                "cert_label": f"Lỗi đọc token: {str(e)}",
                "display_label": f"Lỗi đọc token: {str(e)}",
                "id": "",
                "not_after": "",
                "is_expired": True,
                "_sort_ts": -1.0,
            })

    # Ưu tiên chứng thư hợp lệ (không lỗi, chưa hết hạn) và hạn hiệu lực mới nhất lên đầu
    cert_list.sort(
        key=lambda item: (
            1 if str(item.get("cert_label", "")).startswith("Lỗi đọc token") else 0,
            1 if item.get("is_expired") else 0,
            -float(item.get("_sort_ts", 0.0)),
        )
    )
    for item in cert_list:
        item.pop("_sort_ts", None)
    return cert_list


def tao_signer_pfx(pfx_path: str, pfx_pass: str) -> signers.SimpleSigner:
    """Tạo signer từ file .pfx (Dùng cho môi trường thử nghiệm)."""
    return signers.SimpleSigner.load_pkcs12(
        pfx_file=pfx_path,
        passphrase=pfx_pass.encode('utf-8') if pfx_pass else None
    )


def _thu_thap_chuoi_ca_windows(leaf_cert: Any) -> List[Any]:
    """
    Tự động thu thập chuỗi chứng thư CA trung gian và Root CA (VD: SAFE-CA SHA-256 2024 ->
    Vietnam National Root CA) từ kho chứng thư Windows để nhúng trực tiếp vào chữ ký số PDF.
    Nhờ đó khi mở PDF trên máy đối tác/khách hàng bằng Foxit/Adobe Reader luôn hiển thị hợp lệ tích xanh.
    """
    if leaf_cert is None or asn1_x509 is None or not hasattr(ssl, "enum_certificates"):
        return []

    pool: List[Any] = []
    for store_name in ("CA", "ROOT"):
        try:
            for cert_bytes, enc, _ in ssl.enum_certificates(store_name):
                if enc == "x509_asn":
                    try:
                        pool.append(asn1_x509.Certificate.load(cert_bytes))
                    except Exception:
                        pass
        except Exception:
            continue

    if not pool:
        return []

    chain: List[Any] = []
    cur = leaf_cert
    seen = {cur.sha256}
    for _ in range(6):
        if cur.issuer == cur.subject:
            break
        issuer_matches = [c for c in pool if c.subject == cur.issuer and c.sha256 not in seen]
        if not issuer_matches:
            break
        aki = getattr(cur, "authority_key_identifier", None)
        parent = None
        if aki:
            for cand in issuer_matches:
                if getattr(cand, "key_identifier", None) == aki:
                    parent = cand
                    break
        if parent is None:
            issuer_matches.sort(
                key=lambda c: c["tbs_certificate"]["validity"]["not_after"].native,
                reverse=True
            )
            parent = issuer_matches[0]
        chain.append(parent)
        seen.add(parent.sha256)
        cur = parent
    return chain


def tao_signer_pkcs11(
    dll_path: str,
    pin: str,
    cert_label: str,
    key_label: Optional[str] = None,
    token_label: Optional[str] = None
) -> PKCS11Signer:
    """
    Tạo PKCS11Signer từ USB Token.
    - Tự động ghép cặp khoá riêng (Private Key) theo CKA_ID của chứng thư (tương thích SAFE-CA V2).
    - Tự động nhúng chuỗi chứng thư CA trung gian & Root CA Quốc gia từ Windows Store để
      chữ ký hiển thị hợp lệ pháp lý (tích xanh) trên Foxit PDF Reader & Adobe Acrobat Reader.
    """
    if not HAS_PKCS11 or PKCS11Signer is None:
        raise RuntimeError("pyhanko[pkcs11] chưa khả dụng trên hệ thống.")

    lib = pkcs11.lib(dll_path)
    tokens = list(lib.get_tokens(token_label=token_label) if token_label else lib.get_tokens())
    if not tokens:
        raise RuntimeError(f"Không tìm thấy thiết bị Token phù hợp (label: {token_label or 'Mặc định'}).")

    token = tokens[0]
    session = token.open(user_pin=pin)
    try:
        # Tìm chứng thư khớp cert_label (hoặc khớp hex CKA_ID) để lấy CKA_ID ghép với Private Key
        target = (cert_label or "").strip()
        matched_cert_id: Optional[bytes] = None
        matched_cert_label: Optional[str] = None
        matched_cert_der: Optional[bytes] = None

        certs = list(session.get_objects({Attribute.CLASS: ObjectClass.CERTIFICATE}))
        for c in certs:
            raw_lbl = _safe_pkcs11_attr(c, Attribute.LABEL, "")
            c_lbl = raw_lbl.strip() if isinstance(raw_lbl, str) else ""
            raw_id = _safe_pkcs11_attr(c, Attribute.ID, None)
            c_id_hex = raw_id.hex() if isinstance(raw_id, (bytes, bytearray)) else ""

            if target and (c_lbl == target or c_lbl.lower() == target.lower() or (c_id_hex and c_id_hex.lower() == target.lower())):
                matched_cert_label = c_lbl or target
                if isinstance(raw_id, (bytes, bytearray)) and len(raw_id) > 0:
                    matched_cert_id = bytes(raw_id)
                raw_val = _safe_pkcs11_attr(c, Attribute.VALUE, None)
                if isinstance(raw_val, (bytes, bytearray)) and len(raw_val) > 0:
                    matched_cert_der = bytes(raw_val)
                break

        # Thu thập chuỗi chứng thư CA trung gian + Root CA (SAFE-CA -> Vietnam National Root CA)
        ca_chain: List[Any] = []
        if matched_cert_der is not None and asn1_x509 is not None:
            try:
                leaf_asn1 = asn1_x509.Certificate.load(matched_cert_der)
                ca_chain = _thu_thap_chuoi_ca_windows(leaf_asn1)
            except Exception:
                ca_chain = []

        # Nếu người dùng không ép key_label riêng, kiểm tra xem Private Key có khớp CKA_ID không
        use_id_matching = False
        if matched_cert_id is not None and not key_label:
            priv_by_id = list(session.get_objects({
                Attribute.CLASS: ObjectClass.PRIVATE_KEY,
                Attribute.ID: matched_cert_id
            }))
            if len(priv_by_id) == 1:
                use_id_matching = True

        if use_id_matching and matched_cert_id is not None:
            signer = PKCS11Signer(
                pkcs11_session=session,
                cert_id=matched_cert_id,
                key_id=matched_cert_id,
                ca_chain=ca_chain or None,
                embed_roots=True
            )
        else:
            signer = PKCS11Signer(
                pkcs11_session=session,
                cert_label=matched_cert_label or cert_label,
                key_label=key_label or matched_cert_label or cert_label,
                ca_chain=ca_chain or None,
                embed_roots=True
            )
        return signer
    except Exception:
        try:
            session.close()
        except Exception:
            pass
        raise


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


_OID_TO_FOXIT_KEY = {
    "2.5.4.6": "C",
    "2.5.4.8": "S",
    "2.5.4.7": "L",
    "2.5.4.10": "O",
    "2.5.4.11": "OU",
    "2.5.4.3": "CN",
    "1.2.840.113549.1.9.1": "E",
}

DEFAULT_SIGN_REASON = "I am the author of this document"


def _find_vietnamese_sans_font() -> Optional[Path]:
    """Tìm font TrueType không chân hỗ trợ đầy đủ tiếng Việt Unicode trên hệ thống (ưu tiên Arial)."""
    sys_root = Path(os.environ.get("SystemRoot", "C:" + os.sep + "Windows"))
    candidates = [
        sys_root / "Fonts" / "arial.ttf",
        sys_root / "Fonts" / "segoeui.ttf",
        sys_root / "Fonts" / "tahoma.ttf",
        sys_root / "Fonts" / "calibri.ttf",
        BASE_DIR / "tools" / "fonts" / "arial.ttf",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def _format_dn_value(val: str) -> str:
    """Định dạng giá trị DN theo chuẩn Foxit/Adobe (bọc ngoặc kép nếu chứa dấu phẩy)."""
    cleaned = str(val).strip()
    if any(ch in cleaned for ch in (",", ";", '"')):
        escaped = cleaned.replace('"', '\\"')
        return f'"{escaped}"'
    return cleaned


def _format_cert_dn_foxit(cert: Any) -> Tuple[str, str]:
    """
    Trích xuất Common Name (CN) và chuỗi DN chuẩn kiểu Foxit/Adobe từ chứng thư ký số:
    Ví dụ: C=VN, S=TP Hồ Chí Minh, L="...", CN=..., OID.0.9.2342.19200300.100.1.1=..., E=...
    """
    if cert is None:
        return ("", "")

    cn_value = ""
    dn_parts: List[str] = []

    try:
        # Hỗ trợ asn1crypto.x509.Certificate (chuẩn nội bộ của pyHanko)
        if hasattr(cert, "subject") and hasattr(cert.subject, "chosen"):
            for rdn in cert.subject.chosen:
                for atv in rdn:
                    oid = str(atv["type"].dotted)
                    raw_val = atv["value"].native
                    val_str = str(raw_val).strip() if raw_val is not None else ""
                    if not val_str:
                        continue
                    key = _OID_TO_FOXIT_KEY.get(oid, f"OID.{oid}")
                    if key == "CN" and not cn_value:
                        cn_value = val_str
                    dn_parts.append(f"{key}={_format_dn_value(val_str)}")
        # Fallback cho cryptography.x509.Certificate
        elif hasattr(cert, "subject"):
            for attr in cert.subject:
                oid = str(attr.oid.dotted_string)
                val_str = str(attr.value).strip()
                if not val_str:
                    continue
                key = _OID_TO_FOXIT_KEY.get(oid, f"OID.{oid}")
                if key == "CN" and not cn_value:
                    cn_value = val_str
                dn_parts.append(f"{key}={_format_dn_value(val_str)}")
    except Exception:
        pass

    return (cn_value, ", ".join(dn_parts))


def _format_local_sign_date(dt: Optional[datetime] = None) -> str:
    """Định dạng thời gian ký chuẩn Foxit/Adobe: YYYY.MM.DD HH:MM:SS+07'00'."""
    now_local = dt or datetime.now().astimezone()
    offset = now_local.utcoffset()
    if offset is None:
        tz_str = "+00'00'"
    else:
        total_minutes = int(round(offset.total_seconds() / 60))
        sign = "+" if total_minutes >= 0 else "-"
        abs_min = abs(total_minutes)
        hh, mm = divmod(abs_min, 60)
        tz_str = f"{sign}{hh:02d}'{mm:02d}'"
    return now_local.strftime("%Y.%m.%d %H:%M:%S") + tz_str


def _split_long_token(token: str, font_obj: Any, fontsize: float, max_width: float) -> List[str]:
    """Tách chuỗi quá dài (như OID.0.9.2342...=MST:... hoặc email) sao cho vừa khít max_width."""
    if font_obj.text_length(token, fontsize=fontsize) <= max_width:
        return [token]

    # Ưu tiên tách tại các ký tự ngắt tự nhiên (=, @, ,, ", :) trước khi cắt từng ký tự
    pieces: List[str] = []
    buf = ""
    for ch in token:
        buf += ch
        if ch in ("=", "@", ",", '"', ":", "/"):
            pieces.append(buf)
            buf = ""
    if buf:
        pieces.append(buf)

    lines: List[str] = []
    cur = ""
    for piece in pieces:
        if font_obj.text_length(cur + piece, fontsize=fontsize) <= max_width:
            cur += piece
        else:
            if cur:
                lines.append(cur)
                cur = ""
            if font_obj.text_length(piece, fontsize=fontsize) <= max_width:
                cur = piece
            else:
                # Nếu một mảnh đơn vẫn dài hơn cột, cắt theo từng ký tự
                for ch in piece:
                    if cur and font_obj.text_length(cur + ch, fontsize=fontsize) > max_width:
                        lines.append(cur)
                        cur = ch
                    else:
                        cur += ch
    if cur:
        lines.append(cur)
    return lines or [token]


def _wrap_text_to_width(
    text: str,
    font_obj: Any,
    fontsize: float,
    max_width: float,
    allow_mid_word: bool = True
) -> List[str]:
    """Ngắt dòng thông minh theo bề rộng thực tế của font (point)."""
    if not text:
        return [""]
    words = text.split(" ")
    lines: List[str] = []
    cur = ""

    for word in words:
        candidate = f"{cur} {word}" if cur else word
        if font_obj.text_length(candidate, fontsize=fontsize) <= max_width:
            cur = candidate
            continue

        if cur:
            lines.append(cur)
            cur = ""

        if font_obj.text_length(word, fontsize=fontsize) <= max_width:
            cur = word
        elif allow_mid_word:
            parts = _split_long_token(word, font_obj, fontsize, max_width)
            lines.extend(parts[:-1])
            cur = parts[-1]
        else:
            # Không cắt giữa từ (dùng cho cột trái tên công ty)
            return []

    if cur:
        lines.append(cur)
    return lines or [""]


def _fit_paragraphs_to_box(
    paragraphs: List[str],
    font_obj: Any,
    col_w: float,
    col_h: float,
    min_fs: float,
    max_fs: float,
    line_height_ratio: float = 1.18,
    allow_mid_word: bool = True
) -> Tuple[float, List[str]]:
    """Tìm cỡ chữ lớn nhất giúp toàn bộ các đoạn văn vừa khít vào vùng (col_w × col_h)."""
    best_fs = min_fs
    best_lines: List[str] = []

    lo, hi = min_fs, max_fs
    for _ in range(22):
        mid = (lo + hi) / 2.0
        all_lines: List[str] = []
        valid = True
        for para in paragraphs:
            wrapped = _wrap_text_to_width(para, font_obj, mid, col_w, allow_mid_word=allow_mid_word)
            if not wrapped:
                valid = False
                break
            all_lines.extend(wrapped)
        total_h = len(all_lines) * (mid * line_height_ratio)
        if valid and total_h <= col_h:
            best_fs = mid
            best_lines = all_lines
            lo = mid
        else:
            hi = mid

    if not best_lines:
        for para in paragraphs:
            best_lines.extend(_wrap_text_to_width(para, font_obj, min_fs, col_w, allow_mid_word=True))
    return (best_fs, best_lines)


def _tao_pdf_khung_chu_ky_2_cot(
    signer: Any,
    box_w: float,
    box_h: float,
    reason: str,
    location: str,
    sign_time: Optional[datetime] = None
) -> Optional[Path]:
    """
    Tạo tệp PDF vector 1 trang cho khung chữ ký số 2 cột kiểu Foxit/Adobe (hỗ trợ 100% tiếng Việt Unicode):
    - Cột trái (~44%): Tên đơn vị (CN) cỡ lớn, canh giữa ngang & dọc.
    - Cột phải (~53%): Digitally signed by, DN đầy đủ, Reason, Location, Date.
    Nền trong suốt, không viền khung.
    """
    if fitz is None:
        return None

    cert = getattr(signer, "signing_cert", None)
    cn_name, dn_str = _format_cert_dn_foxit(cert)
    if not cn_name:
        cn_name = "CHỮ KÝ SỐ"

    date_str = _format_local_sign_date(sign_time)
    reason_line = f"Reason: {reason}" if reason else "Reason:"
    location_line = f"Location: {location}" if location else "Location:"

    right_paragraphs = [f"Digitally signed by {cn_name}"]
    if dn_str:
        right_paragraphs.append(f"DN: {dn_str}")
    right_paragraphs.extend([
        reason_line,
        location_line,
        f"Date: {date_str}",
    ])

    w = max(60.0, float(box_w))
    h = max(30.0, float(box_h))

    font_path = _find_vietnamese_sans_font()
    font_name = "kttsans"
    font_file_str = str(font_path) if font_path else None
    font_obj = fitz.Font(fontfile=font_file_str) if font_file_str else fitz.Font("helv")

    pad_x = max(1.5, w * 0.015)
    pad_y = max(1.5, h * 0.025)
    gap_x = max(3.0, w * 0.03)
    usable_w = w - 2 * pad_x
    usable_h = h - 2 * pad_y

    left_w = (usable_w - gap_x) * 0.44
    right_w = usable_w - gap_x - left_w
    left_x = pad_x
    right_x = pad_x + left_w + gap_x

    # 1. Tính cỡ chữ tối ưu cho cột trái (Tên công ty)
    left_lh = 1.15
    left_fs, left_lines = _fit_paragraphs_to_box(
        [cn_name],
        font_obj,
        col_w=left_w,
        col_h=usable_h,
        min_fs=4.5,
        max_fs=max(7.0, min(usable_h * 0.32, left_w * 0.34)),
        line_height_ratio=left_lh,
        allow_mid_word=False
    )

    # 2. Tính cỡ chữ tối ưu cho cột phải (Chi tiết chứng thư)
    right_lh = 1.18
    right_fs, right_lines = _fit_paragraphs_to_box(
        right_paragraphs,
        font_obj,
        col_w=right_w,
        col_h=usable_h,
        min_fs=2.4,
        max_fs=max(4.0, min(left_fs * 0.58, usable_h / 10.0)),
        line_height_ratio=right_lh,
        allow_mid_word=True
    )

    doc = fitz.open()
    page = doc.new_page(width=w, height=h)
    if font_file_str:
        page.insert_font(fontname=font_name, fontfile=font_file_str)
    else:
        font_name = "helv"

    # Vẽ cột trái (canh giữa ngang & dọc)
    left_step = left_fs * left_lh
    left_total_h = len(left_lines) * left_step
    left_start_y = pad_y + max(0.0, (usable_h - left_total_h) / 2.0) + left_fs * 0.85
    for idx, line in enumerate(left_lines):
        line_w = font_obj.text_length(line, fontsize=left_fs)
        x_pos = left_x + max(0.0, (left_w - line_w) / 2.0)
        y_pos = left_start_y + idx * left_step
        page.insert_text(
            (x_pos, y_pos),
            line,
            fontsize=left_fs,
            fontname=font_name,
            color=(0, 0, 0)
        )

    # Vẽ cột phải (canh trái, căn giữa theo chiều dọc)
    right_step = right_fs * right_lh
    right_total_h = len(right_lines) * right_step
    right_start_y = pad_y + max(0.0, (usable_h - right_total_h) / 2.0) + right_fs * 0.85
    for idx, line in enumerate(right_lines):
        y_pos = right_start_y + idx * right_step
        page.insert_text(
            (right_x, y_pos),
            line,
            fontsize=right_fs,
            fontname=font_name,
            color=(0, 0, 0)
        )

    try:
        doc.subset_fonts()
    except Exception:
        pass

    tmp_fd, tmp_path_str = tempfile.mkstemp(prefix="ktt_sig_stamp_", suffix=".pdf")
    os.close(tmp_fd)
    tmp_path = Path(tmp_path_str)
    doc.save(str(tmp_path), garbage=3, deflate=True)
    doc.close()
    return tmp_path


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
    Hiển thị khung chữ ký số 2 cột kiểu Foxit/Adobe đầy đủ thông tin chứng thư (hỗ trợ tiếng Việt Unicode).
    Tự động chuẩn hóa toạ độ vùng ký cho trang khổ lớn (A3, A2, A1, A0), trang xoay 90°/180°/270° và CropBox lệch gốc.
    """
    output_file.parent.mkdir(parents=True, exist_ok=True)
    temp_out = output_file.with_suffix(".tmp.pdf")
    raw_box = chuyen_doi_box_theo_trang(input_file, page_index, box)
    effective_reason = DEFAULT_SIGN_REASON if reason is None else reason
    effective_location = "" if location is None else location

    stamp_pdf_path: Optional[Path] = None
    try:
        x1, y1, x2, y2 = raw_box
        stamp_w = max(60.0, abs(x2 - x1))
        stamp_h = max(30.0, abs(y2 - y1))
        stamp_style = None

        try:
            stamp_pdf_path = _tao_pdf_khung_chu_ky_2_cot(
                signer=signer,
                box_w=stamp_w,
                box_h=stamp_h,
                reason=effective_reason,
                location=effective_location
            )
            if stamp_pdf_path and stamp_pdf_path.exists():
                stamp_style = StaticStampStyle.from_pdf_file(
                    str(stamp_pdf_path),
                    border_width=0,
                    background_opacity=1.0,
                    background_layout=pyhanko_layout.SimpleBoxLayoutRule(
                        x_align=pyhanko_layout.AxisAlignment.ALIGN_MID,
                        y_align=pyhanko_layout.AxisAlignment.ALIGN_MID,
                        margins=pyhanko_layout.Margins.uniform(0),
                    ),
                )
        except Exception:
            stamp_style = None

        with open(input_file, "rb") as inf:
            w = IncrementalPdfFileWriter(inf, strict=False)

            field_name = f"{field_prefix}_P{page_index + 1}"
            sig_field_spec = SigFieldSpec(
                sig_field_name=field_name,
                on_page=page_index,
                box=(x1, y1, x2, y2)
            )

            meta = PdfSignatureMetadata(
                field_name=field_name,
                reason=effective_reason,
                location=effective_location or None
            )

            pdf_signer = signers.PdfSigner(
                signature_meta=meta,
                signer=signer,
                stamp_style=stamp_style,
                new_field_spec=sig_field_spec
            )

            with open(temp_out, "wb") as outf:
                pdf_signer.sign_pdf(w, output=outf)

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
    finally:
        if stamp_pdf_path is not None and stamp_pdf_path.exists():
            try:
                stamp_pdf_path.unlink()
            except OSError:
                pass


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
    - pages_target="1, 10" hoặc "1-2" hoặc "1-3, 8-10": Ký đúng các trang/khoảng trang chỉ định (1-based).
    - pages_target=[0, 2, ...]: Ký các trang cụ thể theo danh sách index (0-based).
    Trả về số lượng trang đã được ký trong file.
    """
    reader = PdfReader(str(input_file))
    total_pages = len(reader.pages)
    pages_to_sign = parse_page_selection(pages_target, total_pages)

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
    progress_callback: Optional[Callable[[int, int, str, str], None]] = None,
    selected_pages: Optional[Union[str, List[int]]] = None
) -> Dict[str, Any]:
    """
    Quy trình MISA:
    1. Tách trang PDF thành các file đơn lẻ (hỗ trợ lọc selected_pages như '1-2' hoặc '1, 10').
    2. Bắt số chứng từ để đặt tên file.
    3. Ký từng file theo vùng box.
    4. Ghi log CSV (UTF-8-BOM).
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    pages_dir.mkdir(parents=True, exist_ok=True)

    log_csv_path = out_dir / "log_ky_so.csv"
    file_exists = log_csv_path.exists()

    extracted = tach_trang_pdf(
        input_pdf,
        pages_dir,
        name_regex=name_regex,
        limit=limit,
        selected_pages=selected_pages
    )
    total_files = len(extracted)

    success_count = 0
    fail_count = 0
    skipped_count = 0

    with open(log_csv_path, "a", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.writer(csv_file)
        if not file_exists:
            writer.writerow(["thoi_gian", "trang", "file", "so_chung_tu", "ket_qua", "ghi_chu"])

        for step_idx, (page_num, page_path, doc_no) in enumerate(extracted, 1):
            signed_filename = page_path.name
            signed_filepath = out_dir / signed_filename
            timestamp_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            if signed_filepath.exists():
                skipped_count += 1
                if progress_callback:
                    progress_callback(step_idx, total_files, signed_filename, "SKIPPED")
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
                    progress_callback(step_idx, total_files, signed_filename, "OK")
                writer.writerow([timestamp_str, page_num, signed_filename, doc_no, "OK", "Ký số thành công"])
            except Exception as e:
                fail_count += 1
                note = str(e)
                if progress_callback:
                    progress_callback(step_idx, total_files, signed_filename, f"ERROR: {note}")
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


DEFAULT_ORDER_ANCHOR_KEYWORDS = [
    "Đại diện bên giao",
    "Điều phối",
    "Người giao hàng",
    "Đại diện bên bán",
    "Người lập phiếu",
]

DEFAULT_ORDER_HEADER_KEYWORDS = [
    "PHIẾU GIAO HÀNG",
    "PHIẾU XUẤT KHO",
    "ĐƠN ĐẶT HÀNG",
    "BIÊN BẢN GIAO NHẬN",
]

DEFAULT_ORDER_DOC_REGEX = r"(?:S[ốo]\s*PXK?|S[ốo]\s*CT|Tham\s*chi[ếe]u|M[ãa]\s*[đd][ơo]n)[:\s]+([A-Za-z0-9\-_/]+)"


def _bo_dau_tieng_viet(text: str) -> str:
    """Chuẩn hoá chuỗi về chữ thường không dấu, gom khoảng trắng để so khớp linh hoạt trên PDF."""
    if not text:
        return ""
    replaced = text.replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", replaced)
    stripped = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", stripped).strip().lower()


def _parse_keyword_list(raw: Optional[Union[str, List[str]]], fallback: List[str]) -> List[str]:
    """Chuyển chuỗi từ khóa phân tách bởi dấu phẩy/chấm phẩy thành danh sách sạch."""
    if raw is None:
        return list(fallback)
    if isinstance(raw, list):
        cleaned = [str(x).strip() for x in raw if str(x).strip()]
        return cleaned or list(fallback)
    cleaned = [p.strip() for p in re.split(r"[,;\n]+", str(raw)) if p.strip()]
    return cleaned or list(fallback)


def _trich_xuat_so_chung_tu(page_text: str, doc_no_regex: str) -> str:
    """Bắt số chứng từ / mã đơn hàng từ text trang theo regex (hỗ trợ nhiều nhóm capture)."""
    if not page_text or not doc_no_regex:
        return ""
    try:
        match = re.search(doc_no_regex, page_text, re.MULTILINE | re.IGNORECASE)
        if not match:
            return ""
        if match.groups():
            for grp in match.groups():
                if grp and str(grp).strip():
                    return sanitize_filename(str(grp))
        return sanitize_filename(match.group(0))
    except re.error:
        return ""


def _tim_vi_tri_cum_tu_tren_trang(
    page: Any,
    anchor_keywords: List[str]
) -> Optional[Dict[str, Any]]:
    """
    Tìm vị trí khối chữ ký kết thúc đơn hàng (VD: 'Đại diện bên giao', 'Điều phối', 'Người giao hàng')
    trên 1 trang PDF (PyMuPDF).
    - Tự động loại trừ dòng khai báo đầu phiếu như 'Đại diện bên giao:   Chức vụ:'.
    - Tách chính xác bounding box bên bán nếu cùng dòng có cả 'Đại diện bên giao' và 'Đại diện bên nhận'.
    - Ưu tiên tuyệt đối cụm có dòng '(Ký, họ tên)' nằm ngay bên dưới hoặc nằm ở phần dưới cùng trang.
    """
    page_dict = page.get_text("dict")
    all_lines: List[Dict[str, Any]] = []
    for blk in page_dict.get("blocks", []):
        if blk.get("type", 0) != 0:
            continue
        for ln in blk.get("lines", []):
            spans = ln.get("spans", [])
            line_text = "".join(sp.get("text", "") for sp in spans).strip()
            if not line_text:
                continue
            all_lines.append({
                "text": line_text,
                "norm": _bo_dau_tieng_viet(line_text),
                "bbox": ln.get("bbox", (0.0, 0.0, 0.0, 0.0)),
                "spans": spans,
            })

    if not all_lines:
        return None

    kw_pairs = [(kw, _bo_dau_tieng_viet(kw)) for kw in anchor_keywords if kw.strip()]
    candidates: List[Dict[str, Any]] = []

    for ln in all_lines:
        ln_norm = ln["norm"]
        for kw_orig, kw_norm in kw_pairs:
            if not kw_norm or kw_norm not in ln_norm:
                continue

            # Kiểm tra loại trừ dòng khai báo thông tin đầu phiếu (có ':' ngay sau từ khoá hoặc có 'chuc vu')
            idx_in_line = ln_norm.find(kw_norm)
            after_kw = ln_norm[idx_in_line + len(kw_norm):].lstrip()
            if after_kw.startswith(":") or "chuc vu" in ln_norm or "so dien thoai" in ln_norm:
                continue

            # Xác định bbox chính xác của cụm từ khóa (tránh gom cả cột 'Đại diện bên nhận' bên phải)
            rect_tuple: Optional[Tuple[float, float, float, float]] = None

            # 1. Thử tìm trong từng span riêng lẻ
            for sp in ln["spans"]:
                sp_text = sp.get("text", "")
                sp_norm = _bo_dau_tieng_viet(sp_text)
                if kw_norm in sp_norm:
                    sb = sp.get("bbox", ln["bbox"])
                    if len(sp_norm) > len(kw_norm) + 8 and len(sp_text) > 0:
                        # Span rộng chứa nhiều cột -> cắt ước lượng theo tỷ lệ ký tự
                        pos = sp_norm.find(kw_norm)
                        sw = max(1.0, float(sb[2]) - float(sb[0]))
                        rx0 = float(sb[0]) + sw * (pos / max(1, len(sp_norm)))
                        rx1 = float(sb[0]) + sw * ((pos + len(kw_norm)) / max(1, len(sp_norm)))
                        rect_tuple = (rx0, float(sb[1]), rx1, float(sb[3]))
                    else:
                        rect_tuple = (float(sb[0]), float(sb[1]), float(sb[2]), float(sb[3]))
                    break

            # 2. Fallback: dùng page.search_for cho từ khóa gốc gần tọa độ y của dòng
            if rect_tuple is None:
                lb = ln["bbox"]
                try:
                    hits = page.search_for(kw_orig)
                    near_hits = [r for r in hits if abs(float(r.y0) - float(lb[1])) <= 12.0]
                    if near_hits:
                        r0 = near_hits[0]
                        rect_tuple = (float(r0.x0), float(r0.y0), float(r0.x1), float(r0.y1))
                except Exception:
                    pass

            if rect_tuple is None:
                lb = ln["bbox"]
                rect_tuple = (float(lb[0]), float(lb[1]), float(lb[2]), float(lb[3]))

            # Kiểm tra có dòng '(Ký, họ tên)' / '(Ký, ghi rõ họ tên)' nằm ngay dưới cụm chữ ký không
            has_ky_below = False
            rx0, ry0, rx1, ry1 = rect_tuple
            rcx = (rx0 + rx1) / 2.0
            for other in all_lines:
                ob = other["bbox"]
                dy = float(ob[1]) - ry1
                if -2.0 <= dy <= 35.0:
                    onorm = other["norm"]
                    if "ky," in onorm or "ky va" in onorm or "ho ten" in onorm or "(ky" in onorm:
                        ocx = (float(ob[0]) + float(ob[2])) / 2.0
                        if abs(ocx - rcx) <= 130.0 or (float(ob[0]) <= rx1 + 40 and float(ob[2]) >= rx0 - 40):
                            has_ky_below = True
                            break

            candidates.append({
                "keyword": kw_orig,
                "rect_fitz": (round(rx0, 2), round(ry0, 2), round(rx1, 2), round(ry1, 2)),
                "has_ky_below": has_ky_below,
                "y_pos": ry1,
                "kw_priority": anchor_keywords.index(kw_orig) if kw_orig in anchor_keywords else 99,
            })
            break

    if not candidates:
        return None

    # Ưu tiên: (1) có '(Ký, họ tên)' bên dưới, (2) nằm thấp hơn trên trang, (3) thứ tự ưu tiên từ khóa
    candidates.sort(key=lambda c: (0 if c["has_ky_below"] else 1, -c["y_pos"], c["kw_priority"]))
    return candidates[0]


def phan_tich_don_hang_trong_pdf(
    input_pdf: Path,
    anchor_keywords: Optional[Union[str, List[str]]] = None,
    doc_no_regex: Optional[str] = None,
    header_keywords: Optional[Union[str, List[str]]] = None
) -> Dict[str, Any]:
    """
    Quét toàn bộ file PDF gộp nhiều đơn hàng (xen kẽ đơn 1 trang và đơn nhiều trang) để:
    1. Gom nhóm chính xác các trang thuộc cùng 1 đơn hàng.
    2. Xác định trang cuối (trang chứa cụm chữ ký kết thúc) và tọa độ cụm chữ ký bên bán của từng đơn.
    3. Phát hiện các trang ảnh scan chưa có lớp text để cảnh báo người dùng.
    """
    if fitz is None:
        raise RuntimeError("Thiếu thư viện PyMuPDF (fitz) để phân tích đơn hàng nhiều trang.")

    anchors = _parse_keyword_list(anchor_keywords, DEFAULT_ORDER_ANCHOR_KEYWORDS)
    headers = _parse_keyword_list(header_keywords, DEFAULT_ORDER_HEADER_KEYWORDS)
    headers_norm = [_bo_dau_tieng_viet(h) for h in headers]
    effective_regex = (doc_no_regex or "").strip() or DEFAULT_ORDER_DOC_REGEX

    doc = fitz.open(str(input_pdf))
    try:
        total_pages = len(doc)
        if total_pages == 0:
            raise ValueError("File PDF không có trang nào.")

        page_infos: List[Dict[str, Any]] = []
        scanned_pages: List[int] = []

        for idx in range(total_pages):
            page = doc.load_page(idx)
            rect = page.rect
            raw_text = page.get_text("text") or ""
            text_clean = raw_text.strip()
            is_scanned = len(text_clean) < 15
            if is_scanned:
                scanned_pages.append(idx + 1)

            norm_text = _bo_dau_tieng_viet(text_clean)
            doc_no = _trich_xuat_so_chung_tu(text_clean, effective_regex)
            has_header = any(h and h in norm_text for h in headers_norm)
            anchor_match = _tim_vi_tri_cum_tu_tren_trang(page, anchors) if not is_scanned else None

            page_infos.append({
                "page_idx": idx,
                "page_num": idx + 1,
                "is_scanned": is_scanned,
                "doc_no": doc_no,
                "has_header": has_header,
                "anchor_match": anchor_match,
                "width_pts": round(float(rect.width), 2),
                "height_pts": round(float(rect.height), 2),
            })

        # State machine gom nhóm đơn hàng (hỗ trợ đơn 1 trang và đơn nhiều trang trên cùng 1 file)
        orders: List[Dict[str, Any]] = []
        cur: Optional[Dict[str, Any]] = None

        for info in page_infos:
            start_new_order = False
            if cur is None:
                start_new_order = True
            elif cur["anchor_found"]:
                # Trang trước đã có cụm chữ ký kết thúc đơn -> trang này mở đơn mới
                start_new_order = True
            elif info["doc_no"] and cur["doc_no"] and info["doc_no"].lower() != cur["doc_no"].lower():
                # Đổi mã đơn hàng (Số PX mới) -> mở đơn mới
                start_new_order = True
            elif info["has_header"] and not (info["doc_no"] and cur["doc_no"] and info["doc_no"].lower() == cur["doc_no"].lower()):
                # Xuất hiện tiêu đề đơn hàng mới mà không trùng Số PX cũ -> mở đơn mới
                start_new_order = True

            if start_new_order:
                cur = {
                    "order_index": len(orders) + 1,
                    "doc_no": info["doc_no"],
                    "pages": [info["page_idx"]],
                    "sign_page": info["page_idx"],
                    "anchor_found": False,
                    "anchor_keyword": "",
                    "anchor_rect_fitz": None,
                    "page_width_pts": info["width_pts"],
                    "page_height_pts": info["height_pts"],
                    "is_scanned": info["is_scanned"],
                }
                orders.append(cur)
            else:
                assert cur is not None
                cur["pages"].append(info["page_idx"])
                if not cur["doc_no"] and info["doc_no"]:
                    cur["doc_no"] = info["doc_no"]
                cur["sign_page"] = info["page_idx"]
                cur["page_width_pts"] = info["width_pts"]
                cur["page_height_pts"] = info["height_pts"]
                cur["is_scanned"] = cur["is_scanned"] or info["is_scanned"]

            if info["anchor_match"] is not None:
                cur["anchor_found"] = True
                cur["anchor_keyword"] = info["anchor_match"]["keyword"]
                cur["anchor_rect_fitz"] = info["anchor_match"]["rect_fitz"]
                cur["sign_page"] = info["page_idx"]
                cur["page_width_pts"] = info["width_pts"]
                cur["page_height_pts"] = info["height_pts"]

        # Bổ sung nhãn hiển thị thân thiện cho từng đơn hàng
        for od in orders:
            p_start = od["pages"][0] + 1
            p_end = od["pages"][-1] + 1
            p_cnt = len(od["pages"])
            if p_cnt == 1:
                od["page_range_label"] = f"Trang {p_start}"
            else:
                od["page_range_label"] = f"Trang {p_start}–{p_end} ({p_cnt} trang)"
            od["sign_page_num"] = od["sign_page"] + 1

        return {
            "total_pages": total_pages,
            "order_count": len(orders),
            "orders": orders,
            "scanned_pages": scanned_pages,
            "anchors_used": anchors,
        }
    finally:
        doc.close()


def tinh_box_theo_diem_neo(
    anchor_rect_fitz: Optional[Tuple[float, float, float, float]],
    page_w: float,
    page_h: float,
    default_box: Tuple[int, int, int, int],
    offset_below_pts: float = 65.0
) -> Tuple[int, int, int, int]:
    """
    Tính tọa độ vùng ký (hệ Visual PDF: gốc dưới-trái) nằm ngay bên dưới cụm chữ ký bên bán
    (VD: 'Đại diện bên giao') một khoảng offset_below_pts, giữ nguyên kích thước (w × h) từ default_box.
    """
    if not anchor_rect_fitz:
        return default_box

    bx1, by1, bx2, by2 = default_box
    box_w = max(60.0, float(abs(bx2 - bx1)))
    box_h = max(30.0, float(abs(by2 - by1)))

    ax0, ay0, ax1, ay1 = (float(v) for v in anchor_rect_fitz)
    anchor_cx = (ax0 + ax1) / 2.0

    margin = 12.0
    x1 = max(margin, min(anchor_cx - box_w / 2.0, page_w - box_w - margin))
    x2 = x1 + box_w

    # Trong hệ fitz (gốc trên-trái), y tăng từ trên xuống -> bên dưới anchor là ay1 + offset_below_pts
    top_fitz = ay1 + max(0.0, float(offset_below_pts))
    y2 = page_h - top_fitz
    y1 = y2 - box_h

    # Chống tràn mép dưới hoặc mép trên trang
    if y1 < margin:
        y1 = margin
        y2 = min(page_h - margin, y1 + box_h)
    if y2 > page_h - margin:
        y2 = page_h - margin
        y1 = max(margin, y2 - box_h)

    return (int(round(x1)), int(round(y1)), int(round(x2)), int(round(y2)))


def ky_don_hang_trong_cung_file(
    input_pdf: Path,
    output_file: Path,
    signer: Any,
    box: Tuple[int, int, int, int],
    anchor_keywords: Optional[Union[str, List[str]]] = None,
    doc_no_regex: Optional[str] = None,
    use_anchor_pos: bool = True,
    anchor_offset_pts: float = 65.0,
    reason: Optional[str] = None,
    location: Optional[str] = None,
    progress_callback: Optional[Callable[[int, int, str, str], None]] = None
) -> Dict[str, Any]:
    """
    Ký theo ĐƠN HÀNG NHIỀU TRANG nhưng GIỮ NGUYÊN 1 FILE PDF GỘP DUY NHẤT:
    - Tự động nhận diện từng đơn hàng (đơn 1 trang hoặc đơn nhiều trang) trong file.
    - Chỉ đóng chữ ký số đúng tại TRANG CUỐI của mỗi đơn hàng (bỏ qua các trang giữa bảng hàng).
    - Tự động đặt khung chữ ký ngay dưới cụm 'Đại diện bên giao' nếu bật use_anchor_pos.
    """
    analysis = phan_tich_don_hang_trong_pdf(
        input_pdf=input_pdf,
        anchor_keywords=anchor_keywords,
        doc_no_regex=doc_no_regex
    )
    orders = analysis["orders"]
    total_orders = len(orders)

    output_file.parent.mkdir(parents=True, exist_ok=True)
    log_csv_path = output_file.parent / "log_ky_so.csv"
    file_exists = log_csv_path.exists()

    cur_input = input_pdf
    temp_step_files: List[Path] = []
    success_count = 0
    fail_count = 0

    try:
        with open(log_csv_path, "a", newline="", encoding="utf-8-sig") as csv_file:
            writer = csv.writer(csv_file)
            if not file_exists:
                writer.writerow(["thoi_gian", "stt_don", "ma_don", "khoang_trang", "trang_ky", "vi_tri", "ket_qua", "ghi_chu"])

            for idx, od in enumerate(orders):
                step_num = idx + 1
                doc_label = od["doc_no"] or f"Don_{step_num:03d}"
                display_item = f"{doc_label} ({od['page_range_label']} → Ký Tr.{od['sign_page_num']})"
                timestamp_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                if use_anchor_pos and od["anchor_found"] and od["anchor_rect_fitz"]:
                    order_box = tinh_box_theo_diem_neo(
                        anchor_rect_fitz=od["anchor_rect_fitz"],
                        page_w=od["page_width_pts"],
                        page_h=od["page_height_pts"],
                        default_box=box,
                        offset_below_pts=anchor_offset_pts
                    )
                    pos_note = f"Theo '{od['anchor_keyword']}'"
                else:
                    order_box = box
                    pos_note = "Khung cố định"

                step_out = output_file.parent / f"{output_file.stem}_order_step_{idx}.tmp.pdf"
                temp_step_files.append(step_out)

                try:
                    ky_mot_file(
                        input_file=cur_input,
                        output_file=step_out,
                        signer=signer,
                        box=order_box,
                        page_index=od["sign_page"],
                        field_prefix=f"Sig_Don{step_num}",
                        reason=reason,
                        location=location
                    )
                    cur_input = step_out
                    success_count += 1
                    if progress_callback:
                        progress_callback(step_num, total_orders, display_item, f"OK ({pos_note})")
                    writer.writerow([timestamp_str, step_num, doc_label, od["page_range_label"], od["sign_page_num"], pos_note, "OK", "Ký thành công"])
                except Exception as exc:
                    fail_count += 1
                    err_msg = str(exc)
                    if progress_callback:
                        progress_callback(step_num, total_orders, display_item, f"ERROR: {err_msg}")
                    writer.writerow([timestamp_str, step_num, doc_label, od["page_range_label"], od["sign_page_num"], pos_note, "LOI", err_msg])
                csv_file.flush()

        if cur_input != input_pdf and cur_input.exists():
            if output_file.exists():
                output_file.unlink()
            cur_input.rename(output_file)
            if cur_input in temp_step_files:
                temp_step_files.remove(cur_input)

    finally:
        for tmp_f in temp_step_files:
            if tmp_f.exists():
                try:
                    tmp_f.unlink()
                except OSError:
                    pass

    return {
        "total": total_orders,
        "success": success_count,
        "failed": fail_count,
        "skipped": 0,
        "orders_detected": total_orders,
        "scanned_pages": analysis["scanned_pages"],
        "output_file": str(output_file),
        "output_dir": str(output_file.parent),
        "log_path": str(log_csv_path),
    }


def tach_va_ky_theo_don_hang(
    input_pdf: Path,
    out_dir: Path,
    orders_dir: Path,
    signer: Any,
    box: Tuple[int, int, int, int],
    anchor_keywords: Optional[Union[str, List[str]]] = None,
    doc_no_regex: Optional[str] = None,
    use_anchor_pos: bool = True,
    anchor_offset_pts: float = 65.0,
    reason: Optional[str] = None,
    location: Optional[str] = None,
    progress_callback: Optional[Callable[[int, int, str, str], None]] = None
) -> Dict[str, Any]:
    """
    Tách file PDF gộp thành TỪNG FILE ĐƠN HÀNG HOÀN CHỈNH (đơn 1 trang -> file 1 trang;
    đơn 3 trang -> file 3 trang) rồi ký đúng 1 chữ ký số tại TRANG CUỐI của từng đơn hàng.
    """
    analysis = phan_tich_don_hang_trong_pdf(
        input_pdf=input_pdf,
        anchor_keywords=anchor_keywords,
        doc_no_regex=doc_no_regex
    )
    orders = analysis["orders"]
    total_orders = len(orders)

    out_dir.mkdir(parents=True, exist_ok=True)
    orders_dir.mkdir(parents=True, exist_ok=True)
    log_csv_path = out_dir / "log_ky_so.csv"
    file_exists = log_csv_path.exists()

    reader = PdfReader(str(input_pdf))
    success_count = 0
    fail_count = 0
    skipped_count = 0

    with open(log_csv_path, "a", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.writer(csv_file)
        if not file_exists:
            writer.writerow(["thoi_gian", "stt_don", "ma_don", "khoang_trang", "file", "vi_tri", "ket_qua", "ghi_chu"])

        for idx, od in enumerate(orders):
            step_num = idx + 1
            p_start = od["pages"][0] + 1
            p_end = od["pages"][-1] + 1
            page_tag = f"P{p_start}" if p_start == p_end else f"P{p_start}-{p_end}"
            doc_no = od["doc_no"]
            filename = f"{step_num:04d}_{doc_no}.pdf" if doc_no else f"{step_num:04d}_{page_tag}.pdf"

            raw_order_path = orders_dir / filename
            signed_order_path = out_dir / filename
            timestamp_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            if signed_order_path.exists():
                skipped_count += 1
                if progress_callback:
                    progress_callback(step_num, total_orders, f"{filename} ({od['page_range_label']})", "SKIPPED")
                writer.writerow([timestamp_str, step_num, doc_no, od["page_range_label"], filename, "-", "SKIPPED", "File đã tồn tại"])
                csv_file.flush()
                continue

            # Gom đủ các trang thuộc đơn hàng này vào 1 file PDF độc lập
            order_writer = PdfWriter()
            for p_idx in od["pages"]:
                order_writer.add_page(reader.pages[p_idx])
            with open(raw_order_path, "wb") as f_out:
                order_writer.write(f_out)

            # Trang ký bên trong file đơn hàng vừa tách (relative index)
            local_sign_idx = od["pages"].index(od["sign_page"]) if od["sign_page"] in od["pages"] else (len(od["pages"]) - 1)

            if use_anchor_pos and od["anchor_found"] and od["anchor_rect_fitz"]:
                order_box = tinh_box_theo_diem_neo(
                    anchor_rect_fitz=od["anchor_rect_fitz"],
                    page_w=od["page_width_pts"],
                    page_h=od["page_height_pts"],
                    default_box=box,
                    offset_below_pts=anchor_offset_pts
                )
                pos_note = f"Theo '{od['anchor_keyword']}'"
            else:
                order_box = box
                pos_note = "Khung cố định"

            try:
                ky_mot_file(
                    input_file=raw_order_path,
                    output_file=signed_order_path,
                    signer=signer,
                    box=order_box,
                    page_index=local_sign_idx,
                    field_prefix="Signature_KTT",
                    reason=reason,
                    location=location
                )
                success_count += 1
                if progress_callback:
                    progress_callback(step_num, total_orders, f"{filename} ({od['page_range_label']})", f"OK ({pos_note})")
                writer.writerow([timestamp_str, step_num, doc_no, od["page_range_label"], filename, pos_note, "OK", "Ký số thành công"])
            except Exception as exc:
                fail_count += 1
                err_msg = str(exc)
                if progress_callback:
                    progress_callback(step_num, total_orders, f"{filename} ({od['page_range_label']})", f"ERROR: {err_msg}")
                writer.writerow([timestamp_str, step_num, doc_no, od["page_range_label"], filename, pos_note, "LOI", err_msg])

            csv_file.flush()

    return {
        "total": total_orders,
        "success": success_count,
        "failed": fail_count,
        "skipped": skipped_count,
        "orders_detected": total_orders,
        "scanned_pages": analysis["scanned_pages"],
        "output_dir": str(out_dir),
        "log_path": str(log_csv_path),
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
