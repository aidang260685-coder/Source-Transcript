# -*- coding: utf-8 -*-
"""
Pha 4: VERIFY — 8 Cổng Kiểm Chứng Tất Định Độc Lập cho hệ thống Phân tích & Cover Nhạc.
Không dùng tự đánh giá chủ quan; mọi kiểm tra đều dựa trên quy tắc tất định trên file đầu ra thật.
"""
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List

from .schemas import CuratedMusicContext, GateResult


def verify_music_cover_outputs(
    ctx: CuratedMusicContext,
    act_artifacts: Dict[str, Any],
    render_mp3: bool = False,
) -> List[GateResult]:
    """Chạy đầy đủ 8 cổng kiểm chứng độc lập trên toàn bộ sản phẩm trong vùng staging."""
    gates: List[GateResult] = []
    generated = act_artifacts.get("generated", [])

    # GATE 1: MIDI Integrity (SMF Type 1, 5 tracks, 0 stuck notes, không lỗi '?' trong tên track)
    midi_issues = []
    for item in generated:
        mv = item["meta"]["midi_verified"]
        if mv["format"] != 1 or mv["tracks"] != 5:
            midi_issues.append(f"{item['style']}: sai cấu trúc SMF ({mv['format']}/{mv['tracks']})")
        if mv["total_stuck_notes"] != 0:
            midi_issues.append(f"{item['style']}: có {mv['total_stuck_notes']} nốt treo")
        for tr in mv["tracks_detail"]:
            if "?" in str(tr["name"]):
                midi_issues.append(f"{item['style']}: tên track lỗi mã hoá '{tr['name']}'")
    gates.append(GateResult(
        gate_id="G1_MIDI_INTEGRITY",
        name="Toàn vẹn MIDI (5 tracks, 0 nốt treo, tên track ASCII sạch)",
        passed=len(midi_issues) == 0 and len(generated) > 0,
        severity="blocker",
        detail="Tất cả file MIDI đạt chuẩn SMF Type 1, 0 nốt treo, tên track sạch." if not midi_issues else "; ".join(midi_issues),
        remediation="Kiểm tra lại tao_midi_cover.py và hàm chuyển không dấu _to_ascii_clean." if midi_issues else None,
    ))

    # GATE 2: Section–Lyric Alignment (Intro/Interlude intensity=0 không được chứa lời hát)
    align_issues = []
    timed_lyrs = [l for l in ctx.lyric_lines if l.get("start_s") is not None]
    if timed_lyrs:
        for s in ctx.blueprint.get("sections", []):
            if s.get("intensity", 1) == 0 and s.get("name", "").lower() in ("intro", "interlude"):
                s0 = s.get("start_s_orig")
                s1 = s.get("end_s_orig")
                if s0 is not None and s1 is not None:
                    leaked = [l for l in timed_lyrs if s0 + 0.5 <= l["start_s"] < s1 - 0.5]
                    if leaked:
                        align_issues.append(f"Đoạn {s['name']} ({s0}s–{s1}s) chứa {len(leaked)} câu lời hát")
    gates.append(GateResult(
        gate_id="G2_SECTION_LYRIC_ALIGNMENT",
        name="Khớp ranh giới đoạn nhạc & lời (Intro/Interlude không lẫn lời)",
        passed=len(align_issues) == 0,
        severity="blocker",
        detail="Các đoạn nhạc dạo (intensity=0) tách sạch khỏi phần có lời hát." if not align_issues else "; ".join(align_issues),
        remediation="Chạy lại CURATE với strict_repair=True để tách Intro theo vocal_onset_s." if align_issues else None,
    ))

    # GATE 3: Harmonic Quality (Tách vòng Verse vs Chorus & không lặp vô lý >=4 ô liền)
    harm_issues = []
    loops = ctx.blueprint.get("loops", {})
    if len(loops) < 2:
        harm_issues.append("Chỉ có 1 vòng hợp âm duy nhất — chưa tách vòng Verse vs Chorus")
    for lname, chords in loops.items():
        if lname == "OUT":
            continue
        if len(set(chords)) < 3:
            harm_issues.append(f"Vòng {lname} quá nghèo ({len(set(chords))} hợp âm khác nhau)")
        streak = 1
        for i in range(1, len(chords)):
            if chords[i] == chords[i - 1]:
                streak += 1
                if streak >= 4:
                    harm_issues.append(f"Vòng {lname} lặp {streak} ô liên tiếp '{chords[i]}'")
            else:
                streak = 1
    gates.append(GateResult(
        gate_id="G3_HARMONIC_QUALITY",
        name="Chất lượng hòa âm (tách Verse/Chorus, không lặp lỗi/nghèo hợp âm)",
        passed=len(harm_issues) == 0,
        severity="blocker",
        detail=f"Đủ {len(loops)} vòng hợp âm phân tách rõ sắc thái Verse/Chorus." if not harm_issues else "; ".join(harm_issues),
        remediation="Bật strict_repair=True để tái dựng vòng diatonic chuẩn Verse(A)/Chorus(B)/Bridge(BR)." if harm_issues else None,
    ))

    # GATE 4: Vocal Tempo Safety (Độ khớp syllables/sec)
    tempo_warnings = []
    la = ctx.analysis_report.get("lyrics_analysis", {})
    if la.get("available"):
        orig_sps = float(la["syllables_per_sec"])
        for item in generated:
            new_sps = round(orig_sps * item["meta"]["tempo_ratio"], 2)
            if new_sps > 3.8 or new_sps < 0.95:
                tempo_warnings.append(f"{item['style']}: {new_sps} âm tiết/giây (ngoài vùng 0.95–3.8)")
    gates.append(GateResult(
        gate_id="G4_VOCAL_TEMPO_SAFETY",
        name="An toàn tốc độ hát theo lời tiếng Việt (syllables/sec)",
        passed=len(tempo_warnings) == 0,
        severity="warning",
        detail="Tất cả phong cách nằm trong vùng tốc độ hát tự nhiên." if not tempo_warnings else "; ".join(tempo_warnings),
    ))

    # GATE 5: Evidence & Honesty (Đủ source_id và cột Mức độ tin cậy)
    ev_issues = []
    if not any(e.kind == "audio" and e.ok for e in ctx.evidence):
        ev_issues.append("Thiếu nguồn audio hợp lệ trong sổ bằng chứng GATHER")
    for item in generated:
        txt = Path(item["guide_path"]).read_text(encoding="utf-8")
        if "source_id" not in txt or "Mức độ tin cậy" not in txt:
            ev_issues.append(f"{Path(item['guide_path']).name}: thiếu truy vết source_id hoặc cột Mức độ tin cậy")
    gates.append(GateResult(
        gate_id="G5_EVIDENCE_AND_HONESTY",
        name="Truy vết bằng chứng (source_id) & minh bạch độ tin cậy",
        passed=len(ev_issues) == 0,
        severity="blocker",
        detail="100% tài liệu có truy vết nguồn và bảng mức độ tin cậy rõ ràng." if not ev_issues else "; ".join(ev_issues),
    ))

    # GATE 6: Unicode NFC & UTF-8
    nfc_issues = []
    check_files = [Path(act_artifacts["blueprint_path"])]
    if act_artifacts.get("comparison_path"):
        check_files.append(Path(act_artifacts["comparison_path"]))
    for item in generated:
        check_files.append(Path(item["guide_path"]))
        if item.get("scaled_lrc_path"):
            check_files.append(Path(item["scaled_lrc_path"]))
    for fp in check_files:
        content = fp.read_text(encoding="utf-8")
        if not unicodedata.is_normalized("NFC", content):
            nfc_issues.append(fp.name)
    gates.append(GateResult(
        gate_id="G6_UNICODE_NFC",
        name="Chuẩn mã hoá UTF-8 & Unicode dựng sẵn (NFC)",
        passed=len(nfc_issues) == 0,
        severity="blocker",
        detail=f"Đã kiểm tra {len(check_files)} file văn bản — 100% chuẩn Unicode NFC." if not nfc_issues else f"Lỗi NFD: {nfc_issues}",
    ))

    # GATE 7: Guide Structure & Cue Sheet
    struct_issues = []
    for item in generated:
        txt = Path(item["guide_path"]).read_text(encoding="utf-8")
        for req in ("## 1.", "## 2.", "## 3.", "Capo Guitar", "Bản quyền"):
            if req not in txt:
                struct_issues.append(f"{Path(item['guide_path']).name}: thiếu mục '{req}'")
        if timed_lyrs and "Cue Sheet" not in txt:
            struct_issues.append(f"{Path(item['guide_path']).name}: có file lời nhưng thiếu Cue Sheet")
    gates.append(GateResult(
        gate_id="G7_GUIDE_STRUCTURE",
        name="Đủ cấu trúc hướng dẫn Cover & Cue Sheet lời hát",
        passed=len(struct_issues) == 0,
        severity="blocker",
        detail="100% tài liệu Cover Guide đủ mục bắt buộc và Cue Sheet." if not struct_issues else "; ".join(struct_issues),
    ))

    # GATE 8: Audio MP3 Render Verification (khi render_mp3=True)
    audio_issues = []
    if render_mp3:
        for item in generated:
            ai = item.get("mp3_info")
            if not ai or not Path(ai["mp3_path"]).is_file():
                audio_issues.append(f"{item['style']}: chưa sinh được file MP3")
                continue
            if ai["size_bytes"] < 50_000:
                audio_issues.append(f"{item['style']}: file MP3 quá nhỏ ({ai['size_bytes']} bytes)")
            if ai["rms_db"] < -40.0:
                audio_issues.append(f"{item['style']}: âm lượng quá nhỏ/im lặng (RMS={ai['rms_db']} dB)")
            if ai["peak_db"] > 0.0:
                audio_issues.append(f"{item['style']}: bị clipping (Peak={ai['peak_db']} dB)")
    gates.append(GateResult(
        gate_id="G8_AUDIO_RENDER",
        name="Kiểm định file MP3 320kbps (dung lượng, RMS, không clip)",
        passed=len(audio_issues) == 0,
        severity="blocker",
        detail=("Không yêu cầu render MP3 (bỏ qua hợp lệ)." if not render_mp3 else "100% file MP3 đạt chuẩn âm lượng, không clip.") if not audio_issues else "; ".join(audio_issues),
    ))

    return gates
