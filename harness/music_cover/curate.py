# -*- coding: utf-8 -*-
"""
Pha 2: CURATE — Sàng lọc nhiễu, kiểm soát ngân sách ngữ cảnh, chẻ ranh giới Intro/Verse
theo vocal_onset_s và tách riêng vòng hợp âm Verse (Loop A) vs Chorus (Loop B).
"""
import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .schemas import CuratedMusicContext, DroppedRecord, EvidenceItem, HarnessBudget

NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
FLAT_MAP = {"Db": "C#", "Eb": "D#", "Gb": "F#", "Ab": "G#", "Bb": "A#", "Cb": "B", "Fb": "E", "E#": "F", "B#": "C"}


def _chord_from_degree(tonic_pc: int, semitones: int, quality: str) -> str:
    return NAMES[(tonic_pc + semitones) % 12] + quality


def _build_diatonic_loops(tonic: str, mode: str) -> Dict[str, List[str]]:
    """
    Dựng 4 vòng hợp âm tách biệt theo chức năng hòa âm (Verse A, Chorus B, Bridge BR, Outro OUT)
    đảm bảo tương phản rõ rệt giữa Verse (trầm lắng) và Chorus (mở sáng).
    """
    t_pc = NAMES.index(FLAT_MAP.get(tonic, tonic))
    is_minor = mode.lower().startswith("min")
    if is_minor:
        # Ví dụ trên Em: A = Em | Cmaj7 | G | D | Em | Cmaj7 | Am7 | B7
        #                B = C  | D     | Bm7 | Em | Am7 | D | G | B7
        #                BR= C  | D     | Em  | Em | Am7 | Bm7 | C | B7
        return {
            "A": [
                _chord_from_degree(t_pc, 0, "m"),
                _chord_from_degree(t_pc, 8, "maj7"),
                _chord_from_degree(t_pc, 3, ""),
                _chord_from_degree(t_pc, 10, ""),
                _chord_from_degree(t_pc, 0, "m"),
                _chord_from_degree(t_pc, 8, "maj7"),
                _chord_from_degree(t_pc, 5, "m7"),
                _chord_from_degree(t_pc, 7, "7"),
            ],
            "B": [
                _chord_from_degree(t_pc, 8, ""),
                _chord_from_degree(t_pc, 10, ""),
                _chord_from_degree(t_pc, 7, "m7"),
                _chord_from_degree(t_pc, 0, "m"),
                _chord_from_degree(t_pc, 5, "m7"),
                _chord_from_degree(t_pc, 10, ""),
                _chord_from_degree(t_pc, 3, ""),
                _chord_from_degree(t_pc, 7, "7"),
            ],
            "BR": [
                _chord_from_degree(t_pc, 8, ""),
                _chord_from_degree(t_pc, 10, ""),
                _chord_from_degree(t_pc, 0, "m"),
                _chord_from_degree(t_pc, 0, "m"),
                _chord_from_degree(t_pc, 5, "m7"),
                _chord_from_degree(t_pc, 7, "m7"),
                _chord_from_degree(t_pc, 8, ""),
                _chord_from_degree(t_pc, 7, "7"),
            ],
            "OUT": [
                _chord_from_degree(t_pc, 8, ""),
                _chord_from_degree(t_pc, 10, ""),
                _chord_from_degree(t_pc, 0, "m"),
                _chord_from_degree(t_pc, 0, "m"),
            ],
        }
    # Giọng trưởng (I - V - vi - IV mở rộng)
    return {
        "A": [
            _chord_from_degree(t_pc, 0, ""),
            _chord_from_degree(t_pc, 7, ""),
            _chord_from_degree(t_pc, 9, "m7"),
            _chord_from_degree(t_pc, 5, "maj7"),
            _chord_from_degree(t_pc, 0, ""),
            _chord_from_degree(t_pc, 7, ""),
            _chord_from_degree(t_pc, 2, "m7"),
            _chord_from_degree(t_pc, 7, "7"),
        ],
        "B": [
            _chord_from_degree(t_pc, 5, ""),
            _chord_from_degree(t_pc, 7, ""),
            _chord_from_degree(t_pc, 4, "m7"),
            _chord_from_degree(t_pc, 9, "m7"),
            _chord_from_degree(t_pc, 2, "m7"),
            _chord_from_degree(t_pc, 7, ""),
            _chord_from_degree(t_pc, 0, ""),
            _chord_from_degree(t_pc, 0, ""),
        ],
        "BR": [
            _chord_from_degree(t_pc, 2, "m7"),
            _chord_from_degree(t_pc, 5, ""),
            _chord_from_degree(t_pc, 9, "m7"),
            _chord_from_degree(t_pc, 7, ""),
            _chord_from_degree(t_pc, 5, ""),
            _chord_from_degree(t_pc, 4, "m7"),
            _chord_from_degree(t_pc, 2, "m7"),
            _chord_from_degree(t_pc, 7, "7"),
        ],
        "OUT": [
            _chord_from_degree(t_pc, 5, ""),
            _chord_from_degree(t_pc, 7, ""),
            _chord_from_degree(t_pc, 0, ""),
            _chord_from_degree(t_pc, 0, ""),
        ],
    }


def _is_chord_loop_noisy(loop: List[str]) -> bool:
    """Phát hiện vòng hợp âm DSP bị nhiễu: quá nghèo (<3 hợp âm) hoặc lặp >3 ô liền nhau hoặc xung đột trưởng/thứ cùng root liền kề."""
    if len(set(loop)) < 3:
        return True
    streak = 1
    for i in range(1, len(loop)):
        if loop[i] == loop[i - 1]:
            streak += 1
            if streak >= 4:
                return True
        else:
            streak = 1
        # Xung đột cùng root trưởng & thứ liền kề (vd: E7 cạnh Em9)
        r1 = re.match(r"^([A-G]#?)(.*)$", loop[i - 1])
        r2 = re.match(r"^([A-G]#?)(.*)$", loop[i])
        if r1 and r2 and r1.group(1) == r2.group(1):
            m1 = r1.group(2).startswith("m") and not r1.group(2).startswith("maj")
            m2 = r2.group(2).startswith("m") and not r2.group(2).startswith("maj")
            if m1 != m2:
                return True
    return False


def curate_music_context(
    title: str,
    audio_path: Path,
    lyrics_path: Optional[Path],
    custom_blueprint_path: Optional[Path],
    evidence: List[EvidenceItem],
    raw_lyric_lines: List[Dict[str, Any]],
    analysis_report: Dict[str, Any],
    budget: HarnessBudget,
    strict_repair: bool = False,
) -> CuratedMusicContext:
    """
    Sàng lọc ngữ cảnh âm nhạc + lời hát + tự động sửa các sai lệch cấu trúc/hòa âm phổ biến:
      1. Cắt ngưỡng dòng lời theo ngân sách token và khử dòng rác/ảo giác.
      2. Tách sạch ranh giới Intro (0.0s -> vocal_onset_s) để đoạn intensity=0 không chứa lời hát.
      3. Tách rõ vòng hợp âm Verse (A) vs Chorus (B) vs Bridge (BR) vs Outro (OUT), loại nhiễu hợp âm DSP.
    """
    dropped: List[DroppedRecord] = []
    clean_lyrics: List[Dict[str, Any]] = []
    hallucination_keys = ("subscribe", "ghiền mì gõ", "cảm ơn các bạn đã theo dõi")

    for ln in raw_lyric_lines:
        txt = unicodedata.normalize("NFC", re.sub(r"\s+", " ", ln["text"]).strip())
        if not txt:
            continue
        if any(hk in txt.lower() for hk in hallucination_keys):
            dropped.append(DroppedRecord(item=txt, reason="lọc ảo giác Whisper"))
            continue
        if len(clean_lyrics) >= budget.max_lyric_lines_in_context:
            dropped.append(DroppedRecord(item=txt, reason=f"vượt ngân sách {budget.max_lyric_lines_in_context} dòng lời"))
            continue
        clean_lyrics.append({"start_s": ln.get("start_s"), "text": txt})

    timed_lyrics = [l for l in clean_lyrics if l.get("start_s") is not None]
    vocal_onset_s = timed_lyrics[0]["start_s"] if timed_lyrics else None

    # Nếu người dùng truyền sẵn blueprint tùy chỉnh thì dùng thẳng (và chuẩn hoá NFC)
    if custom_blueprint_path and custom_blueprint_path.is_file():
        bp = json.loads(unicodedata.normalize("NFC", custom_blueprint_path.read_text(encoding="utf-8")))
        bp.setdefault("source_audio", audio_path.name)
    else:
        # Xây dựng blueprint chuẩn hóa từ analysis_report + vocal_onset_s
        top_key = analysis_report["key_top"][0][0] if analysis_report.get("key_top") else "F# minor"
        tonic = analysis_report.get("tonic_used", top_key.split()[0])
        mode = "minor" if "minor" in top_key.lower() else "major"
        bpm = float(analysis_report.get("tempo_bpm", 120.0))
        bar_sec = (60.0 / max(40.0, bpm)) * 4.0

        raw_loop = [x["chords"].split(" / ")[0] for x in analysis_report.get("loop_8bar_consensus", [])]
        diatonic_loops = _build_diatonic_loops(tonic, mode)

        if strict_repair or _is_chord_loop_noisy(raw_loop):
            dropped.append(DroppedRecord(
                item="loop_8bar_consensus_raw",
                reason="vòng hợp âm DSP bị nhiễu/nghèo hoặc lặp >=4 ô — đã thay bằng vòng diatonic tách Verse(A)/Chorus(B)/Bridge(BR)",
            ))
            loops = diatonic_loops
        else:
            loops = {
                "A": raw_loop,
                "B": diatonic_loops["B"],
                "BR": diatonic_loops["BR"],
                "OUT": diatonic_loops["OUT"],
            }

        # Tách đoạn chính xác theo vocal_onset_s & analysis_report["sections"]
        raw_secs = analysis_report.get("sections", [])
        curated_secs: List[Dict[str, Any]] = []

        if vocal_onset_s and vocal_onset_s >= 4.0:
            intro_bars = max(4, int(round(vocal_onset_s / bar_sec / 4.0)) * 4)
            curated_secs.append({
                "name": "Intro",
                "loop": "A",
                "bars": intro_bars,
                "intensity": 0,
                "start_s_orig": 0.0,
                "end_s_orig": round(vocal_onset_s, 1),
            })

        for idx, s in enumerate(raw_secs):
            s0, s1 = float(s["start_s"]), float(s["end_s"])
            if vocal_onset_s and s1 <= vocal_onset_s + 0.5:
                continue
            if vocal_onset_s and s0 < vocal_onset_s:
                s0 = vocal_onset_s

            sec_lyrs = [l for l in timed_lyrics if s0 - 0.3 <= l["start_s"] < s1 - 0.2]
            bars = max(4, int(round(((s1 - s0) / bar_sec) / 4.0)) * 4)
            bars = min(bars, 24)
            role = s.get("suggested_role", f"Section {idx + 1}")
            inten = int(s.get("suggested_intensity", 1))

            # Bảo vệ nguyên tắc: đoạn có lời KHÔNG được mang nhãn Intro hoặc Interlude (intensity=0)
            if sec_lyrs and (role in ("Intro", "Interlude") or inten == 0):
                role = "Verse 1" if len(curated_secs) <= 1 else "Verse / Breakdown"
                inten = 1
                dropped.append(DroppedRecord(
                    item=f"section_{idx + 1}_label",
                    reason="đoạn có lời hát nhưng bị gán intensity=0 — đã hiệu chỉnh sang Verse (intensity=1)",
                ))

            # Chọn vòng hợp âm theo vai trò (tạo tương phản Verse A vs Chorus B vs Bridge BR)
            if "Final Chorus" in role or "Chorus" in role:
                loop_key = "B"
            elif "Bridge" in role:
                loop_key = "BR"
            elif "Outro" in role:
                loop_key = "OUT"
            else:
                loop_key = "A"

            entry: Dict[str, Any] = {
                "name": role,
                "loop": loop_key,
                "bars": bars,
                "intensity": inten,
                "start_s_orig": round(s0, 1),
                "end_s_orig": round(s1, 1),
            }
            curated_secs.append(entry)

        # Đặt stop_last_bar trước Final Chorus nếu có đoạn chuyển năng lượng thấp hơn
        for i in range(len(curated_secs) - 1):
            if "Final Chorus" in curated_secs[i + 1]["name"] and curated_secs[i]["intensity"] <= 2:
                curated_secs[i]["stop_last_bar"] = True

        bp = {
            "title": unicodedata.normalize("NFC", title),
            "source_audio": audio_path.name,
            "key_tonic": tonic,
            "mode": mode,
            "tempo": bpm,
            "time_signature": "4/4",
            "style": "acoustic_piano_unplugged",
            "notes": "Blueprint đã qua pha CURATE: tách ranh giới Intro/Verse theo vocal_onset_s và tách riêng vòng hợp âm Verse (A) / Chorus (B) / Bridge (BR).",
            "loops": loops,
            "sections": curated_secs,
        }

    # Ước lượng ngân sách token (để ghi vào sổ cái CURATE)
    token_est = sum(len(l["text"].split()) for l in clean_lyrics) * 2 + len(json.dumps(bp, ensure_ascii=False)) // 4
    return CuratedMusicContext(
        title=unicodedata.normalize("NFC", title),
        audio_path=audio_path,
        lyrics_path=lyrics_path,
        custom_blueprint_path=custom_blueprint_path,
        evidence=evidence,
        dropped=dropped,
        lyric_lines=clean_lyrics,
        vocal_onset_s=vocal_onset_s,
        analysis_report=analysis_report,
        blueprint=bp,
        token_estimate=token_est,
    )
