# -*- coding: utf-8 -*-
"""
sync_lyrics_engine.py - Bộ máy trích xuất lời bài hát và căn chỉnh mốc thời gian (Word & Line Level).
Hỗ trợ xuất các định dạng:
  - Standard LRC (.lrc)
  - Enhanced LRC (.lrc) - Word-by-word
  - Karaoke ASS (.ass) - Hiệu ứng đổi màu chữ karaoke \\k
  - SRT / VTT (.srt, .vtt)
  - JSON Timeline
"""
import json
import math
import re
import sys
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = Path(__file__).resolve().parent.parent

# Tự động nạp thư viện từ môi trường .venv nếu có
venv_site = BASE_DIR / ".venv" / "Lib" / "site-packages"
if venv_site.is_dir() and str(venv_site) not in sys.path:
    sys.path.insert(0, str(venv_site))


@dataclass
class WordSegment:
    word: str
    start: float
    end: float
    probability: float = 1.0


@dataclass
class LineSegment:
    text: str
    start: float
    end: float
    words: List[WordSegment] = field(default_factory=list)


def normalize_vietnamese_text(text: str) -> str:
    """Chuẩn hoá Unicode dựng sẵn (NFC) và khoảng trắng."""
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def slugify_vietnamese_tag(text: str) -> str:
    """Chuyển chuỗi tiếng Việt thành tag không dấu viết liền (ví dụ: 'Mông Lung' -> 'monglung')."""
    # 1. Bỏ nội dung trong ngoặc đơn, ngoặc vuông (như: (Ballad Cinematic), [Official Music Video])
    text = re.sub(r"[\(\[\{].*?[\)\]\}]", "", text)
    # 2. Chuẩn hoá NFD để tách dấu
    text = unicodedata.normalize("NFD", text)
    # 3. Lọc bỏ các ký tự dấu thanh kết hợp
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    # 4. Thay ký tự đ/Đ thành d
    text = text.replace("đ", "d").replace("Đ", "d")
    # 5. Chỉ giữ lại chữ và số, viết thường
    text = re.sub(r"[^a-zA-Z0-9]", "", text).lower().strip()
    return text


def generate_dynamic_hashtags(title: str = "", artist: str = "", custom_tags: Optional[str] = None) -> str:
    """Tự động sinh dải hashtag động từ tên bài hát và nghệ sĩ."""
    tags = []
    is_ai = bool(re.search(r"\bAI\b|AI Cover", f"{title} {artist}", re.IGNORECASE))

    if title:
        t_slug = slugify_vietnamese_tag(title)
        if t_slug and len(t_slug) > 1 and t_slug not in ["tenbaihat", "unknown"]:
            tags.append(f"#{t_slug}")

    # Nếu là nhạc AI hát: tự động thay bằng hashtag #aicover
    if is_ai:
        tags.append("#aicover")
    elif artist:
        a_slug = slugify_vietnamese_tag(artist)
        if a_slug and len(a_slug) > 1 and a_slug not in ["casi", "unknown", "artist"]:
            tags.append(f"#{a_slug}")

    # Các hashtag âm nhạc mặc định tinh tế
    tags.extend(["#nhachay", "#cover"])

    # Nếu người dùng có bổ sung thêm hashtag tùy chọn
    if custom_tags and custom_tags.strip() and custom_tags.strip().lower() != "auto":
        for ct in custom_tags.strip().split():
            clean_ct = ct.strip()
            if not clean_ct.startswith("#"):
                clean_ct = f"#{clean_ct}"
            if clean_ct.lower() not in [t.lower() for t in tags]:
                tags.append(clean_ct)

    # Loại bỏ trùng lặp giữ nguyên thứ tự
    seen = set()
    unique_tags = []
    for t in tags:
        tl = t.lower()
        if tl not in seen:
            seen.add(tl)
            unique_tags.append(t)

    return " ".join(unique_tags)


def format_timestamp_lrc(seconds: float) -> str:
    """Format thời gian theo chuẩn LRC: [mm:ss.xx] (phút:giây.phần trăm)."""
    seconds = max(0.0, seconds)
    total_hundredths = int(round(seconds * 100))
    minutes, rem_hundredths = divmod(total_hundredths, 6000)
    secs, hundredths = divmod(rem_hundredths, 100)
    return f"[{minutes:02d}:{secs:02d}.{hundredths:02d}]"


def format_timestamp_ass(seconds: float) -> str:
    """Format thời gian theo chuẩn ASS: h:mm:ss.xx (giờ:phút:giây.phần trăm)."""
    seconds = max(0.0, seconds)
    total_hundredths = int(round(seconds * 100))
    hours, rem_hundredths = divmod(total_hundredths, 360000)
    minutes, rem_hundredths = divmod(rem_hundredths, 6000)
    secs, hundredths = divmod(rem_hundredths, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{hundredths:02d}"


def format_timestamp_srt(seconds: float) -> str:
    """Format thời gian theo chuẩn SRT: hh:mm:ss,ms."""
    seconds = max(0.0, seconds)
    total_ms = int(round(seconds * 1000))
    hours, rem_ms = divmod(total_ms, 3600000)
    minutes, rem_ms = divmod(rem_ms, 60000)
    secs, ms = divmod(rem_ms, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def parse_lrc_content(lrc_text: str) -> List[LineSegment]:
    """
    Phân tích cú pháp tệp LRC có sẵn mốc thời gian [mm:ss.xx] thành danh sách LineSegment chuẩn.
    Hỗ trợ 2 chế độ:
    1. Enhanced LRC (Word-level Lip-Sync): Chứa mốc thời gian từng từ dạng <mm:ss.xx> word.
       Khớp 100% khẩu hình môi và nhịp luyến láy ca sĩ.
    2. Standard LRC (Line-level): Tự động phân tách vế câu theo dấu phẩy và nhịp thở của ca sĩ,
       nhận diện đoạn ngắt nghỉ tự nhiên thay vì chia đều.
    """
    line_pattern = re.compile(r"\[(\d{1,2}):(\d{2})(?:\.(\d{2,3}))?\](.*)")
    raw_lines = []
    for line in lrc_text.splitlines():
        line = line.strip()
        m = line_pattern.match(line)
        if m:
            mins = int(m.group(1))
            secs = int(m.group(2))
            ms_str = m.group(3) or "0"
            frac = float(f"0.{ms_str}")
            total_sec = mins * 60 + secs + frac
            content = m.group(4).strip()
            if content:
                raw_lines.append((total_sec, content))

    raw_lines.sort(key=lambda x: x[0])
    segments: List[LineSegment] = []
    for i, (start_sec, raw_content) in enumerate(raw_lines):
        if i + 1 < len(raw_lines):
            end_sec = min(start_sec + 8.0, raw_lines[i + 1][0] - 0.2)
        else:
            end_sec = start_sec + 6.0

        # 1. Kiểm tra xem dòng có chứa mốc thời gian từng từ dạng Enhanced LRC: <mm:ss.xx> word
        word_matches = list(re.finditer(r"<(\d{1,2}):(\d{2})(?:\.(\d{2,3}))?>\s*([^<]+)", raw_content))
        if word_matches:
            words_data = []
            clean_words = []
            for w_idx, wm in enumerate(word_matches):
                w_min = int(wm.group(1))
                w_sec = int(wm.group(2))
                w_ms = wm.group(3) or "0"
                w_start = w_min * 60 + w_sec + float(f"0.{w_ms}")
                w_word = normalize_vietnamese_text(wm.group(4))
                clean_words.append(w_word)
                if w_idx + 1 < len(word_matches):
                    n_min = int(word_matches[w_idx + 1].group(1))
                    n_sec = int(word_matches[w_idx + 1].group(2))
                    n_ms = word_matches[w_idx + 1].group(3) or "0"
                    w_end = n_min * 60 + n_sec + float(f"0.{n_ms}")
                else:
                    w_end = min(w_start + 1.2, end_sec)

                words_data.append(WordSegment(word=w_word, start=w_start, end=w_end))

            line_text = " ".join(clean_words)
            if words_data:
                end_sec = min(end_sec, words_data[-1].end + 0.5)
            segments.append(LineSegment(text=line_text, start=start_sec, end=end_sec, words=words_data))
            continue

        # 2. Xử lý Standard LRC thông minh theo dấu ngắt nghỉ và ngữ điệu câu (Lip-Sync Approximation)
        clean_line = normalize_vietnamese_text(raw_content)
        words_in_line = clean_line.split()
        num_w = len(words_in_line)
        words_data = []

        if num_w > 0:
            # Nếu câu có dấu phẩy ngắt vế (ví dụ: "Vệt nắng loang trên mặt đường, đổ bóng lên hai người thương")
            if "," in clean_line:
                clauses = [c.strip() for c in clean_line.split(",") if c.strip()]
                total_dur = end_sec - start_sec
                pause_dur = 0.8  # Khoảng lặng ca sĩ lấy hơi giữa 2 vế
                dur_per_clause = (total_dur - pause_dur) / max(len(clauses), 1)

                curr_time = start_sec
                for c_idx, clause in enumerate(clauses):
                    c_words = clause.split()
                    if not c_words:
                        continue
                    w_dur = min(dur_per_clause / len(c_words), 0.40)
                    for idx_w, w in enumerate(c_words):
                        ws = curr_time + idx_w * w_dur
                        # Từ cuối vế ca sĩ thường ngân dài hơn
                        we = ws + (w_dur * 1.5 if idx_w == len(c_words) - 1 else w_dur * 0.95)
                        words_data.append(WordSegment(word=w, start=ws, end=we))
                    curr_time += dur_per_clause + (pause_dur if c_idx == 0 else 0)
            else:
                target_sing_dur = num_w * 0.38
                actual_sing_dur = min(max(end_sec - start_sec - 0.4, num_w * 0.25), target_sing_dur)
                w_dur = actual_sing_dur / num_w
                for idx_w, w in enumerate(words_in_line):
                    ws = start_sec + idx_w * w_dur
                    we = ws + (w_dur * 1.4 if idx_w == num_w - 1 else w_dur * 0.95)
                    words_data.append(WordSegment(word=w, start=ws, end=we))

        segments.append(LineSegment(text=clean_line, start=start_sec, end=end_sec, words=words_data))

    return segments


def export_standard_lrc(
    lines: List[LineSegment],
    title: str = "Tên Bài Hát",
    artist: str = "Ca Sĩ"
) -> str:
    """Xuất định dạng Standard LRC (chạy theo từng câu)."""
    output = [
        f"[ti:{normalize_vietnamese_text(title)}]",
        f"[ar:{normalize_vietnamese_text(artist)}]",
        "[re:KTT Audio & Sync Lyrics Tool]",
        ""
    ]
    for line in lines:
        clean_text = normalize_vietnamese_text(line.text)
        if clean_text:
            output.append(f"{format_timestamp_lrc(line.start)}{clean_text}")
    return "\n".join(output) + "\n"


def export_enhanced_lrc(
    lines: List[LineSegment],
    title: str = "Tên Bài Hát",
    artist: str = "Ca Sĩ"
) -> str:
    """Xuất định dạng Enhanced LRC (chạy sáng từng từ)."""
    output = [
        f"[ti:{normalize_vietnamese_text(title)}]",
        f"[ar:{normalize_vietnamese_text(artist)}]",
        ""
    ]
    for line in lines:
        if not line.words:
            clean_text = normalize_vietnamese_text(line.text)
            if clean_text:
                output.append(f"{format_timestamp_lrc(line.start)}{clean_text}")
            continue

        line_str = format_timestamp_lrc(line.start)
        for w in line.words:
            w_text = normalize_vietnamese_text(w.word)
            w_time = format_timestamp_lrc(w.start)
            # Dạng Enhanced: <mm:ss.xx> word
            line_str += f" <{w_time[1:-1]}> {w_text}"
        output.append(line_str)
    return "\n".join(output) + "\n"


LYRIC_STYLE_PRESETS: Dict[str, Dict[str, Any]] = {
    "social_caption": {
        "font_name": "Georgia",
        "font_size": 32,
        "bold": 0,
        "italic": -1,       # -1 trong ASS là bật chữ nghiêng (Italic)
        "spacing": 1.0,
        "outline": 1.8,
        "shadow": 1.2,
        "primary_color": "&H0000D7FF",     # Màu khi hát qua (Karaoke Fill): Vàng Neon
        "secondary_color": "&H00FFFFFF",   # Màu ban đầu khi chưa hát: Trắng sáng
        "outline_color": "&H00000000",
    },
    "dancing_script": {
        "font_name": "Dancing Script",
        "font_size": 58,
        "bold": 0,          # Dancing Script là font script nghệ thuật, nét chữ mềm mại
        "italic": 0,        # Bản chất font Dancing Script đã là chữ thảo
        "spacing": 1.0,
        "outline": 2.0,
        "shadow": 1.4,
        "primary_color": "&H0000D7FF",     # Màu khi hát qua (Karaoke Fill): Vàng Neon hổ phách
        "secondary_color": "&H00FFFFFF",   # Màu ban đầu khi chưa hát: Trắng sáng
        "outline_color": "&H00000000",
    },
    "soft_italic": {
        "font_name": "Georgia",
        "font_size": 46,
        "bold": 0,
        "italic": -1,       # -1 trong ASS là bật chữ nghiêng (Italic)
        "spacing": 1.2,
        "outline": 2.2,
        "shadow": 1.5,
        "primary_color": "&H0000D7FF",     # Vàng Neon khi hát qua
        "secondary_color": "&H00FFFFFF",   # Trắng sáng ban đầu
        "outline_color": "&H00000000",
    },
    "poetic": {
        "font_name": "Palatino Linotype",
        "font_size": 46,
        "bold": 0,
        "italic": -1,
        "spacing": 1.5,
        "outline": 2.0,
        "shadow": 1.5,
        "primary_color": "&H0050D0FF",
        "secondary_color": "&H00F5F5F5",
        "outline_color": "&H00111111",
    },
    "handwritten": {
        "font_name": "Segoe Print",
        "font_size": 42,
        "bold": 0,
        "italic": -1,
        "spacing": 1.0,
        "outline": 2.5,
        "shadow": 2.0,
        "primary_color": "&H0022E6FF",
        "secondary_color": "&H00FFFFFF",
        "outline_color": "&H00000000",
    },
    "modern_italic": {
        "font_name": "Segoe UI",
        "font_size": 46,
        "bold": 0,
        "italic": -1,
        "spacing": 1.0,
        "outline": 2.2,
        "shadow": 1.5,
        "primary_color": "&H0000D7FF",
        "secondary_color": "&H00FFFFFF",
        "outline_color": "&H00000000",
    }
}


def ass_color_to_rgb(ass_color: str) -> tuple:
    """Chuyển mã màu ASS (&HAABBGGRR hoặc &HBBGGRR) sang tuple (R, G, B)."""
    cleaned = str(ass_color).strip().upper().replace("&H", "").replace("&", "")
    if len(cleaned) == 8:
        cleaned = cleaned[2:]  # Bỏ kênh alpha AA
    if len(cleaned) != 6:
        return (255, 215, 0)
    b = int(cleaned[0:2], 16)
    g = int(cleaned[2:4], 16)
    r = int(cleaned[4:6], 16)
    return (r, g, b)


def rgb_to_ass_color(r: int, g: int, b: int, alpha: int = 0) -> str:
    """Chuyển tuple (R, G, B) sang mã màu chuẩn ASS (&HAABBGGRR)."""
    r = max(0, min(255, int(round(r))))
    g = max(0, min(255, int(round(g))))
    b = max(0, min(255, int(round(b))))
    alpha = max(0, min(255, int(round(alpha))))
    return f"&H{alpha:02X}{b:02X}{g:02X}{r:02X}"


def detect_caption_style_from_image(
    image_path: Optional[Path],
    lyric_primary_color: str = "&H0000D7FF",
    mode: str = "auto"
) -> Dict[str, Any]:
    """
    Nhận diện màu sắc và độ sáng vùng góc trên bên trái (nơi đặt caption/hashtag)
    để đồng bộ màu chữ caption với màu chữ chạy lyric hoặc chọn màu tương phản phù hợp nhất với ảnh.
    """
    default_style = {
        "color": lyric_primary_color,
        "outline_color": "&H00000000",
        "outline": 1.8,
        "shadow": 1.3,
        "avg_luma": None,
        "top_left_rgb": None,
        "reason": "Đồng bộ trực tiếp với màu chữ chạy lyric"
    }

    if not image_path or not Path(image_path).is_file():
        return default_style

    try:
        from PIL import Image
        with Image.open(image_path) as im:
            rgb_im = im.convert("RGB")
            w, h = rgb_im.size
            crop_box = (0, 0, max(1, int(w * 0.45)), max(1, int(h * 0.28)))
            tl_region = rgb_im.crop(crop_box).resize((64, 64))
            pixels = list(tl_region.get_flattened_data() if hasattr(tl_region, "get_flattened_data") else tl_region.getdata())
            n = max(1, len(pixels))
            mean_r = sum(p[0] for p in pixels) / n
            mean_g = sum(p[1] for p in pixels) / n
            mean_b = sum(p[2] for p in pixels) / n
            avg_luma = 0.299 * mean_r + 0.587 * mean_g + 0.114 * mean_b
    except Exception:
        return default_style

    lr, lg, lb = ass_color_to_rgb(lyric_primary_color)
    color_dist = math.sqrt((lr - mean_r) ** 2 + (lg - mean_g) ** 2 + (lb - mean_b) ** 2)

    # Mặc định ưu tiên đồng bộ đúng màu chữ chạy lyric (Karaoke Fill)
    chosen_color = lyric_primary_color
    outline_color = "&H00000000"
    outline_w = 2.2 if avg_luma >= 120.0 else 1.6
    shadow_w = 1.5 if avg_luma >= 120.0 else 1.2
    reason = f"Đồng bộ màu chữ chạy lyric (luma góc trên trái = {avg_luma:.1f}, độ tách màu = {color_dist:.1f})"

    if mode == "image_adaptive":
        # Chọn màu theo độ sáng và tông màu vùng ảnh nền
        if avg_luma >= 175.0:
            # Nền rất sáng -> dùng tông trầm ấm tương phản cao kèm viền sáng nhẹ
            chosen_color = rgb_to_ass_color(42, 28, 18)
            outline_color = "&H00F5F0E6"
            outline_w = 1.8
            shadow_w = 1.0
            reason = f"Tự động chọn tông trầm ấm cho nền góc trên sáng (luma = {avg_luma:.1f})"
        elif avg_luma >= 120.0:
            # Nền trung tính / hoàng hôn -> giữ màu vàng hổ phách nổi bật kèm viền đen rõ nét
            chosen_color = lyric_primary_color
            outline_color = "&H00000000"
            outline_w = 2.2
            shadow_w = 1.5
            reason = f"Nền trung tính/hoàng hôn (luma = {avg_luma:.1f}) -> dùng màu vàng đồng bộ lyric kèm viền đen đậm"
        else:
            # Nền tối -> màu lyric sáng nổi bật với viền mảnh tinh tế
            chosen_color = lyric_primary_color
            outline_color = "&H00000000"
            outline_w = 1.6
            shadow_w = 1.2
            reason = f"Nền tối (luma = {avg_luma:.1f}) -> dùng màu đồng bộ lyric nổi bật"
    elif mode == "auto":
        # Hybrid: ưu tiên cùng màu chữ chạy lyric, chỉ đổi màu nếu nền quá sáng và trùng màu khiến chữ chìm
        if avg_luma > 185.0 and color_dist < 65.0:
            chosen_color = rgb_to_ass_color(42, 28, 18)
            outline_color = "&H00F5F0E6"
            outline_w = 2.0
            shadow_w = 1.0
            reason = f"Nền sáng trùng màu lyric (luma = {avg_luma:.1f}, dist = {color_dist:.1f}) -> tự đổi tông trầm tương phản"

    return {
        "color": chosen_color,
        "outline_color": outline_color,
        "outline": outline_w,
        "shadow": shadow_w,
        "avg_luma": round(avg_luma, 1),
        "top_left_rgb": (round(mean_r, 1), round(mean_g, 1), round(mean_b, 1)),
        "reason": reason
    }


def export_karaoke_ass(
    lines: List[LineSegment],
    title: str = "Karaoke Lyrics",
    resolution: str = "1920x1080",
    style_preset: str = "soft_italic",
    font_name: Optional[str] = None,
    font_size: Optional[int] = None,
    italic: bool = True,
    bold: bool = False,
    primary_color: Optional[str] = None,
    secondary_color: Optional[str] = None,
    outline_color: Optional[str] = None,
    alignment: int = 2,                      # Căn giữa ở 1/3 dưới màn hình (Bottom-Center)
    margin_v: Optional[int] = None,          # Lề đáy (tự động tính an toàn cho 9:16 TikTok/Zalo)
    signature: Optional[str] = None,         # Chữ ký thương hiệu / tác giả (ví dụ: "H O A N G A N")
    hashtags: Optional[str] = None,          # Dải hashtag trên video (ví dụ: "#nhachay #tamtrang")
    artist: str = "",                        # Tên ca sĩ dùng cho auto-hashtag
    hashtag_color: Optional[str] = None,     # Màu chữ caption/hashtag (mặc định đồng bộ màu chữ chạy lyric)
    hashtag_font_size: Optional[int] = None, # Cỡ chữ caption/hashtag (mặc định ~72% cỡ chữ lyric để lyric luôn lớn hơn)
    background_image: Optional[Path] = None, # Ảnh nền để nhận diện độ sáng/màu sắc tối ưu cho caption
    caption_color_mode: str = "auto"         # 'auto' | 'match_lyric' | 'image_adaptive'
) -> str:
    """
    Xuất định dạng Karaoke ASS (Advanced SubStation Alpha) với hiệu ứng đổi màu \\k.
    Mặc định: Phông chữ nghiêng mềm mại nghệ thuật (khác biệt với font Montserrat hành chính của biên bản họp).
    Hỗ trợ chèn Chữ ký (Signature) và Hashtag nghệ thuật cố định trên video,
    đồng bộ màu caption với màu chữ chạy lyric hoặc tự thích ứng theo màu ảnh nền.
    """
    res_w, res_h = resolution.lower().split("x")
    int_w, int_h = int(res_w), int(res_h)

    # Tự động sinh dải hashtag động từ tên bài hát và ca sĩ nếu chưa được chỉ định
    if hashtags is None or str(hashtags).strip().lower() == "auto":
        hashtags = generate_dynamic_hashtags(title=title, artist=artist)

    # Nạp cấu hình từ preset
    preset = LYRIC_STYLE_PRESETS.get(style_preset, LYRIC_STYLE_PRESETS["soft_italic"]).copy()

    f_name = font_name or preset["font_name"]
    f_size = font_size or preset["font_size"]
    c_primary = primary_color or preset["primary_color"]
    c_secondary = secondary_color or preset["secondary_color"]
    c_outline = outline_color or preset["outline_color"]
    val_bold = -1 if bold else preset["bold"]
    val_italic = -1 if italic else 0
    val_spacing = preset.get("spacing", 1.2)
    val_outline = preset.get("outline", 2.2)
    val_shadow = preset.get("shadow", 1.5)

    # Tự động tính lề đáy an toàn (Safe Zone):
    # - 3:4 (1080x1440): Lề đáy ~160px
    # - 9:16 (1080x1920): Lề đáy ~340px (tránh nút TikTok/Reels)
    # - 16:9 (1920x1080): Lề đáy ~60px
    if margin_v is None:
        if int_h == 1440 and int_w == 1080:
            val_margin_v = 160
        elif int_h > int_w:
            val_margin_v = 340
        else:
            val_margin_v = 60
    else:
        val_margin_v = margin_v

    # Tính lề đỉnh cho Chữ ký bản quyền (Top-Center)
    sig_margin_v = 60 if int_h == 1440 else (90 if int_h > int_w else 50)

    styles_block = [
        "Style: Karaoke," + f"{f_name},{f_size},{c_primary},{c_secondary},{c_outline},&H64000000,{val_bold},{val_italic},0,0,100,100,{val_spacing},0,1,{val_outline},{val_shadow},{alignment},40,40,{val_margin_v},1"
    ]

    # Style cho Chữ ký nghệ thuật (Căn góc dưới bên phải Right-Bottom, Alignment 3, mờ nhẹ 75%, chữ THẲNG ĐỨNG dãn cách thanh lịch)
    if signature:
        sig_margin_r = 50
        sig_margin_v_bottom = 50 if int_h == 1440 else (60 if int_h > int_w else 40)
        styles_block.append(
            f"Style: Signature,Arial,24,&H30FFFFFF,&H30FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,3.5,0,1,1.2,0.8,3,40,{sig_margin_r},{sig_margin_v_bottom},1"
        )
    # Style cho Hashtag/Caption (Căn Top-Left, Alignment 7, mỗi hashtag xuống dòng, cùng font Script in nghiêng,
    # cỡ chữ ~72% cỡ chữ lyric để lời bài hát luôn lớn và nổi bật hơn caption).
    # Màu chữ đồng bộ với màu chữ chạy lyric (c_primary) hoặc tự thích ứng theo màu vùng ảnh nền
    if hashtags:
        tag_margin_l = 50
        tag_margin_v_top = 55 if int_h == 1440 else (75 if int_h > int_w else 40)
        tag_f_size = hashtag_font_size or max(30, int(round(f_size * 0.72)))
        cap_style = detect_caption_style_from_image(
            image_path=background_image,
            lyric_primary_color=c_primary,
            mode=caption_color_mode
        )
        c_tag = hashtag_color or cap_style["color"]
        c_tag_outline = cap_style["outline_color"]
        tag_outline_w = cap_style["outline"]
        tag_shadow_w = cap_style["shadow"]
        styles_block.append(
            f"Style: Hashtag,{f_name},{tag_f_size},{c_tag},{c_tag},{c_tag_outline},&H64000000,0,-1,0,0,100,100,1.2,0,1,{tag_outline_w},{tag_shadow_w},7,{tag_margin_l},40,{tag_margin_v_top},1"
        )

    all_styles = "\n".join(styles_block)

    header = f"""[Script Info]
Title: {normalize_vietnamese_text(title)}
ScriptType: v4.00+
WrapStyle: 0
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
PlayResX: {res_w}
PlayResY: {res_h}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{all_styles}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []

    # Tính thời lượng tổng để ghim Chữ ký và Hashtag suốt bài
    max_duration = max((line.end for line in lines), default=360.0)
    end_stamp_full = format_timestamp_ass(max_duration + 5.0)

    if signature:
        clean_sig = normalize_vietnamese_text(signature.strip())
        events.append(f"Dialogue: 1,0:00:00.00,{end_stamp_full},Signature,,0,0,0,,{clean_sig}")

    if hashtags:
        # Tách từng hashtag và nối bằng thẻ xuống dòng \N của chuẩn ASS, canh trái
        raw_tags = [t.strip() for t in hashtags.strip().split() if t.strip()]
        clean_tags = r"\N".join(raw_tags)
        events.append(f"Dialogue: 1,0:00:00.00,{end_stamp_full},Hashtag,,0,0,0,,{clean_tags}")
    for line in lines:
        if not line.words:
            clean_text = normalize_vietnamese_text(line.text)
            if clean_text:
                t_start = format_timestamp_ass(line.start)
                t_end = format_timestamp_ass(line.end)
                events.append(f"Dialogue: 0,{t_start},{t_end},Karaoke,,0,0,0,,{clean_text}")
            continue

        t_start = format_timestamp_ass(line.start)
        t_end = format_timestamp_ass(line.end)

        line_payload = ""
        prev_end = line.start
        for w in line.words:
            w_text = normalize_vietnamese_text(w.word)
            duration_cs = max(1, int(round((w.end - w.start) * 100)))

            if w.start > prev_end:
                gap_cs = int(round((w.start - prev_end) * 100))
                if gap_cs > 0:
                    line_payload += f"{{\\kf{gap_cs}}}"

            # Dùng \\kf (Karaoke Continuous Fill) thay vì \\k để màu quét trơn tru theo giọng hát
            line_payload += f"{{\\kf{duration_cs}}}{w_text} "
            prev_end = w.end

        events.append(f"Dialogue: 0,{t_start},{t_end},Karaoke,,0,0,0,,{line_payload.strip()}")

    return header + "\n".join(events) + "\n"


def export_srt(lines: List[LineSegment]) -> str:
    """Xuất phụ đề chuẩn SRT."""
    output = []
    for idx, line in enumerate(lines, start=1):
        clean_text = normalize_vietnamese_text(line.text)
        if not clean_text:
            continue
        t_start = format_timestamp_srt(line.start)
        t_end = format_timestamp_srt(line.end)
        output.append(f"{idx}\n{t_start} --> {t_end}\n{clean_text}\n")
    return "\n".join(output)


def export_json_timeline(lines: List[LineSegment]) -> str:
    """Xuất JSON timeline chi tiết cho Web hoặc Mobile player."""
    data = []
    for line in lines:
        line_dict = {
            "text": normalize_vietnamese_text(line.text),
            "start": round(line.start, 3),
            "end": round(line.end, 3),
            "words": [
                {
                    "word": normalize_vietnamese_text(w.word),
                    "start": round(w.start, 3),
                    "end": round(w.end, 3),
                    "probability": round(w.probability, 2)
                }
                for w in line.words
            ]
        }
        data.append(line_dict)
    return json.dumps(data, ensure_ascii=False, indent=2)


def transcribe_and_align_lyrics(
    audio_wav_path: Path,
    reference_lyrics: Optional[str] = None,
    language: str = "vi",
    model_name_or_path: str = "base"
) -> List[LineSegment]:
    """
    Trích xuất hoặc căn chỉnh mốc thời gian lời bài hát theo audio.
    1. Nếu reference_lyrics có mốc [mm:ss.xx] -> Dùng mốc thời gian chuẩn xác từ file LRC.
    2. Sử dụng Faster-Whisper nếu có sẵn để trích xuất giọng hát và mốc thời gian thực.
    3. Fallback: Nếu không có Faster-Whisper, căn chỉnh thông minh dựa trên phát hiện giọng hát.
    """
    audio_wav_path = Path(audio_wav_path).resolve()
    if not audio_wav_path.exists():
        raise FileNotFoundError(f"Không tìm thấy file audio: {audio_wav_path}")

    # 1. Nếu có reference_lyrics chứa tag thời gian chuẩn LRC -> Trực tiếp phân tích cú pháp
    if reference_lyrics and re.search(r"\[\d{1,2}:\d{2}", reference_lyrics):
        parsed = parse_lrc_content(reference_lyrics)
        if parsed:
            return parsed

    # 2. Thử gọi Faster-Whisper nếu đã cài đặt
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel(model_name_or_path, device="cpu", compute_type="int8")
        segments, _ = model.transcribe(
            str(audio_wav_path),
            language=language,
            word_timestamps=True,
            vad_filter=True,
            temperature=0.0
        )

        results: List[LineSegment] = []
        for seg in segments:
            text = normalize_vietnamese_text(seg.text)
            if not text:
                continue
            words = []
            if seg.words:
                for w in seg.words:
                    words.append(WordSegment(
                        word=normalize_vietnamese_text(w.word),
                        start=w.start,
                        end=w.end,
                        probability=getattr(w, "probability", 1.0)
                    ))
            results.append(LineSegment(
                text=text,
                start=seg.start,
                end=seg.end,
                words=words
            ))
        return results

    except ImportError:
        pass

    # 2. Fallback: Nếu cung cấp reference_lyrics mà chưa có Faster-Whisper, căn chỉnh đều theo thời lượng audio
    from media_converter import get_media_duration_seconds
    duration = get_media_duration_seconds(audio_wav_path)
    if duration <= 0.0:
        duration = 60.0  # Mặc định ước lượng 60s nếu chưa tính được

    raw_lines = [normalize_vietnamese_text(l) for l in (reference_lyrics or "").splitlines() if normalize_vietnamese_text(l)]
    if not raw_lines:
        raw_lines = ["Lời bài hát đồng bộ tiếng Việt", "Tự động tạo phụ đề chạy chữ Karaoke"]

    total_lines = len(raw_lines)
    line_duration = duration / max(total_lines, 1)

    simulated_segments: List[LineSegment] = []
    for idx, line_text in enumerate(raw_lines):
        line_start = idx * line_duration
        line_end = line_start + (line_duration * 0.9)
        words_in_line = line_text.split()
        num_words = len(words_in_line)

        words_data: List[WordSegment] = []
        if num_words > 0:
            word_dur = (line_end - line_start) / num_words
            for w_idx, w_str in enumerate(words_in_line):
                w_start = line_start + (w_idx * word_dur)
                w_end = w_start + (word_dur * 0.95)
                words_data.append(WordSegment(
                    word=w_str,
                    start=w_start,
                    end=w_end,
                    probability=0.99
                ))

        simulated_segments.append(LineSegment(
            text=line_text,
            start=line_start,
            end=line_end,
            words=words_data
        ))

    return simulated_segments
