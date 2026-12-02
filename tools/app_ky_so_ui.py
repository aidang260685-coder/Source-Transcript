# -*- coding: utf-8 -*-
"""
Bộ điều khiển Giao diện Người dùng Ký Số Hàng Loạt (PyWebView + Edge WebView2)
Hỗ trợ:
1. Chạy an toàn với quyền Administrator (Cấu hình WebView2 User Data & --no-sandbox).
2. Tự động nhận diện tài nguyên đóng gói qua sys._MEIPASS.
3. Xuất file đầu ra cạnh file .exe khi chạy bản đóng gói.
4. Bắt lỗi và hiển thị thông báo hộp thoại Windows native khi xảy ra sự cố.
Tuân thủ:
- Zero Hardcoding Policy: Sử dụng đường dẫn tương đối qua BASE_DIR và sys.executable.
- Chuẩn UI/UX Kiên Thành Tín: Montserrat, 8pt Grid, Primary #1A56DB.
"""

import os
import sys
import json
import base64
import ctypes
import traceback
from pathlib import Path
from typing import Optional, Dict, Any, List

# Cấu hình biến môi trường WebView2 trước khi import bất kỳ thư viện webview nào
# Fix lỗi Edge WebView2 từ chối chạy hoặc bị chặn sandbox khi chạy bằng quyền Administrator
try:
    local_app_data = os.environ.get(
        "LOCALAPPDATA",
        os.environ.get("TEMP", str(Path.home() / "AppData" / "Local"))
    )
    wv2_user_data = Path(local_app_data) / "KTT_KySoChungTu" / "WebView2_Profile"
    wv2_user_data.mkdir(parents=True, exist_ok=True)
    os.environ["WEBVIEW2_USER_DATA_FOLDER"] = str(wv2_user_data)
    os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = "--no-sandbox --disable-gpu-sandbox --disable-features=RendererCodeIntegrity"
except Exception:
    pass

import fitz  # PyMuPDF
import webview

# Xác định BASE_DIR và thư mục chạy
if getattr(sys, 'frozen', False):
    EXE_DIR = Path(sys.executable).parent
    BUNDLE_DIR = Path(sys._MEIPASS) if hasattr(sys, '_MEIPASS') else EXE_DIR
else:
    EXE_DIR = Path(__file__).resolve().parent.parent
    BUNDLE_DIR = EXE_DIR

BASE_DIR = BUNDLE_DIR
sys.path.insert(0, str(BASE_DIR / "tools"))

from ky_so_tung_trang import (
    tim_driver_pkcs11_windows,
    thu_thap_file_pdf_tu_thu_muc,
    liet_ke_chung_thu,
    tao_signer_pfx,
    tao_signer_pkcs11,
    parse_box_coordinates,
    thuc_hien_ky_hang_loat,
    ky_file_nhieu_trang,
    ky_danh_sach_nhieu_file,
    phan_tich_don_hang_trong_pdf,
    ky_don_hang_trong_cung_file,
    tach_va_ky_theo_don_hang,
    HAS_PKCS11
)


def _get_dialog_type(kind: str):
    """Tương thích cả pywebview v4/v5 (OPEN_DIALOG/FOLDER_DIALOG) và v6+ (FileDialog)."""
    file_dialog_enum = getattr(webview, "FileDialog", None)
    if kind == "folder":
        if file_dialog_enum is not None and hasattr(file_dialog_enum, "FOLDER"):
            return file_dialog_enum.FOLDER
        return webview.FOLDER_DIALOG
    if file_dialog_enum is not None and hasattr(file_dialog_enum, "OPEN"):
        return file_dialog_enum.OPEN
    return webview.OPEN_DIALOG


def _detect_paper_size_label(width_pts: float, height_pts: float) -> str:
    """Nhận diện khổ giấy ISO chuẩn (A5..A0, Letter) kèm hướng Dọc/Ngang từ kích thước point."""
    short_side = min(width_pts, height_pts)
    long_side = max(width_pts, height_pts)
    orientation = "Ngang" if width_pts > height_pts else "Dọc"

    iso_sizes = [
        ("A5", 420, 595),
        ("A4", 595, 842),
        ("Letter", 612, 792),
        ("A3", 842, 1191),
        ("A2", 1191, 1684),
        ("A1", 1684, 2384),
        ("A0", 2384, 3370),
    ]
    for name, s, l in iso_sizes:
        if abs(short_side - s) <= 25 and abs(long_side - l) <= 30:
            return f"{name} {orientation}"
    return f"Khổ {round(width_pts)}×{round(height_pts)}pt"


def _render_pdf_page_preview(pdf_path: Path, page_index: int = 0) -> Dict[str, Any]:
    """
    Render một trang PDF sang PNG base64 kèm kích thước point để xem trước trên UI.
    Tự động giới hạn cạnh dài nhất <= 1400px để hỗ trợ mượt các khổ lớn (A3, A2, A1, A0) không tràn RAM.
    """
    doc = fitz.open(str(pdf_path))
    try:
        total_pages = len(doc)
        if total_pages == 0:
            raise ValueError("File PDF không có trang nào.")
        safe_idx = max(0, min(page_index, total_pages - 1))
        page = doc.load_page(safe_idx)
        rect = page.rect
        width_pts = max(1, round(rect.width))
        height_pts = max(1, round(rect.height))
        rotation = int(page.rotation or 0) % 360

        max_side_pts = max(float(rect.width), float(rect.height), 1.0)
        max_preview_px = 1400.0
        scale = min(130.0 / 72.0, max_preview_px / max_side_pts)
        scale = max(0.15, scale)

        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        png_bytes = pix.tobytes("png")
        b64_str = "data:image/png;base64," + base64.b64encode(png_bytes).decode("utf-8")
        return {
            "total_pages": total_pages,
            "page_index": safe_idx,
            "width_pts": width_pts,
            "height_pts": height_pts,
            "img_width": pix.width,
            "img_height": pix.height,
            "rotation": rotation,
            "paper_size": _detect_paper_size_label(width_pts, height_pts),
            "preview_base64": b64_str
        }
    finally:
        doc.close()


def show_native_message(title: str, message: str, is_error: bool = True):
    """Hiển thị hộp thoại thông báo Windows native (MessageBoxW) để không bị nuốt lỗi."""
    icon_flag = 0x10 if is_error else 0x40  # MB_ICONERROR vs MB_ICONINFORMATION
    try:
        ctypes.windll.user32.MessageBoxW(0, message, title, icon_flag | 0x0)
    except Exception:
        print(f"[{title}] {message}", file=sys.stderr)


def _get_embedded_fonts_css() -> str:
    """Đọc CSS nhúng font Montserrat offline (Latin + Tiếng Việt) nếu tồn tại."""
    font_css_candidates = [
        BUNDLE_DIR / "tools" / "montserrat_embedded.css",
        EXE_DIR / "tools" / "montserrat_embedded.css",
        Path(__file__).resolve().parent / "montserrat_embedded.css"
    ]
    for p in font_css_candidates:
        if p.exists():
            try:
                return p.read_text(encoding="utf-8")
            except OSError:
                pass
    return ""


def get_html_content() -> str:
    """Nạp nội dung index.html từ bộ nhớ hoặc từ gói PyInstaller và nhúng font Montserrat."""
    potential_paths = [
        BUNDLE_DIR / "tools" / "ui" / "index.html",
        EXE_DIR / "tools" / "ui" / "index.html",
        Path(__file__).resolve().parent / "ui" / "index.html"
    ]
    for p in potential_paths:
        if p.exists():
            html = p.read_text(encoding="utf-8")
            embedded_css = _get_embedded_fonts_css()
            if embedded_css and "/* __KTT_EMBEDDED_FONTS__ */" in html:
                html = html.replace("/* __KTT_EMBEDDED_FONTS__ */", embedded_css)
            return html

    raise FileNotFoundError("Không tìm thấy file giao diện 'tools/ui/index.html'. Vui lòng kiểm tra bản cài đặt.")


class SignerJsApi:
    """API Cầu nối giao tiếp hai chiều giữa Python Backend và JavaScript Frontend."""

    def __init__(self):
        self._window: Optional[webview.Window] = None
        # Luôn lưu file đã ký ngay cạnh file .exe để nhân viên dễ tìm
        self.output_dir = EXE_DIR / "output" / "signed"
        self.pages_dir = EXE_DIR / "output" / "pages"
        self.log_csv_path = self.output_dir / "log_ky_so.csv"

    def set_window(self, window: webview.Window):
        self._window = window

    def get_app_config(self) -> Dict[str, Any]:
        """Trả về cấu hình mặc định của ứng dụng cho giao diện."""
        return {
            "output_dir": str(self.output_dir),
            "log_csv_path": str(self.log_csv_path)
        }

    def _build_files_payload(
        self,
        file_paths: List[Path],
        source_type: str = "files",
        folder_path: Optional[Path] = None,
        include_subfolders: bool = False
    ) -> Dict[str, Any]:
        """Tổng hợp thông tin danh sách file PDF và ảnh preview trang đầu."""
        first_pdf = file_paths[0]
        preview = _render_pdf_page_preview(first_pdf, page_index=0)

        files_info = []
        total_size = 0
        for f in file_paths:
            f_size = f.stat().st_size if f.exists() else 0
            total_size += f_size
            rel_name = f.name
            if folder_path is not None:
                try:
                    rel_name = str(f.resolve().relative_to(folder_path.resolve())).replace("\\", "/")
                except ValueError:
                    rel_name = f.name
            files_info.append({
                "path": str(f),
                "name": rel_name,
                "size": f_size
            })

        return {
            "source_type": source_type,
            "folder_path": str(folder_path) if folder_path else "",
            "include_subfolders": include_subfolders,
            "count": len(file_paths),
            "total_size": total_size,
            "files": files_info,
            "first_path": str(first_pdf),
            "first_name": files_info[0]["name"],
            "first_pages": preview["total_pages"],
            "page_index": preview["page_index"],
            "width_pts": preview["width_pts"],
            "height_pts": preview["height_pts"],
            "img_width": preview["img_width"],
            "img_height": preview["img_height"],
            "rotation": preview["rotation"],
            "paper_size": preview["paper_size"],
            "preview_base64": preview["preview_base64"]
        }

    def select_pdf_files(self) -> Dict[str, Any]:
        """Mở hộp thoại cho phép chọn 1 hoặc NHIỀU file PDF cùng lúc trên Windows."""
        if not self._window:
            return {}
        file_types = ('Tệp PDF (*.pdf)',)
        result = self._window.create_file_dialog(
            _get_dialog_type("open"),
            allow_multiple=True,
            file_types=file_types
        )
        if not result or len(result) == 0:
            return {}

        file_paths = [Path(p) for p in result]
        try:
            return self._build_files_payload(file_paths, source_type="files")
        except Exception as e:
            return {"error": f"Không thể đọc file PDF: {str(e)}"}

    def select_pdf_folder(self, include_subfolders: bool = False) -> Dict[str, Any]:
        """Mở hộp thoại chọn THƯ MỤC (Folder) chứa các file PDF cần ký hàng loạt."""
        if not self._window:
            return {}
        result = self._window.create_file_dialog(
            _get_dialog_type("folder"),
            allow_multiple=False
        )
        if not result or len(result) == 0:
            return {}

        folder_path = Path(result[0])
        return self.scan_pdf_folder(str(folder_path), include_subfolders=include_subfolders)

    def scan_pdf_folder(self, folder_path: str, include_subfolders: bool = False) -> Dict[str, Any]:
        """Quét danh sách file PDF trong thư mục đã chọn (có hỗ trợ quét thư mục con)."""
        if not folder_path:
            return {}
        folder = Path(folder_path)
        try:
            pdf_files = thu_thap_file_pdf_tu_thu_muc(
                folder_path=folder,
                recursive=bool(include_subfolders),
                exclude_dirs=[self.output_dir, self.pages_dir]
            )
            if not pdf_files:
                return {
                    "empty": True,
                    "folder_path": str(folder),
                    "include_subfolders": bool(include_subfolders),
                    "error": (
                        f"Không tìm thấy tệp PDF nào trong thư mục:\n{folder}"
                        + ("" if include_subfolders else "\n(Gợi ý: thử bật 'Quét cả thư mục con' nếu file nằm ở thư mục bên trong.)")
                    )
                }
            return self._build_files_payload(
                pdf_files,
                source_type="folder",
                folder_path=folder,
                include_subfolders=bool(include_subfolders)
            )
        except Exception as e:
            return {"error": f"Không thể quét thư mục PDF: {str(e)}"}

    def get_pdf_page_preview(self, pdf_path: str, page_index: int = 0) -> Dict[str, Any]:
        """Render một trang bất kỳ của file PDF mẫu để xem trước vùng ký."""
        if not pdf_path:
            return {"error": "Chưa có đường dẫn file PDF."}
        try:
            return _render_pdf_page_preview(Path(pdf_path), page_index=int(page_index))
        except Exception as e:
            return {"error": f"Không thể hiển thị trang PDF: {str(e)}"}

    def select_output_folder(self) -> Dict[str, Any]:
        """Mở hộp thoại chọn thư mục lưu kết quả file PDF đã ký."""
        if not self._window:
            return {}
        result = self._window.create_file_dialog(
            _get_dialog_type("folder"),
            allow_multiple=False
        )
        if not result or len(result) == 0:
            return {}
        chosen = Path(result[0])
        self.output_dir = chosen
        self.log_csv_path = self.output_dir / "log_ky_so.csv"
        return {
            "output_dir": str(self.output_dir),
            "log_csv_path": str(self.log_csv_path)
        }

    def select_dll_file(self) -> str:
        """Mở hộp thoại chọn file driver PKCS#11 (.dll) thủ công."""
        if not self._window:
            return ""
        file_types = ('Driver PKCS#11 (*.dll)', 'Mọi tệp (*.*)')
        result = self._window.create_file_dialog(
            _get_dialog_type("open"),
            allow_multiple=False,
            file_types=file_types
        )
        return str(result[0]) if result else ""

    def select_pfx_file(self) -> str:
        """Mở hộp thoại chọn file chứng thư thử nghiệm .pfx / .p12."""
        if not self._window:
            return ""
        file_types = ('Chứng thư số (*.pfx;*.p12)', 'Mọi tệp (*.*)')
        result = self._window.create_file_dialog(
            _get_dialog_type("open"),
            allow_multiple=False,
            file_types=file_types
        )
        return str(result[0]) if result else ""

    def get_token_status(self) -> Dict[str, Any]:
        """Tự động kiểm tra trạng thái driver PKCS#11 và thiết bị USB Token đang cắm."""
        dlls = tim_driver_pkcs11_windows()
        if not dlls:
            return {
                "detected": False,
                "token_connected": False,
                "token_label": "",
                "cert_label": "",
                "certs": [],
                "dll_path": "",
                "dll_name": "",
                "has_pkcs11": HAS_PKCS11
            }

        selected_dll = Path(dlls[0])
        token_connected = False
        token_label = ""
        cert_label = ""
        public_certs: List[Dict[str, Any]] = []

        if HAS_PKCS11:
            for candidate in dlls:
                try:
                    certs = liet_ke_chung_thu(candidate, pin=None)
                    if certs:
                        selected_dll = Path(candidate)
                        token_connected = True
                        token_label = str(certs[0].get("token_label") or "")
                        public_certs = certs
                        valid_cert = next(
                            (
                                c for c in certs
                                if c.get("cert_label")
                                and not str(c.get("cert_label")).startswith("Lỗi đọc token")
                            ),
                            None
                        )
                        if valid_cert:
                            cert_label = str(valid_cert["cert_label"])
                        break
                except Exception:
                    continue

        return {
            "detected": True,
            "token_connected": token_connected,
            "token_label": token_label,
            "cert_label": cert_label,
            "certs": public_certs,
            "dll_path": str(selected_dll),
            "dll_name": selected_dll.name,
            "has_pkcs11": HAS_PKCS11
        }

    def detect_certs(self, dll_path: str, pin: str) -> Dict[str, Any]:
        """Đọc danh sách nhãn chứng thư từ USB Token."""
        try:
            certs = liet_ke_chung_thu(dll_path, pin)
            return {"success": True, "certs": certs}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def scan_pdf_orders(
        self,
        pdf_path: str,
        anchor_keywords: str = "",
        doc_no_regex: str = ""
    ) -> Dict[str, Any]:
        """Quét trước danh sách đơn hàng (1 trang & nhiều trang) trong 1 file PDF gộp."""
        if not pdf_path:
            return {"success": False, "error": "Chưa chọn file PDF để quét đơn hàng."}
        try:
            res = phan_tich_don_hang_trong_pdf(
                input_pdf=Path(pdf_path),
                anchor_keywords=anchor_keywords or None,
                doc_no_regex=doc_no_regex or None
            )
            return {"success": True, **res}
        except Exception as e:
            return {"success": False, "error": f"Lỗi quét đơn hàng: {str(e)}"}

    def start_signing(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Thực thi tiến trình ký số lô theo chế độ người dùng lựa chọn."""
        file_paths = [Path(p) for p in payload.get("file_paths", [])]
        if not file_paths:
            single_p = payload.get("pdf_path")
            if single_p:
                file_paths = [Path(single_p)]

        if not file_paths:
            return {"error": "Chưa chọn file PDF nào để ký."}

        workflow = payload.get("workflow", "split_misa")
        pages_target = payload.get("pages_target", "all")
        custom_pages = (payload.get("custom_pages") or "").strip()
        if workflow != "split_misa" and pages_target == "custom":
            if not custom_pages:
                return {"error": "Vui lòng nhập số trang cần ký (VD: 1, 2 hoặc 1-2 hoặc 1, 10)."}
            effective_pages_target = custom_pages
        else:
            effective_pages_target = pages_target
        mode = payload.get("mode", "token")
        box_str = payload.get("box", "380,40,570,120")
        name_regex = payload.get("name_regex") or r"Số[: ]+(\S+)"
        limit = int(payload.get("limit", 0))
        base_folder_str = (payload.get("folder_path") or "").strip()
        base_input_dir = Path(base_folder_str) if base_folder_str else None
        preserve_structure = bool(payload.get("preserve_structure", True))

        custom_out_dir = (payload.get("output_dir") or "").strip()
        if custom_out_dir:
            self.output_dir = Path(custom_out_dir)
            self.log_csv_path = self.output_dir / "log_ky_so.csv"

        try:
            box = parse_box_coordinates(box_str)
        except Exception as e:
            return {"error": f"Toạ độ vùng ký không hợp lệ: {str(e)}"}

        try:
            if mode == "pfx":
                pfx_path = payload.get("pfx_path", "")
                pfx_pass = payload.get("pfx_pass", "")
                if not pfx_path or not Path(pfx_path).exists():
                    return {"error": "File .pfx không tồn tại."}
                signer = tao_signer_pfx(pfx_path, pfx_pass)
            else:
                dll_path = payload.get("dll_path", "")
                pin = payload.get("token_pin", "")
                cert_label = payload.get("cert_label", "")
                if not dll_path or not pin:
                    return {"error": "Vui lòng nhập đường dẫn DLL và mã PIN token."}
                if not cert_label:
                    return {"error": "Vui lòng nhập hoặc bấm 'Đọc Token' để chọn nhãn chứng thư (Cert Label)."}
                signer = tao_signer_pkcs11(dll_path=dll_path, pin=pin, cert_label=cert_label)
        except Exception as e:
            return {"error": f"Lỗi khởi tạo Chữ ký số: {str(e)}"}

        def progress_cb(cur, total, filename, status):
            if self._window:
                doc_no = ""
                base_name = Path(filename).name
                if "_" in base_name and workflow == "split_misa":
                    parts = base_name.replace(".pdf", "").split("_", 1)
                    if len(parts) > 1:
                        doc_no = parts[1]

                status_code = "OK"
                note = status if status not in ("OK", "SKIPPED") else ""
                if status == "SKIPPED":
                    status_code = "SKIPPED"
                    note = "Đã có sẵn"
                elif "ERROR" in status:
                    status_code = "LOI"
                    note = status.replace("ERROR:", "").strip()

                js_code = (
                    f"window.onProgressUpdate("
                    f"{int(cur)}, {int(total)}, "
                    f"{json.dumps(str(filename), ensure_ascii=False)}, "
                    f"{json.dumps(str(doc_no), ensure_ascii=False)}, "
                    f"{json.dumps(str(status_code), ensure_ascii=False)}, "
                    f"{json.dumps(str(note), ensure_ascii=False)});"
                )
                try:
                    self._window.evaluate_js(js_code)
                except Exception:
                    pass

        try:
            if workflow == "orders_same_file":
                target_f = file_paths[0]
                out_f = self.output_dir / target_f.name
                stats = ky_don_hang_trong_cung_file(
                    input_pdf=target_f,
                    output_file=out_f,
                    signer=signer,
                    box=box,
                    anchor_keywords=(payload.get("order_anchor_keywords") or "").strip() or None,
                    doc_no_regex=(payload.get("order_doc_regex") or "").strip() or None,
                    use_anchor_pos=bool(payload.get("use_anchor_pos", True)),
                    anchor_offset_pts=float(payload.get("anchor_offset_pts", 65.0) or 0.0),
                    progress_callback=progress_cb
                )
            elif workflow == "orders_split":
                target_f = file_paths[0]
                stats = tach_va_ky_theo_don_hang(
                    input_pdf=target_f,
                    out_dir=self.output_dir,
                    orders_dir=self.pages_dir,
                    signer=signer,
                    box=box,
                    anchor_keywords=(payload.get("order_anchor_keywords") or "").strip() or None,
                    doc_no_regex=(payload.get("order_doc_regex") or "").strip() or None,
                    use_anchor_pos=bool(payload.get("use_anchor_pos", True)),
                    anchor_offset_pts=float(payload.get("anchor_offset_pts", 65.0) or 0.0),
                    progress_callback=progress_cb
                )
            elif workflow == "batch_files":
                stats = ky_danh_sach_nhieu_file(
                    file_paths=file_paths,
                    out_dir=self.output_dir,
                    signer=signer,
                    box=box,
                    pages_target=effective_pages_target,
                    progress_callback=progress_cb,
                    base_input_dir=base_input_dir,
                    preserve_structure=preserve_structure
                )
            elif workflow == "multi_pages":
                target_f = file_paths[0]
                out_f = self.output_dir / target_f.name
                self.output_dir.mkdir(parents=True, exist_ok=True)
                pages_cnt = ky_file_nhieu_trang(
                    input_file=target_f,
                    output_file=out_f,
                    signer=signer,
                    box=box,
                    pages_target=effective_pages_target
                )
                progress_cb(1, 1, target_f.name, f"OK ({pages_cnt} trang)")
                stats = {
                    "total": 1,
                    "success": 1,
                    "failed": 0,
                    "skipped": 0,
                    "pages_signed": pages_cnt,
                    "output_dir": str(self.output_dir),
                    "log_path": str(self.log_csv_path)
                }
            else:
                stats = thuc_hien_ky_hang_loat(
                    input_pdf=file_paths[0],
                    out_dir=self.output_dir,
                    pages_dir=self.pages_dir,
                    signer=signer,
                    box=box,
                    name_regex=name_regex,
                    limit=limit,
                    progress_callback=progress_cb,
                    selected_pages=custom_pages or None
                )
            return stats
        except Exception as e:
            return {"error": f"Lỗi trong quá trình ký lô: {str(e)}"}
        finally:
            pkcs11_sess = getattr(signer, "pkcs11_session", None)
            if pkcs11_sess is not None:
                try:
                    pkcs11_sess.close()
                except Exception:
                    pass

    def open_output_dir(self):
        """Mở thư mục chứa các file đã ký trên Windows Explorer."""
        self.output_dir.mkdir(parents=True, exist_ok=True)
        os.startfile(str(self.output_dir))

    def open_log_csv(self):
        """Mở file nhật ký CSV bằng Excel hoặc trình đọc mặc định."""
        if self.log_csv_path.exists():
            os.startfile(str(self.log_csv_path))
        else:
            self.open_output_dir()


def launch_app():
    """Khởi chạy ứng dụng PyWebView Windows với cơ chế bảo vệ chống crash khi chạy quyền Admin."""
    try:
        html_content = get_html_content()
    except Exception as err:
        show_native_message("KTT Signer - Lỗi Khởi Động", f"Không thể tải giao diện: {str(err)}")
        sys.exit(1)

    api = SignerJsApi()

    try:
        window = webview.create_window(
            title="Công Cụ Ký Số Hàng Loạt Từng Trang & Đa File PDF (KTT)",
            html=html_content,
            js_api=api,
            width=1320,
            height=850,
            min_size=(1024, 700),
            background_color="#F9FAFB"
        )
        api.set_window(window)

        # Khởi chạy Edge WebView2
        webview.start(debug=False)
    except Exception as exc:
        err_detail = traceback.format_exc()
        show_native_message(
            "KTT Signer - Lỗi WebView2",
            f"Không thể khởi động giao diện WebView2:\n{str(exc)}\n\nChi tiết:\n{err_detail[:400]}"
        )
        sys.exit(1)


if __name__ == "__main__":
    launch_app()
