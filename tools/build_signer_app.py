# -*- coding: utf-8 -*-
"""
Kịch bản tự động đóng gói ứng dụng Ký Số Hàng Loạt (Windows Desktop Standalone .EXE)
Dự án: KTT Document & Signature Management
Tuân thủ:
- Zero Hardcoding Policy: Đường dẫn động tuyệt đối dựa theo BASE_DIR.
- Kiểm tra bảo mật (Release Gate) trước khi đóng gói.
- Đóng gói PyInstaller thành tệp thực thi .exe độc lập cho máy tính Windows kế toán/kho.
"""

import sys
import shutil
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def check_security_gate() -> bool:
    """Chạy scan_source.py để đảm bảo không lọt bí mật, token hay vi phạm bảo mật."""
    scan_script = BASE_DIR / "tools" / "scan_source.py"
    if scan_script.exists():
        print("[*] Đang chạy kiểm tra an ninh nguồn (Security Gate)...")
        res = subprocess.run([sys.executable, str(scan_script)], capture_output=True, text=True)
        if res.returncode != 0:
            print(f"[!] Cảnh báo an ninh:\n{res.stdout}\n{res.stderr}")
            return False
        print("[✓] An ninh nguồn đạt chuẩn 100%.")
    return True


def build_app(one_file: bool = True, app_name: str = "KTT_KySoChungTu_v1.1"):
    """Thực hiện đóng gói ứng dụng qua PyInstaller."""
    try:
        import PyInstaller.__main__
    except ImportError:
        print("[!] Lỗi: Chưa cài đặt pyinstaller. Hãy chạy: pip install pyinstaller")
        sys.exit(1)

    if not check_security_gate():
        print("[!] Không vượt qua cổng an ninh nguồn. Huỷ quá trình đóng gói.")
        sys.exit(1)

    entry_point = BASE_DIR / "tools" / "app_ky_so_ui.py"
    ui_dir = BASE_DIR / "tools" / "ui"
    fonts_dir = BASE_DIR / "tools" / "fonts"
    montserrat_css = BASE_DIR / "tools" / "montserrat_embedded.css"
    dist_dir = BASE_DIR / "output" / "build"
    work_dir = BASE_DIR / "runs" / "pyinstaller_cache"

    dist_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    target_exe = dist_dir / f"{app_name}.exe"
    if one_file and target_exe.exists():
        try:
            with open(target_exe, "r+b"):
                pass
        except PermissionError:
            print(f"[!] Lỗi: File '{target_exe}' đang được mở. Vui lòng đóng ứng dụng trước khi build lại.")
            sys.exit(1)

    print(f"[*] Bắt đầu đóng gói ứng dụng KTT Signer ({app_name})...")
    print(f"- Điểm vào: {entry_point}")
    print(f"- Thư mục xuất bản: {dist_dir}")

    pyinstaller_args = [
        str(entry_point),
        f"--name={app_name}",
        "--windowed",                 # Ẩn cửa sổ cmd đen
        "--clean",
        "--noconfirm",
        f"--distpath={dist_dir}",
        f"--workpath={work_dir}",
        f"--add-data={ui_dir};tools/ui",
        f"--add-data={fonts_dir};tools/fonts",
        *( [f"--add-data={montserrat_css};tools"] if montserrat_css.exists() else [] ),
        "--hidden-import=pypdf",
        "--hidden-import=pyhanko",
        "--hidden-import=fitz",
        "--hidden-import=webview",
        "--hidden-import=pkcs11",
        "--hidden-import=cryptography",
        "--hidden-import=fpdf",
        "--exclude-module=sqlalchemy",
        "--exclude-module=pandas",
        "--exclude-module=xgboost",
        "--exclude-module=pydantic",
        "--exclude-module=pydantic_core",
        "--exclude-module=fastapi",
        "--exclude-module=starlette",
        "--exclude-module=scipy",
        "--exclude-module=sklearn",
        "--exclude-module=openpyxl",
        "--exclude-module=jpype",
        "--exclude-module=mpxj"
    ]

    if one_file:
        pyinstaller_args.append("--onefile")
    else:
        pyinstaller_args.append("--onedir")

    PyInstaller.__main__.run(pyinstaller_args)

    print("\n" + "="*50)
    print("[✓] ĐÓNG GÓI THÀNH CÔNG BẢN PHÁT HÀNH WINDOWS!")
    print(f"- File ứng dụng: {dist_dir / (app_name + '.exe')}")
    print("="*50 + "\n")


if __name__ == "__main__":
    is_onefile = "--dir" not in sys.argv
    build_app(one_file=is_onefile)
