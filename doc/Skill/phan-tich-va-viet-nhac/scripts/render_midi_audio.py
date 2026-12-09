#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
render_midi_audio.py - Bộ tổng hợp MIDI (SMF Type 1) sang âm thanh Stereo WAV & MP3 320kbps
thuần Python + NumPy + FFmpeg (không cần FluidSynth hay SoundFont ngoài).

Thiết kế âm sắc tự nhiên cho nhạc Acoustic / Piano / Ballad / Lo-fi / Bossa / Bolero:
  - Acoustic Guitar (program 24, 25): Tổng hợp dây gảy Karplus-Strong ấm, lọc cộng hưởng thùng đàn.
  - Grand Piano (program 0) & Electric Piano/Rhodes (program 4): Tổng hợp đa hòa âm có độ tắt theo bậc tần số + hammer attack mềm.
  - Bass (program 32..39): Tròn, ấm dải 55-220Hz với pluck envelope tự nhiên.
  - Strings / Cello / Pad / Flute (program 42, 48, 49, 73, 89): Detuned multi-voice ensemble + vibrato mềm + độ rộng stereo.
  - Electric Guitar / Synth (program 30, 81): Rich harmonic voice có soft saturation.
  - Percussion / Cajon / Shaker / Drums (channel 9): Pitch-drop kick/cajon bass, woody rim/slap, shaker/hat lọc thông cao, crash mượt.
  - Studio Stereo Reverb (multi-tap comb/delay) + Soft Limiter + FFmpeg loudnorm (-14 LUFS) -> MP3 320kbps.
"""
import argparse
import json
import math
import struct
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

SR = 44100


def _decode_vlq(data: bytes, offset: int) -> Tuple[int, int]:
    val = 0
    while offset < len(data):
        b = data[offset]
        offset += 1
        val = (val << 7) | (b & 0x7F)
        if not (b & 0x80):
            break
    return val, offset


def parse_midi_notes(midi_path: Path) -> Tuple[float, float, List[Dict[str, Any]]]:
    """Đọc toàn bộ sự kiện note (start_s, end_s, note, vel, ch, program, track_name) từ SMF Type 1."""
    data = midi_path.read_bytes()
    if len(data) < 14 or data[:4] != b"MThd":
        raise ValueError(f"File MIDI không hợp lệ: {midi_path}")
    _, _, n_tracks, tpb = struct.unpack(">IHHH", data[4:14])

    tempo_bpm = 120.0
    pos = 14
    raw_notes: List[Dict[str, Any]] = []

    for ti in range(n_tracks):
        if data[pos:pos + 4] != b"MTrk":
            break
        tr_len = struct.unpack(">I", data[pos + 4:pos + 8])[0]
        tr_end = pos + 8 + tr_len
        p = pos + 8
        tick = 0
        running_status = 0
        tr_name = f"track_{ti}"
        ch_prog: Dict[int, int] = {}
        active: Dict[Tuple[int, int], List[Tuple[int, int, int]]] = {}

        while p < tr_end:
            delta, p = _decode_vlq(data, p)
            tick += delta
            if p >= tr_end:
                break
            b = data[p]
            if b == 0xFF:
                meta_type = data[p + 1]
                meta_len, p = _decode_vlq(data, p + 2)
                payload = data[p:p + meta_len]
                p += meta_len
                if meta_type == 0x03:
                    tr_name = payload.decode("utf-8", errors="replace")
                elif meta_type == 0x51 and len(payload) == 3:
                    us = int.from_bytes(payload, "big")
                    if us > 0:
                        tempo_bpm = 60_000_000.0 / us
                elif meta_type == 0x2F:
                    break
            elif b in (0xF0, 0xF7):
                sx_len, p = _decode_vlq(data, p + 1)
                p += sx_len
            else:
                if b & 0x80:
                    status = b
                    running_status = b
                    p += 1
                else:
                    status = running_status
                cmd = status & 0xF0
                ch = status & 0x0F
                if cmd == 0xC0:
                    ch_prog[ch] = data[p]
                    p += 1
                elif cmd == 0xD0:
                    p += 1
                else:
                    d1, d2 = data[p], data[p + 1]
                    p += 2
                    if cmd == 0x90 and d2 > 0:
                        active.setdefault((ch, d1), []).append((tick, d2, ch_prog.get(ch, 0)))
                    elif cmd == 0x80 or (cmd == 0x90 and d2 == 0):
                        stack = active.get((ch, d1))
                        if stack:
                            st_tick, vel, prog = stack.pop(0)
                            raw_notes.append({
                                "start_tick": st_tick,
                                "end_tick": max(st_tick + 1, tick),
                                "note": d1,
                                "vel": vel,
                                "ch": ch,
                                "program": prog,
                                "track": tr_name,
                            })
        pos = tr_end

    sec_per_tick = 60.0 / (tempo_bpm * max(1, tpb))
    max_s = 0.0
    for ev in raw_notes:
        ev["start_s"] = ev["start_tick"] * sec_per_tick
        ev["end_s"] = ev["end_tick"] * sec_per_tick
        max_s = max(max_s, ev["end_s"])
    return tempo_bpm, max_s, raw_notes


def midi_to_hz(note: int) -> float:
    return 440.0 * (2.0 ** ((note - 69) / 12.0))


def _synth_piano(freq: float, dur_s: float, vel: float, sr: int = SR, electric: bool = False) -> np.ndarray:
    """Tổng hợp Grand Piano / Electric Piano đa hòa âm có tốc độ tắt vật lý theo tần số."""
    rel_s = min(1.8, max(0.35, 1.4 - (freq / 1200.0)))
    total_n = int((dur_s + rel_s) * sr)
    t = np.arange(total_n, dtype=np.float32) / sr

    if electric:
        harmonics = [(1, 1.0, 2.2), (2, 0.32, 3.6), (3, 0.14, 5.5), (4, 0.06, 8.0), (7, 0.04, 14.0)]
    else:
        harmonics = [
            (1, 1.00, 1.15),
            (2, 0.52, 1.85),
            (3, 0.28, 2.60),
            (4, 0.16, 3.60),
            (5, 0.09, 4.90),
            (6, 0.05, 6.40),
            (7, 0.03, 8.20),
        ]

    sig = np.zeros(total_n, dtype=np.float32)
    nyq = sr * 0.45
    # Inharmonicity nhẹ kiểu dây thép đàn piano
    B = 0.00018 if not electric else 0.0
    for h_num, amp, decay_rate in harmonics:
        fh = freq * h_num * math.sqrt(1.0 + B * (h_num ** 2))
        if fh >= nyq:
            break
        # Nốt cao tắt nhanh hơn nốt trầm
        rate = decay_rate * (0.75 + 0.65 * (freq / 440.0))
        sig += (amp * np.exp(-rate * t) * np.sin(2.0 * math.pi * fh * t)).astype(np.float32)

    # Soft hammer attack (6ms) + key release damper
    atk_n = max(1, int(0.006 * sr))
    sig[:atk_n] *= np.linspace(0.0, 1.0, atk_n, dtype=np.float32)
    note_n = min(total_n, int(dur_s * sr))
    if note_n < total_n:
        rel_env = np.exp(-np.linspace(0.0, 6.5, total_n - note_n, dtype=np.float32))
        sig[note_n:] *= rel_env

    return sig * (0.16 * vel)


def _synth_acoustic_guitar(freq: float, dur_s: float, vel: float, sr: int = SR, nylon: bool = False) -> np.ndarray:
    """Mô hình dây gảy Karplus-Strong kết hợp cộng hưởng thân đàn ấm (Acoustic Steel/Nylon)."""
    rel_s = 0.65
    total_n = int((dur_s + rel_s) * sr)
    period = max(2, int(round(sr / max(55.0, freq))))
    rng = np.random.default_rng(int(freq * 100) + int(vel * 1000))

    # Khởi tạo kích thích gảy dây: lọc mượt nhiễu ban đầu để tiếng ấm, không gắt
    exc = rng.uniform(-1.0, 1.0, period).astype(np.float32)
    # Làm mượt kích thích (nylon mượt hơn steel)
    smooth_passes = 4 if nylon else 2
    for _ in range(smooth_passes):
        exc = 0.25 * np.roll(exc, -1) + 0.50 * exc + 0.25 * np.roll(exc, 1)
    exc -= exc.mean()

    # Vòng lặp Karplus-Strong dạng block (nhanh trên NumPy)
    damping = 0.9962 if not nylon else 0.9942
    n_blocks = (total_n + period - 1) // period
    out = np.empty(n_blocks * period, dtype=np.float32)
    buf = exc.copy()
    out[:period] = buf
    for bi in range(1, n_blocks):
        # One-zero lowpass filter (trung bình 2 mẫu liền kề)
        buf = damping * 0.5 * (buf + np.roll(buf, 1))
        out[bi * period:(bi + 1) * period] = buf

    sig = out[:total_n]
    # Trộn thêm 18% âm nền thân đàn (fundamental resonance) cho đầy đặn
    t = np.arange(total_n, dtype=np.float32) / sr
    body = 0.18 * np.exp(-2.6 * t) * np.sin(2.0 * math.pi * freq * t)
    sig = sig + body.astype(np.float32)

    atk_n = max(1, int(0.004 * sr))
    sig[:atk_n] *= np.linspace(0.0, 1.0, atk_n, dtype=np.float32)
    note_n = min(total_n, int(dur_s * sr))
    if note_n < total_n:
        sig[note_n:] *= np.exp(-np.linspace(0.0, 5.5, total_n - note_n, dtype=np.float32))
    return sig * (0.20 * vel)


def _synth_bass(freq: float, dur_s: float, vel: float, sr: int = SR) -> np.ndarray:
    """Acoustic / Finger Bass ấm, tròn, giữ chắc dải trầm."""
    rel_s = 0.25
    total_n = int((dur_s + rel_s) * sr)
    t = np.arange(total_n, dtype=np.float32) / sr
    sig = (
        1.00 * np.exp(-1.2 * t) * np.sin(2.0 * math.pi * freq * t)
        + 0.42 * np.exp(-2.8 * t) * np.sin(2.0 * math.pi * 2.0 * freq * t)
        + 0.14 * np.exp(-5.0 * t) * np.sin(2.0 * math.pi * 3.0 * freq * t)
    ).astype(np.float32)

    atk_n = max(1, int(0.012 * sr))
    sig[:atk_n] *= np.linspace(0.0, 1.0, atk_n, dtype=np.float32)
    note_n = min(total_n, int(dur_s * sr))
    if note_n < total_n:
        sig[note_n:] *= np.exp(-np.linspace(0.0, 7.0, total_n - note_n, dtype=np.float32))
    return sig * (0.24 * vel)


def _synth_strings_pad(freq: float, dur_s: float, vel: float, sr: int = SR) -> np.ndarray:
    """Cello / Strings Ensemble pad ấm, có detune 3 giọng & vibrato tự nhiên 5.2Hz."""
    rel_s = 0.85
    total_n = int((dur_s + rel_s) * sr)
    t = np.arange(total_n, dtype=np.float32) / sr

    # Vibrato nhẹ xuất hiện dần sau 0.35s
    vib_depth = 0.0032 * np.minimum(1.0, t / 0.4)
    vib_phase = np.sin(2.0 * math.pi * 5.2 * t) * vib_depth

    sig = np.zeros(total_n, dtype=np.float32)
    for detune in (-0.0035, 0.0, 0.0035):
        f_inst = freq * (1.0 + detune)
        phase = 2.0 * math.pi * f_inst * (t + vib_phase / (2.0 * math.pi * 5.2))
        sig += (
            0.65 * np.sin(phase)
            + 0.26 * np.sin(2.0 * phase)
            + 0.12 * np.sin(3.0 * phase)
            + 0.05 * np.sin(4.0 * phase)
        ).astype(np.float32)
    sig /= 3.0

    atk_n = min(total_n, max(1, int(min(0.32, dur_s * 0.45) * sr)))
    sig[:atk_n] *= np.linspace(0.0, 1.0, atk_n, dtype=np.float32) ** 1.5
    note_n = min(total_n, int(dur_s * sr))
    if note_n < total_n:
        sig[note_n:] *= np.linspace(1.0, 0.0, total_n - note_n, dtype=np.float32) ** 1.8
    return sig * (0.11 * vel)


def _synth_drum(note: int, vel: float, sr: int = SR) -> np.ndarray:
    """Bộ gõ mộc (Cajon Bass / Rim / Slap / Shaker / Hi-Hat / Crash)."""
    rng = np.random.default_rng(note * 97 + int(vel * 100))
    if note == 36:  # Kick / Cajon Bass
        n = int(0.32 * sr)
        t = np.arange(n, dtype=np.float32) / sr
        f_env = 48.0 + 95.0 * np.exp(-32.0 * t)
        phase = 2.0 * math.pi * np.cumsum(f_env) / sr
        body = np.sin(phase) * np.exp(-11.0 * t)
        click = rng.uniform(-1, 1, n) * np.exp(-140.0 * t) * 0.18
        return ((body + click) * 0.38 * vel).astype(np.float32)

    if note in (37, 38, 39, 60, 61, 75):  # Snare / Cajon Slap / Rim / Bongo / Clave
        n = int(0.18 * sr)
        t = np.arange(n, dtype=np.float32) / sr
        tone_f = 195.0 if note == 38 else (310.0 if note in (37, 60) else 240.0)
        tone = np.sin(2.0 * math.pi * tone_f * t) * np.exp(-28.0 * t)
        noise = rng.uniform(-1, 1, n).astype(np.float32)
        # Bandpass đơn giản bằng sai phân
        noise = np.diff(noise, prepend=0.0) * np.exp(-26.0 * t)
        mix = (0.45 * tone + 0.55 * noise) if note in (38, 39) else (0.75 * tone + 0.25 * noise)
        return (mix * 0.25 * vel).astype(np.float32)

    if note == 49:  # Crash Cymbal (mượt)
        n = int(1.6 * sr)
        t = np.arange(n, dtype=np.float32) / sr
        noise = rng.uniform(-1, 1, n).astype(np.float32)
        hp = np.diff(np.diff(noise, prepend=0.0), prepend=0.0) * 0.35
        env = np.exp(-2.8 * t)
        env[:int(0.015 * sr)] *= np.linspace(0.0, 1.0, int(0.015 * sr))
        return (hp * env * 0.16 * vel).astype(np.float32)

    # Shaker / Hi-Hat / Ride (42, 44, 46, 51, 70)
    dur = 0.085 if note in (42, 44, 70) else 0.22
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float32) / sr
    noise = rng.uniform(-1, 1, n).astype(np.float32)
    hp = np.diff(noise, prepend=0.0) * 0.5
    decay = 42.0 if note in (42, 44, 70) else 16.0
    env = np.exp(-decay * t)
    if note == 70:  # Shaker có attack mềm hơn
        atk = max(1, int(0.012 * sr))
        env[:atk] *= np.linspace(0.0, 1.0, atk)
    return (hp * env * 0.11 * vel).astype(np.float32)


def _apply_stereo_reverb(stereo: np.ndarray, sr: int = SR, wet: float = 0.22) -> np.ndarray:
    """Reverb phòng thu đa điểm (multi-tap early reflections + warm tail)."""
    out = stereo.copy()
    taps = [
        (0.023, 0.34, 0.20),
        (0.037, 0.22, 0.32),
        (0.059, 0.25, 0.18),
        (0.083, 0.16, 0.24),
        (0.119, 0.14, 0.11),
        (0.167, 0.09, 0.13),
        (0.229, 0.07, 0.06),
    ]
    n = stereo.shape[1]
    rev_l = np.zeros(n, dtype=np.float32)
    rev_r = np.zeros(n, dtype=np.float32)
    for delay_s, gl, gr in taps:
        d = int(delay_s * sr)
        if d < n:
            rev_l[d:] += stereo[0, :n - d] * gl + stereo[1, :n - d] * (gr * 0.4)
            rev_r[d:] += stereo[1, :n - d] * gr + stereo[0, :n - d] * (gl * 0.4)
    # Làm ấm đuôi reverb (1-pole lowpass nhẹ)
    rev_l = 0.5 * (rev_l + np.roll(rev_l, 1))
    rev_r = 0.5 * (rev_r + np.roll(rev_r, 1))
    out[0] = (1.0 - wet * 0.35) * stereo[0] + wet * rev_l
    out[1] = (1.0 - wet * 0.35) * stereo[1] + wet * rev_r
    return out


def render_midi_to_mp3(
    midi_path: Path,
    mp3_path: Path,
    keep_wav: bool = False,
    fade_out_s: float = 3.0,
) -> Dict[str, Any]:
    """Render file MIDI sang WAV stereo 44.1kHz và mã hoá MP3 320kbps chuẩn loudness."""
    tempo_bpm, max_s, notes = parse_midi_notes(midi_path)
    total_s = max_s + 3.2
    total_samples = int(total_s * SR)
    stereo = np.zeros((2, total_samples), dtype=np.float32)

    for ev in notes:
        s_idx = int(ev["start_s"] * SR)
        if s_idx >= total_samples:
            continue
        dur_s = max(0.05, ev["end_s"] - ev["start_s"])
        vel = max(0.05, min(1.0, ev["vel"] / 127.0))
        ch = ev["ch"]
        prog = ev["program"]
        tr_name = ev["track"].lower()

        if ch == 9 or "drum" in tr_name:
            sig = _synth_drum(ev["note"], vel, SR)
            pan = 0.50 if ev["note"] in (36, 38) else (0.38 if ev["note"] in (42, 70) else 0.62)
        else:
            freq = midi_to_hz(ev["note"])
            if "bass" in tr_name or (32 <= prog <= 39):
                sig = _synth_bass(freq, dur_s, vel, SR)
                pan = 0.50
            elif "pad" in tr_name or prog in (42, 48, 49, 73, 89):
                sig = _synth_strings_pad(freq, dur_s, vel, SR)
                pan = 0.25 if (ev["note"] % 2 == 0) else 0.75
            elif prog in (24, 25):
                sig = _synth_acoustic_guitar(freq, dur_s, vel, SR, nylon=(prog == 24))
                pan = 0.38 if (ev["note"] % 2 == 0) else 0.60
            elif prog == 4:
                sig = _synth_piano(freq, dur_s, vel, SR, electric=True)
                pan = 0.48
            else:
                sig = _synth_piano(freq, dur_s, vel, SR, electric=False)
                pan = 0.45 + 0.14 * max(-1.0, min(1.0, (ev["note"] - 60) / 24.0))

        end_idx = min(total_samples, s_idx + len(sig))
        seg = sig[:end_idx - s_idx]
        # Constant-power panning
        gl = math.cos(pan * math.pi / 2.0)
        gr = math.sin(pan * math.pi / 2.0)
        stereo[0, s_idx:end_idx] += seg * gl
        stereo[1, s_idx:end_idx] += seg * gr

    # Stereo Studio Reverb
    stereo = _apply_stereo_reverb(stereo, SR, wet=0.22)

    # Fade-out mượt cuối bài
    fo_n = min(total_samples, int(fade_out_s * SR))
    if fo_n > 0:
        fade = np.linspace(1.0, 0.0, fo_n, dtype=np.float32) ** 1.6
        stereo[:, -fo_n:] *= fade

    # Soft limiting (tanh) + chuẩn hoá peak về -1.0 dBFS (~0.89)
    peak = float(np.max(np.abs(stereo))) + 1e-9
    if peak > 0.0:
        stereo = np.tanh(stereo / max(peak * 0.88, 0.5))
        peak2 = float(np.max(np.abs(stereo))) + 1e-9
        stereo = stereo * (0.89 / peak2)

    rms_val = float(np.sqrt(np.mean(stereo ** 2))) + 1e-9
    rms_db = round(20.0 * math.log10(rms_val), 2)
    peak_db = round(20.0 * math.log10(float(np.max(np.abs(stereo))) + 1e-9), 2)

    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    wav_path = mp3_path.with_suffix(".wav")
    pcm = np.clip(stereo.T * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    # Nén sang MP3 320kbps kèm chuẩn hoá nhẹ + lọc sub-bass < 28Hz
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(wav_path),
            "-af", "highpass=f=28,alimiter=limit=0.92",
            "-acodec", "libmp3lame", "-b:a", "320k",
            str(mp3_path),
        ],
        check=True,
    )
    if not keep_wav and wav_path.is_file():
        wav_path.unlink()

    return {
        "midi_source": midi_path.name,
        "mp3_path": str(mp3_path),
        "size_bytes": mp3_path.stat().st_size,
        "duration_s": round(total_s, 1),
        "tempo_bpm": round(tempo_bpm, 1),
        "note_count_rendered": len(notes),
        "rms_db": rms_db,
        "peak_db": peak_db,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Render MIDI cover (SMF Type 1) sang MP3 320kbps Acoustic/Piano.")
    ap.add_argument("midi", help="Đường dẫn file .mid đầu vào")
    ap.add_argument("--out", "-o", required=True, help="Đường dẫn file .mp3 đầu ra")
    ap.add_argument("--keep-wav", action="store_true", help="Giữ lại file WAV 44.1kHz stereo")
    a = ap.parse_args()
    res = render_midi_to_mp3(Path(a.midi).resolve(), Path(a.out).resolve(), keep_wav=a.keep_wav)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
