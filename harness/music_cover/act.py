# -*- coding: utf-8 -*-
"""
Pha 3: ACT — Bộ điều phối thực thi công cụ theo allowlist & timeout cho pipeline Cover Nhạc.
Gọi các công cụ chuẩn:
  - dsp_analyze   : doc/Skill/phan-tich-va-viet-nhac/scripts/phan_tich_nhac.py
  - midi_generate : doc/Skill/phan-tich-va-viet-nhac/scripts/tao_midi_cover.py
  - mp3_render    : doc/Skill/phan-tich-va-viet-nhac/scripts/render_midi_audio.py
"""
import json
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional

from .schemas import CuratedMusicContext, HarnessBudget

BASE_DIR = Path(__file__).resolve().parent.parent.parent
SKILL_SCRIPTS = BASE_DIR / "doc" / "Skill" / "phan-tich-va-viet-nhac" / "scripts"
if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))

import render_midi_audio as audio_renderer  # noqa: E402
import tao_midi_cover as midi_gen  # noqa: E402
import vocal_processor  # noqa: E402

ALLOWED_TOOLS = {
    "dsp_analyze": SKILL_SCRIPTS / "phan_tich_nhac.py",
    "midi_generate": SKILL_SCRIPTS / "tao_midi_cover.py",
    "mp3_render": SKILL_SCRIPTS / "render_midi_audio.py",
    "vocal_mix": SKILL_SCRIPTS / "vocal_processor.py",
}


def run_dsp_analysis_tool(
    audio_path: Path,
    out_dir: Path,
    title: str,
    lyrics_path: Optional[Path],
    tonic: Optional[str],
    sections: int,
    transcribe: bool,
    no_vocal: bool,
    budget: HarnessBudget,
) -> Dict[str, Any]:
    """Chạy công cụ dsp_analyze trong allowlist với timeout cứng."""
    script = ALLOWED_TOOLS["dsp_analyze"]
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable, str(script),
        str(audio_path),
        "--out", str(out_dir),
        "--title", title,
        "--sections", str(sections),
    ]
    if lyrics_path and lyrics_path.is_file():
        cmd += ["--lyrics", str(lyrics_path)]
    if tonic:
        cmd += ["--tonic", tonic]
    if transcribe:
        cmd.append("--transcribe")
    if no_vocal:
        cmd.append("--no-vocal")

    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=budget.tool_timeout_seconds,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Tool dsp_analyze thất bại (exit {proc.returncode}): {proc.stderr.strip()}")
    return json.loads((out_dir / "bao_cao.json").read_text(encoding="utf-8"))


def execute_cover_generation(
    ctx: CuratedMusicContext,
    staging_dir: Path,
    styles: List[str],
    transpose: int = 0,
    tempo_override: Optional[float] = None,
    render_mp3: bool = False,
    with_vocal: bool = False,
    vocal_stem_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Thực thi pha ACT trong vùng staging (chưa publish ra output/):
      1. Lưu blueprint đã qua pha CURATE (`blueprint_curated.json`).
      2. Sinh MIDI 4-track + kiểm chứng ngược cho từng phong cách.
      3. Nếu render_mp3=True: tổng hợp MIDI -> MP3 320kbps.
      4. Xuất Cover Guide (.md) kèm Cue Sheet + Mức độ tin cậy + file .lrc co giãn tempo.
      5. Xuất bảng so sánh `so_sanh_phong_cach.md` nếu >= 2 phong cách.
    """
    staging_dir.mkdir(parents=True, exist_ok=True)
    bp_out = staging_dir / "analysis" / "blueprint_curated.json"
    bp_out.parent.mkdir(parents=True, exist_ok=True)
    bp_out.write_text(
        unicodedata.normalize("NFC", json.dumps(ctx.blueprint, ensure_ascii=False, indent=2)),
        encoding="utf-8",
    )

    generated: List[Dict[str, Any]] = []
    for st_name in styles:
        if st_name not in midi_gen.STYLES:
            raise ValueError(f"Phong cách không thuộc allowlist: {st_name}")

        midi_path = staging_dir / f"{st_name}.mid"
        meta = midi_gen.generate_cover_midi(
            ctx.blueprint,
            midi_path,
            style=st_name,
            transpose=transpose,
            tempo_override=tempo_override,
        )

        audio_info: Optional[Dict[str, Any]] = None
        vocal_mix_info: Optional[Dict[str, Any]] = None
        if render_mp3 or with_vocal or vocal_stem_path:
            mp3_path = staging_dir / f"{ctx.audio_path.stem}_cover_{st_name}.mp3"
            audio_info = audio_renderer.render_midi_to_mp3(midi_path, mp3_path)

            if with_vocal or vocal_stem_path:
                vox_wav = vocal_stem_path
                if vox_wav is None:
                    vox_wav = staging_dir / f"{ctx.audio_path.stem}_extracted_vocal.wav"
                    if not vox_wav.is_file():
                        vocal_processor.extract_center_vocal_offline(
                            ctx.audio_path,
                            vox_wav,
                            lrc_path=ctx.lyrics_path,
                        )
                # Tự tính vocal_offset_s khớp phách 1 của đoạn có lời đầu tiên
                vocal_offset_s = 0.0
                if ctx.vocal_onset_s is not None and len(meta["sections"]) >= 2:
                    first_vocal_sec_s = meta["sections"][1]["start_s"]
                    stretched_onset_s = ctx.vocal_onset_s / max(0.2, meta["tempo_ratio"])
                    vocal_offset_s = first_vocal_sec_s - stretched_onset_s

                vocal_mp3 = staging_dir / f"{ctx.audio_path.stem}_cover_{st_name}_male_vocal.mp3"
                vocal_mix_info = vocal_processor.mix_vocal_with_backing_mp3(
                    backing_mp3=mp3_path,
                    vocal_wav=vox_wav,
                    out_mp3=vocal_mp3,
                    transpose_semitones=transpose,
                    tempo_ratio=meta["tempo_ratio"],
                    vocal_offset_s=vocal_offset_s,
                )
                # Giữ mp3_info trỏ tới bản có giọng hát để Gate 8 kiểm định luôn bản hoàn chỉnh
                audio_info = vocal_mix_info

        scaled_lrc_path: Optional[Path] = None
        if ctx.lyrics_path and ctx.lyrics_path.suffix.lower() == ".lrc":
            scaled_lrc_path = midi_gen.export_scaled_lrc(
                ctx.lyrics_path,
                tempo_ratio=meta["tempo_ratio"],
                out_lrc_path=staging_dir / f"{st_name}_cover.lrc",
                title=ctx.title,
                style_label=meta["style_label"],
            )

        guide_md = midi_gen.build_cover_guide_markdown(
            meta,
            ctx.blueprint,
            report=ctx.analysis_report,
            lyrics_lines=ctx.lyric_lines,
            audio_info=audio_info,
        )
        guide_path = staging_dir / f"cover_guide_{st_name}.md"
        guide_path.write_text(guide_md, encoding="utf-8")

        suno_prompt_md = midi_gen.build_suno_cover_prompt(
            meta,
            ctx.blueprint,
            lyrics_lines=ctx.lyric_lines,
        )
        suno_path = staging_dir / f"suno_prompt_{st_name}.md"
        suno_path.write_text(suno_prompt_md, encoding="utf-8")

        generated.append({
            "style": st_name,
            "meta": meta,
            "midi_path": str(midi_path),
            "guide_path": str(guide_path),
            "suno_prompt_path": str(suno_path),
            "mp3_info": audio_info,
            "vocal_mix_info": vocal_mix_info,
            "scaled_lrc_path": str(scaled_lrc_path) if scaled_lrc_path else None,
        })

    comparison_path: Optional[Path] = None
    if len(generated) > 1:
        comp_lines = [
            f"# So sánh các phong cách Cover: {ctx.title}",
            "",
            "| Phong cách | Giọng | Tempo | Thời lượng | Capo Guitar | File MIDI | Hướng dẫn |",
            "| :--- | :---: | :---: | :---: | :--- | :--- | :--- |",
        ]
        for item in generated:
            m = item["meta"]
            comp_lines.append(
                f"| **{m['style_label']}** (`{m['style']}`) | `{m['new_key']}` | `{m['bpm']} BPM` | "
                f"`~{m['duration_s']}s` | {m['capo_suggestion']} | `{Path(item['midi_path']).name}` | `{Path(item['guide_path']).name}` |"
            )
        comparison_path = staging_dir / "so_sanh_phong_cach.md"
        comparison_path.write_text(unicodedata.normalize("NFC", "\n".join(comp_lines) + "\n"), encoding="utf-8")

    return {
        "blueprint_path": str(bp_out),
        "generated": generated,
        "comparison_path": str(comparison_path) if comparison_path else None,
    }
