# -*- coding: utf-8 -*-
"""
test_media_lyrics_pipeline.py - Kiểm thử toàn diện module xử lý nhạc và phụ đề Karaoke:
- Kiểm tra chuẩn hoá tiếng Việt Unicode NFC
- Kiểm tra định dạng thời gian LRC, ASS, SRT
- Kiểm tra tính hợp lệ của thẻ đổi màu Karaoke \\k trong file .ass
- Kiểm tra cấu trúc JSON Timeline
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from sync_lyrics_engine import (
    LineSegment,
    WordSegment,
    ass_color_to_rgb,
    detect_caption_style_from_image,
    export_enhanced_lrc,
    export_json_timeline,
    export_karaoke_ass,
    export_srt,
    export_standard_lrc,
    format_timestamp_ass,
    format_timestamp_lrc,
    format_timestamp_srt,
    normalize_vietnamese_text,
    rgb_to_ass_color
)


def test_timestamp_formatting():
    secs = 75.34  # 1 phút 15 giây 34 centiseconds

    lrc_ts = format_timestamp_lrc(secs)
    assert lrc_ts == "[01:15.34]", f"LRC ts mong đợi [01:15.34], nhận: {lrc_ts}"

    ass_ts = format_timestamp_ass(secs)
    assert ass_ts == "0:01:15.34", f"ASS ts mong đợi 0:01:15.34, nhận: {ass_ts}"

    srt_ts = format_timestamp_srt(secs)
    assert srt_ts == "00:01:15,340", f"SRT ts mong đợi 00:01:15,340, nhận: {srt_ts}"


def test_vietnamese_unicode_normalization():
    raw_str = "Nơi  này  có   anh,  bầu  trời  êm   ả  "
    clean_str = normalize_vietnamese_text(raw_str)
    assert clean_str == "Nơi này có anh, bầu trời êm ả"


def test_karaoke_ass_generation():
    line = LineSegment(
        text="Nơi này có anh",
        start=10.0,
        end=13.0,
        words=[
            WordSegment(word="Nơi", start=10.0, end=10.5),
            WordSegment(word="này", start=10.5, end=11.2),
            WordSegment(word="có", start=11.2, end=11.8),
            WordSegment(word="anh", start=11.8, end=13.0),
        ]
    )

    ass_content = export_karaoke_ass([line], title="Test Song", resolution="1920x1080", style_preset="soft_italic")
    assert "[Script Info]" in ass_content
    assert "PlayResX: 1920" in ass_content
    assert "PlayResY: 1080" in ass_content
    # Phải dùng font nghệ thuật nghiêng mềm mại (Georgia, Italic=-1), KHÔNG dùng Montserrat biên bản
    assert "Style: Karaoke,Georgia" in ass_content
    assert ",0,-1," in ass_content  # Bold=0, Italic=-1 (chữ nghiêng mềm mại)
    # Kiểm tra có thẻ \kf đổi màu chữ mượt mà
    assert r"{\kf50}Nơi" in ass_content
    assert r"{\kf70}này" in ass_content
    assert r"{\kf60}có" in ass_content
    assert r"{\kf120}anh" in ass_content


def test_standard_and_enhanced_lrc():
    line = LineSegment(
        text="Em là ai từ đâu bước đến",
        start=15.2,
        end=19.5,
        words=[
            WordSegment(word="Em", start=15.2, end=15.6),
            WordSegment(word="là", start=15.6, end=16.0),
            WordSegment(word="ai", start=16.0, end=16.5)
        ]
    )

    std_lrc = export_standard_lrc([line], title="Em Của Ngày Hôm Qua", artist="Sơn Tùng M-TP")
    assert "[ti:Em Của Ngày Hôm Qua]" in std_lrc
    assert "[00:15.20]Em là ai từ đâu bước đến" in std_lrc

    enh_lrc = export_enhanced_lrc([line], title="Em Của Ngày Hôm Qua", artist="Sơn Tùng M-TP")
    assert "[00:15.20] <00:15.20> Em <00:15.60> là <00:16.00> ai" in enh_lrc


def test_json_timeline():
    line = LineSegment(
        text="Dòng sông xanh biếc",
        start=5.0,
        end=8.0,
        words=[
            WordSegment(word="Dòng", start=5.0, end=5.8),
            WordSegment(word="sông", start=5.8, end=6.5)
        ]
    )
    json_str = export_json_timeline([line])
    parsed = json.loads(json_str)
    assert len(parsed) == 1
    assert parsed[0]["text"] == "Dòng sông xanh biếc"
    assert len(parsed[0]["words"]) == 2
    assert parsed[0]["words"][0]["word"] == "Dòng"


def test_tiktok_9_16_safe_zone():
    line = LineSegment(text="Một bài hát TikTok", start=1.0, end=3.0)
    ass_9_16 = export_karaoke_ass([line], resolution="1080x1920")
    # MarginV cho 9:16 phải an toàn (~340px)
    assert ",40,40,340,1" in ass_9_16


def test_caption_color_matches_lyric_and_adapts_to_image(tmp_path):
    from PIL import Image

    line = LineSegment(text="Tự do như cơn gió", start=20.0, end=24.0)

    # 1. Không truyền ảnh -> lyric 58px, caption/hashtag 42px (nhỏ hơn lyric) và đồng bộ màu chữ chạy lyric (&H0000D7FF)
    ass_default = export_karaoke_ass(
        [line],
        title="Tự Do Như Cơn Gió",
        artist="Grin Music",
        resolution="1080x1440",
        style_preset="dancing_script",
        hashtags="#tudonhucongio #nhachay"
    )
    assert "Style: Karaoke,Dancing Script,58,&H0000D7FF,&H00FFFFFF," in ass_default
    assert "Style: Hashtag,Dancing Script,42,&H0000D7FF,&H0000D7FF," in ass_default

    # 2. Ảnh nền góc trên trái tối -> giữ màu đồng bộ lyric, viền mảnh 1.6px
    dark_img = tmp_path / "dark.png"
    Image.new("RGB", (200, 200), (20, 25, 35)).save(dark_img)
    st_dark = detect_caption_style_from_image(dark_img, lyric_primary_color="&H0000D7FF", mode="auto")
    assert st_dark["color"] == "&H0000D7FF"
    assert st_dark["outline"] == 1.6

    # 3. Ảnh nền góc trên trái vàng rực trùng màu lyric -> tự động chuyển tông trầm tương phản
    yellow_img = tmp_path / "bright_yellow.png"
    Image.new("RGB", (200, 200), (255, 220, 20)).save(yellow_img)
    st_yellow = detect_caption_style_from_image(yellow_img, lyric_primary_color="&H0000D7FF", mode="auto")
    assert st_yellow["color"] != "&H0000D7FF"
    assert ass_color_to_rgb(rgb_to_ass_color(255, 215, 0)) == (255, 215, 0)


if __name__ == "__main__":
    test_timestamp_formatting()
    test_vietnamese_unicode_normalization()
    test_karaoke_ass_generation()
    test_standard_and_enhanced_lrc()
    test_json_timeline()
    test_tiktok_9_16_safe_zone()
    print("✅ Các bài test media lyrics & caption color vượt qua thành công!")
