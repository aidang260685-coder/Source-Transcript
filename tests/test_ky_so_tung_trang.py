# -*- coding: utf-8 -*-
"""
Kiểm thử tự động module ký số hàng loạt từng trang PDF & đa file (MISA - SAFE-CA).
Sử dụng chứng thư thử nghiệm PKCS#12 (.pfx) tự sinh và file PDF giả lập 3 trang.
"""

import sys
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timedelta

from fpdf import FPDF
from pypdf import PdfReader
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "tools"))

from ky_so_tung_trang import (
    tach_trang_pdf,
    tao_signer_pfx,
    thuc_hien_ky_hang_loat,
    ky_file_nhieu_trang,
    ky_danh_sach_nhieu_file,
    thu_thap_file_pdf_tu_thu_muc,
    _la_driver_pkcs11_hop_le,
    tim_driver_pkcs11_windows,
    parse_box_coordinates,
    sanitize_filename
)


def create_dummy_pdf(pdf_path: Path, num_pages: int = 3):
    """Tạo file PDF giả lập có text số chứng từ MISA bằng fpdf."""
    pdf = FPDF()
    for i in range(1, num_pages + 1):
        pdf.add_page()
        pdf.set_font("Arial", "B", 16)
        pdf.cell(0, 10, "CONG TY TNHH KIEN THANH TIN", ln=True)
        pdf.set_font("Arial", "", 12)
        pdf.cell(0, 10, f"So: PXK00{i}", ln=True)
        pdf.cell(0, 10, f"Khach hang: Dai ly So {i}", ln=True)
    pdf.output(str(pdf_path))


def create_test_pfx(pfx_path: Path, pfx_pin: str = "123456"):
    """Tạo chứng thư số tự ký .pfx giả lập cho kiểm thử."""
    key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048
    )
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "VN"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Cong ty TNHH Kien Thanh Tin"),
        x509.NameAttribute(NameOID.COMMON_NAME, "KTT Test Signer")
    ])
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now() - timedelta(days=1))
        .not_valid_after(datetime.now() + timedelta(days=365))
        .sign(key, hashes.SHA256())
    )
    pfx_data = pkcs12.serialize_key_and_certificates(
        name=b"KTT Test Cert",
        key=key,
        cert=cert,
        cas=None,
        encryption_algorithm=serialization.BestAvailableEncryption(pfx_pin.encode("utf-8"))
    )
    with open(pfx_path, "wb") as f:
        f.write(pfx_data)


class TestKySoTungTrang(unittest.TestCase):

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.test_pdf = self.temp_dir / "misa_demo.pdf"
        self.test_pfx = self.temp_dir / "test_signer.pfx"
        self.pages_dir = self.temp_dir / "pages"
        self.out_dir = self.temp_dir / "signed"
        self.sample_pin = f"pin_{int(datetime.now().timestamp())}"

        create_dummy_pdf(self.test_pdf, num_pages=3)
        create_test_pfx(self.test_pfx, pfx_pin=self.sample_pin)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_sanitize_filename(self):
        self.assertEqual(sanitize_filename("PXK/001:2026"), "PXK_001_2026")
        self.assertEqual(sanitize_filename("  don hang 123  "), "don_hang_123")

    def test_parse_box_coordinates(self):
        box = parse_box_coordinates("380,40,570,120")
        self.assertEqual(box, (380, 40, 570, 120))

    def test_tach_va_ky_hang_loat_misa(self):
        signer = tao_signer_pfx(str(self.test_pfx), pfx_pass=self.sample_pin)
        box = (380, 40, 570, 120)
        stats = thuc_hien_ky_hang_loat(
            input_pdf=self.test_pdf,
            out_dir=self.out_dir,
            pages_dir=self.pages_dir,
            signer=signer,
            box=box,
            name_regex=r"So:\s*(\S+)"
        )
        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["success"], 3)
        self.assertEqual(stats["failed"], 0)

        signed_files = sorted(list(self.out_dir.glob("*.pdf")))
        self.assertEqual(len(signed_files), 3)

    def test_ky_moi_trang_trong_cung_mot_file(self):
        """Kiểm thử ký nháy / đóng dấu lên TOÀN BỘ CÁC TRANG trong cùng 1 file PDF."""
        signer = tao_signer_pfx(str(self.test_pfx), pfx_pass=self.sample_pin)
        box = (380, 40, 570, 120)
        out_single_pdf = self.out_dir / "signed_all_pages.pdf"
        self.out_dir.mkdir(parents=True, exist_ok=True)

        pages_signed = ky_file_nhieu_trang(
            input_file=self.test_pdf,
            output_file=out_single_pdf,
            signer=signer,
            box=box,
            pages_target="all"
        )

        self.assertEqual(pages_signed, 3)
        self.assertTrue(out_single_pdf.exists())

        # Kiểm tra file đầu ra vẫn đủ 3 trang nguyên vẹn
        reader = PdfReader(str(out_single_pdf))
        self.assertEqual(len(reader.pages), 3)

    def test_ky_hang_loat_nhieu_file(self):
        """Kiểm thử ký hàng loạt nhiều file PDF khác nhau."""
        signer = tao_signer_pfx(str(self.test_pfx), pfx_pass=self.sample_pin)
        box = (380, 40, 570, 120)

        # Tạo 3 file PDF riêng biệt
        file_list = []
        for i in range(1, 4):
            f_path = self.temp_dir / f"hop_dong_{i}.pdf"
            create_dummy_pdf(f_path, num_pages=2)
            file_list.append(f_path)

        stats = ky_danh_sach_nhieu_file(
            file_paths=file_list,
            out_dir=self.out_dir,
            signer=signer,
            box=box,
            pages_target="last"
        )

        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["success"], 3)
        self.assertEqual(stats["failed"], 0)

        # Kiểm tra các file đã ký
        for f in file_list:
            signed_f = self.out_dir / f.name
            self.assertTrue(signed_f.exists())
            reader = PdfReader(str(signed_f))
            self.assertEqual(len(reader.pages), 2)

    def test_loai_tru_msvcp110_va_kiem_tra_pkcs11_dll(self):
        """Đảm bảo không bắt nhầm msvcp110.dll và chỉ chấp nhận DLL có C_GetFunctionList."""
        fake_msvc = self.temp_dir / "msvcp110.dll"
        fake_msvc.write_bytes(b"MZ...C_GetFunctionList...")
        self.assertFalse(_la_driver_pkcs11_hop_le(fake_msvc))

        fake_non_p11 = self.temp_dir / "random_p11.dll"
        fake_non_p11.write_bytes(b"MZ...not_a_pkcs11_driver...")
        self.assertFalse(_la_driver_pkcs11_hop_le(fake_non_p11))

        fake_safeca = self.temp_dir / "SafeCA_p11.dll"
        fake_safeca.write_bytes(b"MZ...dummy...C_GetFunctionList...end")
        self.assertTrue(_la_driver_pkcs11_hop_le(fake_safeca))

        for dll in tim_driver_pkcs11_windows():
            self.assertNotIn("msvcp", Path(dll).name.lower())

    def test_quet_va_ky_theo_thu_muc_de_quy(self):
        """Kiểm thử chọn thư mục PDF (có thư mục con), loại trừ thư mục xuất và giữ cấu trúc thư mục."""
        folder_root = self.temp_dir / "ho_so_thang_12"
        sub_hd = folder_root / "HopDong"
        sub_out = folder_root / "signed_inside"
        sub_hd.mkdir(parents=True, exist_ok=True)
        sub_out.mkdir(parents=True, exist_ok=True)

        f1 = folder_root / "bien_ban_01.pdf"
        f2 = sub_hd / "hop_dong_02.pdf"
        f_tmp = folder_root / "nhap.tmp.pdf"
        f_ignored = sub_out / "da_ky_truoc.pdf"
        create_dummy_pdf(f1, num_pages=1)
        create_dummy_pdf(f2, num_pages=2)
        create_dummy_pdf(f_tmp, num_pages=1)
        create_dummy_pdf(f_ignored, num_pages=1)

        # Quét không đệ quy -> chỉ thấy f1
        non_rec = thu_thap_file_pdf_tu_thu_muc(folder_root, recursive=False, exclude_dirs=[sub_out])
        self.assertEqual([p.name for p in non_rec], ["bien_ban_01.pdf"])

        # Quét đệ quy -> thấy f1 & f2, bỏ qua .tmp.pdf và sub_out
        rec_files = thu_thap_file_pdf_tu_thu_muc(folder_root, recursive=True, exclude_dirs=[sub_out])
        self.assertEqual(len(rec_files), 2)

        # Ký toàn bộ thư mục với preserve_structure=True
        signer = tao_signer_pfx(str(self.test_pfx), pfx_pass=self.sample_pin)
        stats = ky_danh_sach_nhieu_file(
            file_paths=rec_files,
            out_dir=sub_out,
            signer=signer,
            box=(380, 40, 570, 120),
            pages_target="last",
            base_input_dir=folder_root,
            preserve_structure=True
        )
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["success"], 2)
        self.assertEqual(stats["failed"], 0)
        self.assertTrue((sub_out / "bien_ban_01.pdf").exists())
        self.assertTrue((sub_out / "HopDong" / "hop_dong_02.pdf").exists())

    def test_ky_pdf_kho_lon_A3_A2_A0_va_xoay_trang(self):
        """Kiểm thử preview + ký số trên PDF khổ lớn (A3, A2, A0) ở mọi góc xoay 0/90/180/270."""
        import fitz
        import app_ky_so_ui as ui_mod
        from ky_so_tung_trang import ky_mot_file

        signer = tao_signer_pfx(str(self.test_pfx), pfx_pass=self.sample_pin)
        cases = [
            ("A3_doc", 842, 1191, 0, "A3 Dọc"),
            ("A3_ngang", 1191, 842, 0, "A3 Ngang"),
            ("A2_doc", 1191, 1684, 0, "A2 Dọc"),
            ("A2_ngang", 1684, 1191, 0, "A2 Ngang"),
            ("A2_rot90", 1191, 1684, 90, "A2 Ngang"),
            ("A2_rot180", 1191, 1684, 180, "A2 Dọc"),
            ("A2_rot270", 1191, 1684, 270, "A2 Ngang"),
            ("A0_ngang", 3370, 2384, 0, "A0 Ngang"),
        ]

        for name, w, h, rot, expected_label in cases:
            in_pdf = self.temp_dir / f"{name}.pdf"
            out_pdf = self.out_dir / f"{name}_signed.pdf"
            doc = fitz.open()
            page = doc.new_page(width=w, height=h)
            page.insert_text((60, 80), f"Ban ve {name}", fontsize=20)
            if rot:
                page.set_rotation(rot)
            doc.save(str(in_pdf))
            doc.close()

            # 1. Kiểm tra preview không vượt quá 1400px cạnh dài và nhận diện đúng khổ giấy
            prev = ui_mod._render_pdf_page_preview(in_pdf, 0)
            self.assertEqual(prev["paper_size"], expected_label)
            self.assertLessEqual(max(prev["img_width"], prev["img_height"]), 1405)

            # 2. Đặt vùng ký ở góc dưới-phải theo hệ hiển thị (Visual)
            vw, vh = prev["width_pts"], prev["height_pts"]
            box_view = (vw - 260, 40, vw - 40, 140)
            ky_mot_file(in_pdf, out_pdf, signer, box_view)

            # 3. Xác minh widget chữ ký nằm ĐÚNG góc dưới-phải trong hệ toạ độ hiển thị của fitz
            sdoc = fitz.open(str(out_pdf))
            sp = sdoc[0]
            widgets = list(sp.widgets())
            self.assertEqual(len(widgets), 1, f"{name}: phải có đúng 1 widget chữ ký")
            wrect = widgets[0].rect * sp.rotation_matrix
            self.assertTrue(sp.rect.contains(wrect), f"{name}: chữ ký {wrect} nằm ngoài trang {sp.rect}")
            # Trong fitz: gốc ở góc TRÊN-TRÁI -> y_top = vh - y2, y_bottom = vh - y1
            self.assertAlmostEqual(wrect.x0, box_view[0], delta=2.0)
            self.assertAlmostEqual(wrect.x1, box_view[2], delta=2.0)
            self.assertAlmostEqual(wrect.y0, vh - box_view[3], delta=2.0)
            self.assertAlmostEqual(wrect.y1, vh - box_view[1], delta=2.0)
            sdoc.close()

    def test_khung_chu_ky_2_cot_tieng_viet_chuan_dn(self):
        """Kiểm thử khung chữ ký số 2 cột có dấu tiếng Việt và đầy đủ trường DN chuẩn Foxit/Adobe."""
        import fitz
        from cryptography.x509.oid import ObjectIdentifier
        from ky_so_tung_trang import ky_mot_file, _format_cert_dn_foxit

        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        subject = issuer = x509.Name([
            x509.NameAttribute(NameOID.COUNTRY_NAME, "VN"),
            x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "TP Hồ Chí Minh"),
            x509.NameAttribute(NameOID.LOCALITY_NAME, "30 Đường Số 5, Phường 11, Quận 6, Thành Phố Hồ Chí Minh"),
            x509.NameAttribute(NameOID.COMMON_NAME, "CÔNG TY TNHH KIÊN THÀNH TÍN"),
            x509.NameAttribute(ObjectIdentifier("0.9.2342.19200300.100.1.1"), "MST:0311814107"),
            x509.NameAttribute(NameOID.EMAIL_ADDRESS, "ketoan@kienthanhtin.com"),
        ])
        now = datetime.utcnow()
        cert = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(issuer)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(days=1))
            .not_valid_after(now + timedelta(days=365))
            .sign(key, hashes.SHA256())
        )
        pfx_vn = self.temp_dir / "vn_dn.pfx"
        pfx_vn.write_bytes(
            pkcs12.serialize_key_and_certificates(
                name=b"vn",
                key=key,
                cert=cert,
                cas=None,
                encryption_algorithm=serialization.BestAvailableEncryption(self.sample_pin.encode("utf-8"))
            )
        )

        signer = tao_signer_pfx(str(pfx_vn), pfx_pass=self.sample_pin)
        cn, dn_str = _format_cert_dn_foxit(signer.signing_cert)
        self.assertEqual(cn, "CÔNG TY TNHH KIÊN THÀNH TÍN")
        self.assertIn('C=VN, S=TP Hồ Chí Minh', dn_str)
        self.assertIn('L="30 Đường Số 5, Phường 11, Quận 6, Thành Phố Hồ Chí Minh"', dn_str)
        self.assertIn('OID.0.9.2342.19200300.100.1.1=MST:0311814107', dn_str)
        self.assertIn('E=ketoan@kienthanhtin.com', dn_str)

        out_pdf = self.out_dir / "signed_foxit_style.pdf"
        ky_mot_file(self.test_pdf, out_pdf, signer, box=(75, 45, 255, 130))
        self.assertTrue(out_pdf.exists())

        sdoc = fitz.open(str(out_pdf))
        extracted = sdoc[0].get_text().replace("\xa0", " ")
        sdoc.close()
        self.assertIn("Digitally signed by", extracted)
        self.assertIn("CÔNG TY", extracted)
        self.assertIn("KIÊN", extracted)
        self.assertIn("OID.0.9.2342.19200300.100.1.1", extracted)
        self.assertIn("Reason: I am the author of this", extracted)
        self.assertIn("Location:", extracted)
        self.assertIn("Date:", extracted)

    def test_chon_trang_tuy_chinh_so_trang_va_khoang_trang(self):
        """Kiểm thử nhập số trang rời rạc (1, 10) hoặc khoảng trang (1-2, 1-3, 8-) trên file 10 trang."""
        import fitz
        from ky_so_tung_trang import parse_page_selection

        self.assertEqual(parse_page_selection("1, 10", 10), [0, 9])
        self.assertEqual(parse_page_selection("1-2", 10), [0, 1])
        self.assertEqual(parse_page_selection("1-3, 8-10", 10), [0, 1, 2, 7, 8, 9])
        self.assertEqual(parse_page_selection("8-", 10), [7, 8, 9])
        self.assertEqual(parse_page_selection("1, last", 10), [0, 9])
        self.assertEqual(parse_page_selection("2; 5; 2", 10), [1, 4])
        with self.assertRaises(ValueError):
            parse_page_selection("15", 10)
        with self.assertRaises(ValueError):
            parse_page_selection("abc", 10)

        # Tạo file 10 trang và chỉ ký đúng 2 trang (trang 1 và trang 10) trong cùng 1 file
        pdf_10 = self.temp_dir / "hop_dong_10_trang.pdf"
        create_dummy_pdf(pdf_10, num_pages=10)
        signer = tao_signer_pfx(str(self.test_pfx), pfx_pass=self.sample_pin)

        out_10 = self.out_dir / "hop_dong_10_trang_ky_2.pdf"
        signed_cnt = ky_file_nhieu_trang(
            input_file=pdf_10,
            output_file=out_10,
            signer=signer,
            box=(380, 40, 570, 120),
            pages_target="1, 10"
        )
        self.assertEqual(signed_cnt, 2)
        sdoc = fitz.open(str(out_10))
        self.assertEqual(len(sdoc), 10)
        self.assertEqual(len(list(sdoc[0].widgets())), 1)
        self.assertEqual(len(list(sdoc[9].widgets())), 1)
        for p_idx in range(1, 9):
            self.assertEqual(len(list(sdoc[p_idx].widgets())), 0)
        sdoc.close()

        # Kiểm thử chế độ tách MISA chỉ tách & ký đúng 2 trang "1-2" trong file 10 trang
        misa_out = self.out_dir / "misa_2_pages"
        misa_pages = self.temp_dir / "misa_2_split"
        stats = thuc_hien_ky_hang_loat(
            input_pdf=pdf_10,
            out_dir=misa_out,
            pages_dir=misa_pages,
            signer=signer,
            box=(380, 40, 570, 120),
            name_regex=r"So[: ]+(\S+)",
            selected_pages="1-2"
        )
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["success"], 2)
        self.assertTrue((misa_out / "0001_PXK001.pdf").exists())
        self.assertTrue((misa_out / "0002_PXK002.pdf").exists())
        self.assertFalse((misa_out / "0003_PXK003.pdf").exists())

    def test_nhan_dien_va_ky_don_hang_nhieu_trang_xen_ke_1_trang(self):
        """
        Kiểm thử 1 file PDF 6 trang gồm 3 đơn hàng xen kẽ:
        - Đơn 1 (LXK12112): 1 trang (Tr.1) — cụm chữ ký bên bán nằm ở giữa trang
        - Đơn 2 (LXK12113): 3 trang (Tr.2–4) — Tr.2 có dòng đầu phiếu 'Đại diện bên giao: Chức vụ:' (phải bỏ qua),
          Tr.3 nối tiếp bảng hàng, Tr.4 kết thúc có 'Đại diện bên giao' + '(Ký, họ tên)' ở cuối trang
        - Đơn 3 (LXK12114): 2 trang (Tr.5–6) — Tr.6 lặp cùng Số PX và kết thúc bằng 'Điều phối giao hàng'
        """
        import fitz
        from ky_so_tung_trang import (
            phan_tich_don_hang_trong_pdf,
            ky_don_hang_trong_cung_file,
            tach_va_ky_theo_don_hang,
        )

        mixed_pdf = self.temp_dir / "gop_nhieu_don_hang_6_trang.pdf"
        doc = fitz.open()

        # Trang 1: Đơn 1 (1 trang, LXK12112)
        p1 = doc.new_page(width=595, height=842)
        p1.insert_text((200, 70), "PHIEU GIAO HANG", fontsize=14)
        p1.insert_text((420, 95), "So PX: LXK12112", fontsize=10)
        p1.insert_text((60, 130), "Dai dien ben giao:                Chuc vu:", fontsize=10)
        p1.insert_text((60, 220), "1  ASAHI UCFC212  Cai  1", fontsize=10)
        p1.insert_text((90, 400), "Dai dien ben giao", fontsize=11)
        p1.insert_text((95, 415), "(Ky, ho ten)", fontsize=9)
        p1.insert_text((400, 400), "Dai dien ben nhan", fontsize=11)

        # Trang 2: Đơn 2 - trang 1/3 (LXK12113 - bảng hàng dài, chưa có khối chữ ký cuối)
        p2 = doc.new_page(width=595, height=842)
        p2.insert_text((200, 70), "PHIEU GIAO HANG", fontsize=14)
        p2.insert_text((420, 95), "So PX: LXK12113", fontsize=10)
        p2.insert_text((60, 130), "Dai dien ben giao:                Chuc vu:", fontsize=10)
        p2.insert_text((60, 220), "1..20  Danh sach hang hoa trang 1", fontsize=10)

        # Trang 3: Đơn 2 - trang 2/3 (tiếp nối bảng hàng, không có header & không có chữ ký)
        p3 = doc.new_page(width=595, height=842)
        p3.insert_text((60, 100), "21..40  Danh sach hang hoa trang 2 tiep theo", fontsize=10)

        # Trang 4: Đơn 2 - trang 3/3 (kết thúc đơn 2, cụm chữ ký nằm thấp gần cuối trang)
        p4 = doc.new_page(width=595, height=842)
        p4.insert_text((60, 100), "41..45  Tong cong so luong: 45", fontsize=10)
        p4.insert_text((90, 620), "Dai dien ben giao", fontsize=11)
        p4.insert_text((95, 635), "(Ky, ho ten)", fontsize=9)
        p4.insert_text((400, 620), "Dai dien ben nhan", fontsize=11)

        # Trang 5: Đơn 3 - trang 1/2 (LXK12114)
        p5 = doc.new_page(width=595, height=842)
        p5.insert_text((200, 70), "PHIEU GIAO HANG", fontsize=14)
        p5.insert_text((420, 95), "So PX: LXK12114", fontsize=10)
        p5.insert_text((60, 220), "1..15  Hang hoa don 3 trang 1", fontsize=10)

        # Trang 6: Đơn 3 - trang 2/2 (lặp lại header cùng Số PX LXK12114 + kết thúc bằng Điều phối)
        p6 = doc.new_page(width=595, height=842)
        p6.insert_text((200, 70), "PHIEU GIAO HANG", fontsize=14)
        p6.insert_text((420, 95), "So PX: LXK12114", fontsize=10)
        p6.insert_text((90, 500), "Dieu phoi giao hang", fontsize=11)
        p6.insert_text((95, 515), "(Ky, ho ten)", fontsize=9)

        doc.save(str(mixed_pdf))
        doc.close()

        # 1. Kiểm tra phân tích đơn hàng
        analysis = phan_tich_don_hang_trong_pdf(mixed_pdf)
        self.assertEqual(analysis["total_pages"], 6)
        self.assertEqual(analysis["order_count"], 3)
        self.assertEqual(analysis["scanned_pages"], [])

        orders = analysis["orders"]
        self.assertEqual(orders[0]["doc_no"], "LXK12112")
        self.assertEqual(orders[0]["pages"], [0])
        self.assertEqual(orders[0]["sign_page"], 0)
        self.assertTrue(orders[0]["anchor_found"])

        self.assertEqual(orders[1]["doc_no"], "LXK12113")
        self.assertEqual(orders[1]["pages"], [1, 2, 3])
        self.assertEqual(orders[1]["sign_page"], 3)
        self.assertTrue(orders[1]["anchor_found"])

        self.assertEqual(orders[2]["doc_no"], "LXK12114")
        self.assertEqual(orders[2]["pages"], [4, 5])
        self.assertEqual(orders[2]["sign_page"], 5)
        self.assertTrue(orders[2]["anchor_found"])

        signer = tao_signer_pfx(str(self.test_pfx), pfx_pass=self.sample_pin)

        # 2. Kiểm tra chế độ GIỮ NGUYÊN 1 FILE GỘP: chỉ ký đúng 3 trang cuối của 3 đơn (Tr.1, Tr.4, Tr.6)
        same_out = self.out_dir / "gop_nhieu_don_da_ky.pdf"
        stats_same = ky_don_hang_trong_cung_file(
            input_pdf=mixed_pdf,
            output_file=same_out,
            signer=signer,
            box=(80, 50, 260, 130),
            use_anchor_pos=True,
            anchor_offset_pts=55.0
        )
        self.assertEqual(stats_same["total"], 3)
        self.assertEqual(stats_same["success"], 3)
        self.assertEqual(stats_same["failed"], 0)
        self.assertTrue(same_out.exists())

        sdoc = fitz.open(str(same_out))
        self.assertEqual(len(sdoc), 6)
        # Chỉ trang 0, 3, 5 có chữ ký; các trang giữa bảng hàng (1, 2, 4) KHÔNG bị ký nhầm
        for p_idx in (0, 3, 5):
            self.assertEqual(len(list(sdoc[p_idx].widgets())), 1, f"Trang {p_idx+1} phải có 1 chữ ký")
        for p_idx in (1, 2, 4):
            self.assertEqual(len(list(sdoc[p_idx].widgets())), 0, f"Trang {p_idx+1} không được ký")
        # Chữ ký trang 4 (anchor y=620) phải nằm thấp hơn chữ ký trang 1 (anchor y=400) trong hệ fitz
        w_p1 = list(sdoc[0].widgets())[0].rect
        w_p4 = list(sdoc[3].widgets())[0].rect
        self.assertGreater(w_p4.y0, w_p1.y0 + 100)
        sdoc.close()

        # 3. Kiểm tra chế độ TÁCH MỖI ĐƠN 1 FILE HOÀN CHỈNH (1 trang, 3 trang, 2 trang)
        split_out = self.out_dir / "don_hang_tach_rieng"
        split_raw = self.temp_dir / "don_hang_raw"
        stats_split = tach_va_ky_theo_don_hang(
            input_pdf=mixed_pdf,
            out_dir=split_out,
            orders_dir=split_raw,
            signer=signer,
            box=(80, 50, 260, 130),
            use_anchor_pos=True,
            anchor_offset_pts=55.0
        )
        self.assertEqual(stats_split["total"], 3)
        self.assertEqual(stats_split["success"], 3)

        f1 = split_out / "0001_LXK12112.pdf"
        f2 = split_out / "0002_LXK12113.pdf"
        f3 = split_out / "0003_LXK12114.pdf"
        self.assertTrue(f1.exists() and f2.exists() and f3.exists())

        d2 = fitz.open(str(f2))
        self.assertEqual(len(d2), 3)
        self.assertEqual(len(list(d2[0].widgets())), 0)
        self.assertEqual(len(list(d2[1].widgets())), 0)
        self.assertEqual(len(list(d2[2].widgets())), 1)
        d2.close()


if __name__ == "__main__":
    unittest.main()
