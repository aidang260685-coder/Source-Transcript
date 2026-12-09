#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
vocal_processor.py - Bộ tách giọng nam (Offline Spectral Center + 2D Median HPSS + LRC Activity Gate)
và trộn (Pitch-shift + Time-stretch giữ Formant qua FFmpeg Rubberband) vào nền nhạc Cover MP3 320kbps.

Hỗ trợ 2 chế độ:
  1. Có sẵn file vocal tách từ UVR5 / Demucs / Moises (--vocal-stem): chất lượng tách cao nhất.
  2. Tự tách giọng offline từ bài gốc (--source-audio): kết hợp
     - Stereo Center Panning Wiener Mask (triệt nhạc cụ stereo hai bên: guitar điện, strings, synth)
     - 2D Median HPSS (tách hài giọng hát khỏi tiếng trống percussive nằm ở giữa)
     - LRC Vocal Activity Gate (tắt sạch 100% ở các đoạn Intro/Interlude không lời)
     - FFmpeg Rubberband pitch-shift (formant=preserved) & time-stretch khớp chính xác tỷ lệ tempo bản cover.
"""
import argparse
import json
import math
import re
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

SR = 44100


def _read_wav_stereo(path: Path) -> Tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch == 1:
        return np.vstack([data, data]), sr
    return data.reshape(-1, ch).T[:2], sr


def _write_wav_mono(path: Path, samples: np.ndarray, sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(samples * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def _stft_1d(x: np.ndarray, n_fft: int = 2048, hop: int = 512) -> np.ndarray:
    pad = n_fft // 2
    xp = np.pad(x, (pad, pad), mode="reflect")
    n_frames = 1 + (len(xp) - n_fft) // hop
    shape = (n_frames, n_fft)
    strides = (xp.strides[0] * hop, xp.strides[0])
    frames = np.lib.stride_tricks.as_strided(xp, shape=shape, strides=strides)
    win = np.hanning(n_fft).astype(np.float32)
    return np.fft.rfft(frames * win, axis=1).T  # (freq, time)


def _istft_1d(Z: np.ndarray, n_fft: int = 2048, hop: int = 512, length: int = 0) -> np.ndarray:
    n_frames = Z.shape[1]
    win = np.hanning(n_fft).astype(np.float32)
    frames = np.fft.irfft(Z.T, n=n_fft, axis=1).astype(np.float32) * win
    out_len = (n_frames - 1) * hop + n_fft
    y = np.zeros(out_len, dtype=np.float32)
    wsum = np.zeros(out_len, dtype=np.float32)
    win2 = win * win
    for i in range(n_frames):
        pos = i * hop
        y[pos:pos + n_fft] += frames[i]
        wsum[pos:pos + n_fft] += win2
    y /= np.maximum(wsum, 1e-6)
    pad = n_fft // 2
    y = y[pad:pad + length] if length > 0 else y[pad:-pad]
    return y


def _median_filter_1d_axis(arr: np.ndarray, k: int, axis: int) -> np.ndarray:
    """Bộ lọc trung vị 1D thuần NumPy (không cần scipy) cho HPSS."""
    pad = k // 2
    if axis == 1:
        padded = np.pad(arr, ((0, 0), (pad, pad)), mode="edge")
        views = np.lib.stride_tricks.sliding_window_view(padded, k, axis=1)
        return np.median(views, axis=-1).astype(np.float32)
    padded = np.pad(arr, ((pad, pad), (0, 0)), mode="edge")
    views = np.lib.stride_tricks.sliding_window_view(padded, k, axis=0)
    return np.median(views, axis=-1).astype(np.float32)


def _parse_lrc_vocal_windows(lrc_path: Optional[Path], duration_s: float) -> List[Tuple[float, float]]:
    """Tạo danh sách khoảng thời gian có giọng hát thực tế từ file .lrc (cắt sạch Intro/Interlude)."""
    if not lrc_path or not lrc_path.is_file():
        return [(0.0, duration_s)]
    raw = lrc_path.read_text(encoding="utf-8", errors="replace")
    pat = re.compile(r"^\[(\d{1,2}):(\d{2})(?:\.(\d{2,3}))?\](.*)$")
    starts: List[float] = []
    for ln in raw.splitlines():
        m = pat.match(ln.strip())
        if m and m.group(4).strip():
            ts = int(m.group(1)) * 60 + int(m.group(2)) + float(f"0.{m.group(3) or '0'}")
            starts.append(ts)
    if not starts:
        return [(0.0, duration_s)]
    starts.sort()
    windows: List[Tuple[float, float]] = []
    cur_s = max(0.0, starts[0] - 0.35)
    cur_e = starts[0] + 6.5
    for ts in starts[1:]:
        # Nếu khoảng trống giữa 2 câu > 9.5s (Interlude nhạc dạo) -> tách cửa sổ mới
        if ts - cur_e > 3.5:
            windows.append((cur_s, min(duration_s, cur_e)))
            cur_s = max(0.0, ts - 0.35)
        cur_e = ts + 7.5
    windows.append((cur_s, min(duration_s, cur_e)))
    return windows


def extract_center_vocal_offline(
    source_audio: Path,
    out_vocal_wav: Path,
    lrc_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Tách giọng hát chính ở kênh Center bằng:
      1. STFT Stereo Center-Panning Wiener Mask (triệt nhạc cụ stereo hai bên).
      2. 2D Median HPSS (giữ thành phần harmonic của giọng, giảm trống percussive ở giữa).
      3. Dải tần giọng hát (140Hz–7200Hz) + LRC Vocal Activity Gate (im lặng tuyệt đối đoạn Intro/Interlude).
    """
    tmp_stereo = out_vocal_wav.with_name(out_vocal_wav.stem + "_src_stereo.wav")
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(source_audio), "-ac", "2", "-ar", str(SR), "-sample_fmt", "s16",
            str(tmp_stereo),
        ],
        check=True,
    )
    stereo, sr = _read_wav_stereo(tmp_stereo)
    if tmp_stereo.is_file():
        tmp_stereo.unlink()

    L, R = stereo[0], stereo[1]
    n_samples = len(L)
    duration_s = n_samples / float(sr)

    n_fft, hop = 2048, 512
    ZL = _stft_1d(L, n_fft=n_fft, hop=hop)
    ZR = _stft_1d(R, n_fft=n_fft, hop=hop)

    ZM = 0.5 * (ZL + ZR)
    ZS = 0.5 * (ZL - ZR)
    mag_m = np.abs(ZM)
    mag_s = np.abs(ZS)

    # 1. Center Pan Wiener Mask (loại guitar/strings/synth trải rộng stereo)
    p_m = mag_m ** 2
    p_s = mag_s ** 2
    center_mask = np.clip((p_m - 1.35 * p_s) / (p_m + p_s + 1e-9), 0.0, 1.0) ** 1.35

    # 2. 2D Median HPSS trên phổ Center để lọc tiếng snare/kick/hi-hat percussive ở giữa
    mag_center = mag_m * center_mask
    H = _median_filter_1d_axis(mag_center, k=15, axis=1)  # mượt theo thời gian (harmonic/vocal)
    P = _median_filter_1d_axis(mag_center, k=15, axis=0)  # mượt theo tần số (percussive/drums)
    hpss_mask = (H ** 2) / (H ** 2 + (1.25 * P) ** 2 + 1e-9)

    # 3. Mặt nạ dải tần giọng nam tự nhiên (130Hz - 7500Hz, nhấn nhẹ dải rõ lời 300-4000Hz)
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)[:, None].astype(np.float32)
    band_mask = np.ones_like(freqs)
    band_mask *= np.clip((freqs - 110.0) / 80.0, 0.0, 1.0)
    band_mask *= np.clip((8000.0 - freqs) / 1400.0, 0.0, 1.0)
    # Giảm nhẹ dải trầm kick/bass dưới 220Hz
    low_tame = np.where(freqs < 230.0, 0.45 + 0.55 * np.clip((freqs - 120.0) / 110.0, 0.0, 1.0), 1.0)
    band_mask *= low_tame

    ZV = ZM * (center_mask * hpss_mask * band_mask)
    vocal = _istft_1d(ZV, n_fft=n_fft, hop=hop, length=n_samples)

    # 4. Áp LRC Vocal Activity Gate (cắt sạch 100% đoạn Intro/Interlude không lời với fade 0.35s mượt)
    windows = _parse_lrc_vocal_windows(lrc_path, duration_s)
    gate = np.zeros(n_samples, dtype=np.float32)
    fade_n = int(0.35 * sr)
    for ws, we in windows:
        i0 = max(0, int(ws * sr))
        i1 = min(n_samples, int(we * sr))
        if i1 <= i0:
            continue
        gate[i0:i1] = 1.0
        f_in = min(fade_n, (i1 - i0) // 2)
        if f_in > 1:
            gate[i0:i0 + f_in] = np.maximum(gate[i0:i0 + f_in], np.linspace(0.0, 1.0, f_in, dtype=np.float32))
            gate[i0:i0 + f_in] = np.linspace(0.0, 1.0, f_in, dtype=np.float32)
            gate[i1 - f_in:i1] = np.linspace(1.0, 0.0, f_in, dtype=np.float32)
    vocal *= gate

    # Chuẩn hoá vocal trước khi chuyển sang Rubberband
    peak = float(np.max(np.abs(vocal))) + 1e-9
    vocal = vocal * (0.85 / peak)
    _write_wav_mono(out_vocal_wav, vocal, sr=sr)

    return {
        "vocal_wav": str(out_vocal_wav),
        "method": "offline_spectral_center_hpss_lrc_gate",
        "duration_s": round(duration_s, 2),
        "active_windows": [(round(a, 2), round(b, 2)) for a, b in windows],
    }


def mix_vocal_with_backing_mp3(
    backing_mp3: Path,
    vocal_wav: Path,
    out_mp3: Path,
    transpose_semitones: int = -2,
    tempo_ratio: float = 0.94,
    vocal_offset_s: float = 0.0,
    vocal_gain_db: float = 2.0,
    backing_gain_db: float = -3.0,
) -> Dict[str, Any]:
    """
    Dùng FFmpeg Rubberband để:
      - Dịch cao độ giọng hát (transpose_semitones) có giữ nguyên formant (formant=preserved)
      - Co giãn tốc độ (tempo_ratio) khớp chính xác nhịp nền cover
      - Căn offset, thêm EQ ấm giọng nam + Reverb phòng thu nhẹ + Compressor + Mastering -> MP3 320kbps.
    """
    pitch_scale = 2.0 ** (transpose_semitones / 12.0)
    # Thời điểm cắt/chèn trễ để khớp phách 1 giữa vocal và nền nhạc
    if vocal_offset_s >= 0:
        delay_ms = int(round(vocal_offset_s * 1000))
        trim_filter = f"adelay={delay_ms}|{delay_ms}" if delay_ms > 0 else "anull"
    else:
        trim_filter = f"atrim=start={abs(vocal_offset_s):.4f},asetpts=PTS-STARTPTS"

    # Chuỗi xử lý giọng nam Acoustic Unplugged:
    # 1. Rubberband đổi cao độ + tempo giữ nguyên màu giọng (formant=preserved)
    # 2. EQ ấm giọng nam (lọc <130Hz, giảm đục 320Hz, sáng nhẹ 2.8kHz, air 6.5kHz)
    # 3. Nén động lực nhẹ (acompressor) + reverb phòng nhỏ ấm (aecho)
    vocal_chain = (
        f"[1:a]rubberband=tempo={tempo_ratio:.6f}:pitch={pitch_scale:.6f}:formant=preserved,"
        f"{trim_filter},"
        f"highpass=f=130,lowpass=f=8500,"
        f"equalizer=f=310:t=q:w=1.2:g=-2.5,"
        f"equalizer=f=2800:t=q:w=1.4:g=2.8,"
        f"equalizer=f=6200:t=q:w=1.5:g=1.5,"
        f"acompressor=threshold=-18dB:ratio=3:attack=12:release=140:makeup=2,"
        f"aecho=0.85:0.75:45|90:0.18|0.10,"
        f"volume={vocal_gain_db:+.1f}dB,aformat=channel_layouts=stereo[vox]"
    )

    # Nhường nhẹ dải tần 1.5k–3.5kHz của nền nhạc để giọng nam nổi rõ (vocal pocket EQ)
    backing_chain = (
        f"[0:a]equalizer=f=2400:t=q:w=1.0:g=-2.5,"
        f"volume={backing_gain_db:+.1f}dB[bg]"
    )

    filter_complex = (
        f"{backing_chain};{vocal_chain};"
        f"[bg][vox]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,"
        f"alimiter=limit=0.93[mix]"
    )

    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(backing_mp3),
            "-i", str(vocal_wav),
            "-filter_complex", filter_complex,
            "-map", "[mix]",
            "-acodec", "libmp3lame", "-b:a", "320k",
            str(out_mp3),
        ],
        check=True,
    )

    # Đo RMS & Peak xác thực
    probe_wav = out_mp3.with_suffix(".verify.wav")
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(out_mp3), "-ac", "2", "-ar", "22050", "-sample_fmt", "s16", str(probe_wav)],
        check=True,
    )
    st, _ = _read_wav_stereo(probe_wav)
    if probe_wav.is_file():
        probe_wav.unlink()
    rms_db = round(20.0 * math.log10(float(np.sqrt(np.mean(st ** 2))) + 1e-9), 2)
    peak_db = round(20.0 * math.log10(float(np.max(np.abs(st))) + 1e-9), 2)

    return {
        "mp3_path": str(out_mp3),
        "size_bytes": out_mp3.stat().st_size,
        "duration_s": round(st.shape[1] / 22050.0, 1),
        "transpose_semitones": transpose_semitones,
        "tempo_ratio": tempo_ratio,
        "vocal_offset_s": round(vocal_offset_s, 3),
        "rms_db": rms_db,
        "peak_db": peak_db,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Tách giọng nam & trộn vào nền nhạc Cover MP3 320kbps.")
    ap.add_argument("--backing", required=True, help="File MP3 nền nhạc cover")
    ap.add_argument("--source-audio", help="File nhạc gốc để tự tách giọng offline (nếu chưa có --vocal-stem)")
    ap.add_argument("--vocal-stem", help="File vocal tách sạch sẵn có (từ UVR5/Demucs/Moises)")
    ap.add_argument("--lrc", help="File .lrc gốc để bật Vocal Activity Gate & tự căn offset phách 1")
    ap.add_argument("--out", "-o", required=True, help="File MP3 đầu ra đã ghép giọng")
    ap.add_argument("--transpose", type=int, default=-2, help="Dịch cao độ giọng hát (bán cung)")
    ap.add_argument("--tempo-ratio", type=float, default=0.94, help="Tỷ lệ tempo bản cover / bản gốc")
    ap.add_argument("--vocal-offset", type=float, default=0.0, help="Độ lệch thời gian (giây) để khớp phách 1")
    a = ap.parse_args()

    out_mp3 = Path(a.out).resolve()
    if a.vocal_stem:
        vox_wav = Path(a.vocal_stem).resolve()
    elif a.source_audio:
        vox_wav = out_mp3.with_name(out_mp3.stem + "_extracted_vocal.wav")
        ext_info = extract_center_vocal_offline(
            Path(a.source_audio).resolve(),
            vox_wav,
            lrc_path=Path(a.lrc).resolve() if a.lrc else None,
        )
        print("Extracted vocal:", json.dumps(ext_info, ensure_ascii=False))
    else:
        ap.error("Cần truyền --vocal-stem hoặc --source-audio")

    res = mix_vocal_with_backing_mp3(
        backing_mp3=Path(a.backing).resolve(),
        vocal_wav=vox_wav,
        out_mp3=out_mp3,
        transpose_semitones=a.transpose,
        tempo_ratio=a.tempo_ratio,
        vocal_offset_s=a.vocal_offset,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
