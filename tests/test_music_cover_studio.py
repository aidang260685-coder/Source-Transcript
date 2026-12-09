# -*- coding: utf-8 -*-
"""Unit & integration tests cho hệ thống phân tích nhạc, lời hát, Harness 5 pha & render MP3 cover."""
import json
import sys
import unicodedata
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SKILL_DIR = BASE_DIR / "doc" / "Skill" / "phan-tich-va-viet-nhac"
SCRIPTS_DIR = SKILL_DIR / "scripts"
for p in (str(BASE_DIR), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import phan_tich_nhac as analyzer
import render_midi_audio as audio_renderer
import tao_midi_cover as midi_gen
from harness.music_cover.curate import curate_music_context
from harness.music_cover.schemas import EvidenceItem, HarnessBudget
from harness.music_cover.verify import verify_music_cover_outputs


def test_vietnamese_tone_and_rhyme_detection():
    assert analyzer.detect_vietnamese_tone("lênh") == "ngang"
    assert analyzer.detect_vietnamese_tone("sầu") == "huyền"
    assert analyzer.detect_vietnamese_tone("sóng") == "sắc"
    assert analyzer.detect_vietnamese_tone("hỏi") == "hỏi"
    assert analyzer.detect_vietnamese_tone("mãi") == "ngã"
    assert analyzer.detect_vietnamese_tone("vọng") == "nặng"
    assert analyzer.extract_rhyme_part("mênh") == "ênh"
    assert analyzer.extract_rhyme_part("đênh") == "ênh"
    assert analyzer.extract_rhyme_part("quên") == "ên"


def test_lyrics_prosody_analysis():
    sample_lines = [
        {"start_s": 16.0, "text": "Đại dương mênh mông như là con tim của em bao la đến thế"},
        {"start_s": 20.4, "text": "Đâu nào thấy anh lênh đênh nơi vô tận"},
        {"start_s": 23.5, "text": "Có biết anh luôn chờ đợi mình em"},
        {"start_s": 27.2, "text": "Vun vén giọt sầu vẫn đang phai nhạt"},
    ]
    sections = [
        {"start_s": 0.0, "end_s": 15.5, "bars": 8.0, "rms_db": -18.0},
        {"start_s": 15.5, "end_s": 35.0, "bars": 10.0, "rms_db": -16.0},
    ]
    res = analyzer.analyze_lyrics_prosody(sample_lines, duration_s=40.0, sections=sections)
    assert res["available"] is True
    assert res["line_count"] == 4
    assert res["total_syllables"] > 30
    assert res["vocal_onset_s"] == 16.0
    assert abs(sum(res["tone_distribution_pct"].values()) - 100.0) <= 1.0
    assert sections[0]["lyric_line_count"] == 0
    assert sections[1]["lyric_line_count"] == 4


def test_verify_all_9_demo_midi_assets():
    demo_dir = SKILL_DIR / "assets" / "midi_demo_cover"
    demo_files = sorted(demo_dir.glob("*.mid"))
    assert len(demo_files) == 9
    for mf in demo_files:
        info = midi_gen.verify_midi_file(mf)
        assert info["format"] == 1
        assert info["tracks"] == 5
        assert info["total_stuck_notes"] == 0
        assert sum(t["note_count"] for t in info["tracks_detail"]) > 100


def test_generate_and_verify_all_10_styles(tmp_path: Path):
    bp_path = SKILL_DIR / "references" / "cover_blueprint_vi_du.json"
    bp = json.loads(bp_path.read_text(encoding="utf-8"))
    assert "acoustic_piano_unplugged" in midi_gen.STYLES
    for st_name in midi_gen.STYLES:
        out_mid = tmp_path / f"{st_name}.mid"
        meta = midi_gen.generate_cover_midi(bp, out_mid, style=st_name, transpose=-2)
        assert out_mid.is_file()
        assert meta["new_key"] == "Am"
        assert meta["midi_verified"]["total_stuck_notes"] == 0
        assert meta["midi_verified"]["tracks"] == 5
        # Kiểm tra không còn lỗi dấu '?' trong tên track MIDI
        for tr in meta["midi_verified"]["tracks_detail"]:
            assert "?" not in str(tr["name"])
        guide_md = midi_gen.build_cover_guide_markdown(meta, bp)
        assert guide_md == unicodedata.normalize("NFC", guide_md)
        assert "Mức độ tin cậy" in guide_md
        assert "source_id" in guide_md


def test_harness_curate_verify_and_mp3_render(tmp_path: Path):
    # Mô phỏng báo cáo phân tích có lỗi Intro lẫn lời & vòng hợp âm lặp nhiễu -> CURATE tự sửa
    fake_report = {
        "audio_file": "sample.webm",
        "tempo_bpm": 120.0,
        "key_top": [["F# minor", 0.72]],
        "tonic_used": "F#",
        "downbeat_phase_confidence": 0.25,
        "loop_8bar_consensus": [{"bar": i + 1, "chords": "F#m7"} for i in range(8)],
        "sections": [
            {"start_s": 0.0, "end_s": 30.0, "bars": 15.0, "rms_db": -16.0, "suggested_role": "Intro", "suggested_intensity": 0},
            {"start_s": 30.0, "end_s": 60.0, "bars": 15.0, "rms_db": -10.0, "suggested_role": "Chorus", "suggested_intensity": 3},
        ],
        "lyrics_source": "file:sample.lrc",
        "lyrics_analysis": {
            "available": True,
            "syllables_per_sec": 2.1,
            "bang_trac_ratio_pct": {"bằng (ngang+huyền)": 65.0, "trắc (sắc+hỏi+ngã+nặng)": 35.0},
        },
    }
    raw_lyrics = [
        {"start_s": 16.0, "text": "Đại dương mênh mông như là con tim của em"},
        {"start_s": 32.0, "text": "Nhiều khi anh muốn cắt đôi con tim mình"},
    ]
    ev = [EvidenceItem(source_id="audio:1234", kind="audio", uri="sample.webm", collected_at="2026-12-09T00:00:00Z", ok=True)]

    ctx = curate_music_context(
        title="Lênh Đênh Test",
        audio_path=tmp_path / "sample.webm",
        lyrics_path=None,
        custom_blueprint_path=None,
        evidence=ev,
        raw_lyric_lines=raw_lyrics,
        analysis_report=fake_report,
        budget=HarnessBudget(),
    )
    # Rút ngắn bài xuống 2 đoạn ngắn để render MP3 test cực nhanh (~2s)
    ctx.blueprint["sections"] = [
        {"name": "Intro", "loop": "A", "bars": 4, "intensity": 0, "start_s_orig": 0.0, "end_s_orig": 15.5},
        {"name": "Chorus", "loop": "B", "bars": 4, "intensity": 3, "start_s_orig": 16.0, "end_s_orig": 35.0},
    ]

    mid_path = tmp_path / "acoustic_piano_unplugged.mid"
    meta = midi_gen.generate_cover_midi(ctx.blueprint, mid_path, style="acoustic_piano_unplugged", transpose=-2)
    mp3_path = tmp_path / "acoustic_piano_unplugged.mp3"
    mp3_info = audio_renderer.render_midi_to_mp3(mid_path, mp3_path)
    guide_path = tmp_path / "cover_guide_acoustic_piano_unplugged.md"
    guide_path.write_text(
        midi_gen.build_cover_guide_markdown(meta, ctx.blueprint, report=fake_report, lyrics_lines=ctx.lyric_lines, audio_info=mp3_info),
        encoding="utf-8",
    )
    bp_path = tmp_path / "blueprint_curated.json"
    bp_path.write_text(json.dumps(ctx.blueprint, ensure_ascii=False), encoding="utf-8")

    gates = verify_music_cover_outputs(
        ctx,
        {
            "blueprint_path": str(bp_path),
            "generated": [{"style": "acoustic_piano_unplugged", "meta": meta, "midi_path": str(mid_path), "guide_path": str(guide_path), "mp3_info": mp3_info}],
        },
        render_mp3=True,
    )
    blockers = [g for g in gates if g.severity == "blocker"]
    assert all(g.passed for g in blockers), [(g.gate_id, g.detail) for g in blockers if not g.passed]
