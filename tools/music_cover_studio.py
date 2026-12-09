#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
music_cover_studio.py - Công cụ CLI chuẩn Harness Engineering 5 pha cho Phân tích & Cover Nhạc.

Luồng thực thi khép kín:
  GATHER (Audio + Lyrics + Optional Blueprint)
    -> CURATE (Lọc nhiễu, tách Intro theo vocal_onset_s, tách vòng Verse/Chorus)
    -> ACT (DSP Analyze + Blueprint + MIDI 4-track + Cover Guide + LRC co giãn + MP3 320kbps)
    -> VERIFY (8 Cổng Kiểm Chứng Tất Định Độc Lập)
    -> RETRY (Tự sửa có chẩn đoán, tối đa max_retries=2, vượt trần thì escalate)
    -> PUBLISHABLE GATE (Chỉ status=verified mới promote ra output/ và ghi log runs/music_cover_<run_id>.jsonl)

Ví dụ:
  # Tạo MP3 Cover Acoustic / Piano Unplugged (Hướng 1)
  .venv\\Scripts\\python.exe tools\\music_cover_studio.py -i "LÊNH_ĐÊNH_(feat._KOALAOKE)_-_THE_MASKED_SINGER_VIETNAM_2026.webm" --styles acoustic_piano_unplugged --transpose -2 --render-mp3

  # Xuất nhiều phong cách để so sánh
  .venv\\Scripts\\python.exe tools\\music_cover_studio.py -i "<ten_file>" --styles acoustic_piano_unplugged,lofi_chill,bossa_nova
"""
import argparse
import subprocess
import sys
from pathlib import Path
from typing import Optional

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from harness.music_cover import HarnessBudget, MusicCoverHarnessRunner  # noqa: E402

SKILL_SCRIPTS = BASE_DIR / "doc" / "Skill" / "phan-tich-va-viet-nhac" / "scripts"
MIDI_SCRIPT = SKILL_SCRIPTS / "tao_midi_cover.py"


def resolve_audio_input(input_arg: Optional[str]) -> Path:
    music_dir = BASE_DIR / "input" / "music"
    valid_exts = {".mp3", ".wav", ".m4a", ".webm", ".flac", ".ogg", ".mp4", ".aac"}
    if input_arg:
        p = Path(input_arg)
        if p.is_file():
            return p.resolve()
        if (music_dir / p.name).is_file():
            return (music_dir / p.name).resolve()
        sys.exit(f"❌ Không tìm thấy file âm thanh: {input_arg} (đã kiểm tra cả input/music/)")

    files = sorted(f for f in music_dir.glob("*") if f.is_file() and f.suffix.lower() in valid_exts)
    if len(files) == 1:
        return files[0].resolve()
    if not files:
        sys.exit("❌ Thư mục input/music/ chưa có file nhạc nào.")
    print("⚠️ Có nhiều file nhạc trong input/music/, hãy truyền tham số -i \"<tên_file>\":")
    for idx, f in enumerate(files, 1):
        print(f"   [{idx}] {f.name}")
    sys.exit(1)


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Music Cover Studio (Harness Engineering 5 pha + 8 Cổng Kiểm Chứng + Render MP3 320kbps)."
    )
    ap.add_argument("--input", "-i", help="File âm thanh đầu vào (tên file trong input/music/ hoặc đường dẫn)")
    ap.add_argument("--lyrics", "-l", help="File lời bài hát .lrc/.txt (bỏ trống để tự tìm trong input/lyrics/)")
    ap.add_argument("--blueprint", "-bp", help="Dùng sẵn file blueprint JSON tùy chỉnh")
    ap.add_argument("--title", "-t", help="Tên bài hát")
    ap.add_argument("--tonic", help="Ép giọng chủ (vd: F#, E, B, A)")
    ap.add_argument("--sections", type=int, default=9, help="Số phân đoạn cấu trúc (mặc định: 9)")
    ap.add_argument("--styles", help="Danh sách phong cách cách nhau dấu phẩy (mặc định: acoustic_piano_unplugged)")
    ap.add_argument("--all-styles", action="store_true", help="Sinh toàn bộ 10 phong cách cover để so sánh")
    ap.add_argument("--transpose", type=int, default=0, help="Dịch giọng (+/- số bán cung)")
    ap.add_argument("--tempo", type=float, help="Ghi đè tempo BPM cụ thể")
    ap.add_argument("--render-mp3", action="store_true", help="Tổng hợp MIDI -> MP3 320kbps Acoustic/Piano Backing Track")
    ap.add_argument("--with-vocal", action="store_true", help="Tự tách giọng hát offline từ bài gốc (Center+HPSS+LRC Gate) và trộn vào MP3 cover")
    ap.add_argument("--vocal-stem", help="Đường dẫn file vocal tách sạch sẵn có (UVR5/Demucs/Moises) để trộn vào MP3 cover")
    ap.add_argument("--transcribe", action="store_true", help="Thử tách lời bằng faster-whisper local nếu chưa có file lời")
    ap.add_argument("--no-vocal", action="store_true", help="Bỏ qua ước lượng âm vực giai điệu")
    ap.add_argument("--max-retries", type=int, default=2, help="Trần số lần retry khi fail cổng kiểm chứng (mặc định: 2)")
    ap.add_argument("--outdir", "-o", help="Thư mục xuất bản tùy chỉnh")
    ap.add_argument("--list-styles", action="store_true", help="Liệt kê 10 phong cách hỗ trợ")
    a = ap.parse_args()

    if a.list_styles:
        subprocess.run([sys.executable, str(MIDI_SCRIPT), "--list-styles"], check=True)
        return

    audio_path = resolve_audio_input(a.input)
    lyrics_path = Path(a.lyrics).resolve() if a.lyrics else None
    blueprint_path = Path(a.blueprint).resolve() if a.blueprint else None

    if a.all_styles:
        sys.path.insert(0, str(SKILL_SCRIPTS))
        import tao_midi_cover as midi_gen
        target_styles = list(midi_gen.STYLES.keys())
    elif a.styles:
        target_styles = [s.strip() for s in a.styles.split(",") if s.strip()]
    else:
        target_styles = ["acoustic_piano_unplugged"]

    print("=" * 76)
    print("🎼 KTT MUSIC COVER STUDIO — HARNESS ENGINEERING 5 PHA + 8 CỔNG KIỂM CHỨNG")
    print(f"🎵 Audio     : {audio_path.name}")
    print(f"🎹 Styles    : {', '.join(target_styles)}")
    print(f"🎧 Render MP3: {'CÓ (320kbps Acoustic/Piano Synth)' if a.render_mp3 else 'Không (chỉ MIDI + Guide)'}")
    print("=" * 76)

    runner = MusicCoverHarnessRunner(budget=HarnessBudget(max_retries=a.max_retries))
    result = runner.run(
        audio_path=audio_path,
        styles=target_styles,
        title=a.title,
        lyrics_path=lyrics_path,
        blueprint_path=blueprint_path,
        tonic=a.tonic,
        sections=a.sections,
        transpose=a.transpose,
        tempo_override=a.tempo,
        render_mp3=a.render_mp3,
        with_vocal=a.with_vocal,
        vocal_stem_path=Path(a.vocal_stem).resolve() if a.vocal_stem else None,
        transcribe=a.transcribe,
        no_vocal=a.no_vocal,
        publish_dir=Path(a.outdir).resolve() if a.outdir else None,
    )

    print("\n📋 KẾT QUẢ 8 CỔNG KIỂM CHỨNG ĐỘC LẬP (VERIFY GATES):")
    for g in result.gates:
        icon = "✅" if g.passed else ("❌" if g.severity == "blocker" else "⚠️")
        print(f"   {icon} [{g.gate_id}] {g.name}: {g.detail}")

    print("\n" + "=" * 76)
    print(f"📌 Trạng thái : {result.status.upper()} | Publishable: {result.publishable} | Lần thử: {result.attempts}")
    print(f"📁 Thư mục    : {result.output_dir}")
    print(f"🧾 Trace JSONL: {result.trace_path}")
    if result.publishable:
        for item in result.artifacts.get("generated", []):
            m = item["meta"]
            mp3_str = f" | MP3: {Path(item['mp3_info']['mp3_path']).name}" if item.get("mp3_info") else ""
            print(f"   ✓ {item['style']:24s} | Key={m['new_key']:4s} | {m['bpm']:5.1f} BPM{mp3_str}")
    else:
        print(f"⚠️ Escalation: {result.escalation_reason}")
    print("=" * 76)
    sys.exit(0 if result.publishable else 2)


if __name__ == "__main__":
    main()
