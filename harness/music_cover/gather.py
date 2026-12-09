# -*- coding: utf-8 -*-
"""Pha 1: GATHER — Thu thập nguồn độc lập có source_id, uri, timestamp và cô lập lỗi."""
import hashlib
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .schemas import EvidenceItem

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _file_source_id(prefix: str, path: Path) -> str:
    h = hashlib.sha1(str(path.name).encode("utf-8")).hexdigest()[:8]
    return f"{prefix}:{h}"


def gather_music_sources(
    audio_path: Path,
    lyrics_path: Optional[Path] = None,
    blueprint_path: Optional[Path] = None,
) -> Tuple[List[EvidenceItem], List[Dict[str, Any]]]:
    """
    Thu thập dữ liệu thô từ các nguồn local:
      1. Audio (bắt buộc)
      2. Lyrics .lrc/.txt (tùy chọn — lỗi không làm sập cả vòng)
      3. Blueprint tùy chỉnh (tùy chọn — lỗi không làm sập cả vòng)
    """
    evidence: List[EvidenceItem] = []
    lyric_lines: List[Dict[str, Any]] = []

    # 1. Audio source
    if audio_path.is_file():
        evidence.append(EvidenceItem(
            source_id=_file_source_id("audio", audio_path),
            kind="audio",
            uri=str(audio_path.relative_to(BASE_DIR)) if audio_path.is_relative_to(BASE_DIR) else audio_path.name,
            collected_at=_now_iso(),
            ok=True,
            metadata={"filename": audio_path.name, "size_bytes": audio_path.stat().st_size},
        ))
    else:
        evidence.append(EvidenceItem(
            source_id="audio:missing",
            kind="audio",
            uri=str(audio_path),
            collected_at=_now_iso(),
            ok=False,
            error=f"Không tìm thấy file âm thanh: {audio_path}",
        ))

    # 2. Lyrics source (isolated fault tolerance)
    resolved_lyr = lyrics_path
    if resolved_lyr is None and audio_path.is_file():
        lyr_dir = BASE_DIR / "input" / "lyrics"
        for ext in (".lrc", ".txt"):
            cand = lyr_dir / f"{audio_path.stem}{ext}"
            if cand.is_file():
                resolved_lyr = cand.resolve()
                break

    if resolved_lyr and resolved_lyr.is_file():
        try:
            raw = unicodedata.normalize("NFC", resolved_lyr.read_text(encoding="utf-8", errors="replace"))
            lrc_pat = re.compile(r"^\[(\d{1,2}):(\d{2})(?:\.(\d{2,3}))?\](.*)$")
            word_tag_pat = re.compile(r"<\d{1,2}:\d{2}(?:\.\d{2,3})?>\s*")
            has_ts = False
            for ln in raw.splitlines():
                ln = ln.strip()
                if not ln or re.match(r"^\[(ti|ar|al|by|re|ve|offset):", ln, re.IGNORECASE):
                    continue
                m = lrc_pat.match(ln)
                if m:
                    has_ts = True
                    ts = int(m.group(1)) * 60 + int(m.group(2)) + float(f"0.{m.group(3) or '0'}")
                    clean = re.sub(r"\s+", " ", word_tag_pat.sub("", m.group(4)).strip())
                    if clean:
                        lyric_lines.append({"start_s": round(ts, 2), "text": clean})
                elif not (ln.startswith("[") and ln.endswith("]")):
                    lyric_lines.append({"start_s": None, "text": re.sub(r"\s+", " ", ln)})

            evidence.append(EvidenceItem(
                source_id=_file_source_id("lyrics", resolved_lyr),
                kind="lyrics",
                uri=str(resolved_lyr.relative_to(BASE_DIR)) if resolved_lyr.is_relative_to(BASE_DIR) else resolved_lyr.name,
                collected_at=_now_iso(),
                ok=True,
                metadata={"filename": resolved_lyr.name, "line_count": len(lyric_lines), "has_timestamps": has_ts},
            ))
        except Exception as exc:
            evidence.append(EvidenceItem(
                source_id="lyrics:error",
                kind="lyrics",
                uri=str(resolved_lyr),
                collected_at=_now_iso(),
                ok=False,
                error=str(exc),
            ))
    else:
        evidence.append(EvidenceItem(
            source_id="lyrics:none",
            kind="lyrics",
            uri="",
            collected_at=_now_iso(),
            ok=True,
            metadata={"note": "Không có file lời trùng tên; sẽ chỉ phân tích tín hiệu audio."},
        ))

    # 3. Optional Blueprint source
    if blueprint_path:
        if blueprint_path.is_file():
            evidence.append(EvidenceItem(
                source_id=_file_source_id("blueprint", blueprint_path),
                kind="blueprint",
                uri=str(blueprint_path.relative_to(BASE_DIR)) if blueprint_path.is_relative_to(BASE_DIR) else blueprint_path.name,
                collected_at=_now_iso(),
                ok=True,
                metadata={"filename": blueprint_path.name},
            ))
        else:
            evidence.append(EvidenceItem(
                source_id="blueprint:missing",
                kind="blueprint",
                uri=str(blueprint_path),
                collected_at=_now_iso(),
                ok=False,
                error=f"Không tìm thấy blueprint: {blueprint_path}",
            ))

    return evidence, lyric_lines
