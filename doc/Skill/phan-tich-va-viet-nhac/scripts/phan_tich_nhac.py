#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
phan_tich_nhac.py - Bộ phân tích nhạc & lời hát tiếng Việt tự động (Dual-Backend: Librosa / Pure-NumPy).

Tính năng:
  1. Phân tích tín hiệu âm thanh (webm/mp3/m4a/wav...):
     - Thời lượng, Tempo (BPM), độ tin cậy downbeat.
     - Giọng (Key Top-5 Krumhansl-Schmuckler), Pitch Class Profile, giả thuyết giọng chính/phụ.
     - Bass root theo phách, vòng hợp âm đồng thuận 8 ô nhịp + bậc La Mã.
     - Phân đoạn cấu trúc tự động (start/end, số ô nhịp, độ to dB, spectral centroid Hz, độ rộng stereo side/mid, intensity 0-4).
     - Lưới groove 16 nốt (3 dải tần low/mid/high) + cảm giác nhịp (straight / swing).
     - Ước lượng âm vực giai điệu (C3-C6).
  2. Phân tích lời hát & thanh điệu tiếng Việt (Lyrics + Prosody):
     - Nạp trực tiếp file .lrc (Standard/Enhanced) hoặc .txt (hoặc tùy chọn --transcribe bằng faster-whisper local).
     - Chuẩn hoá Unicode dựng sẵn (NFC), thống kê số dòng, số từ, mật độ âm tiết/giây.
     - Phân tích phân bố 6 thanh điệu tiếng Việt (ngang, huyền, sắc, hỏi, ngã, nặng) và nhóm vần cuối câu.
     - Ghép lời hát vào từng đoạn cấu trúc (biết chính xác đoạn nào có lời, đoạn nào là Intro/Interlude/Outro).
  3. Tự động xuất `blueprint_auto.json` sẵn sàng để nạp vào `tao_midi_cover.py` chuyển sang 9 phong cách cover.

Cách dùng:
  python phan_tich_nhac.py <audio> --out <thu_muc> [--lyrics <file.lrc|.txt>] [--tonic F#] [--sections 9] [--no-vocal] [--transcribe]
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
import unicodedata
import wave
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

try:
    import librosa  # type: ignore
    HAS_LIBROSA = True
except ImportError:
    librosa = None
    HAS_LIBROSA = False

NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
FLAT_MAP = {"Db": "C#", "Eb": "D#", "Gb": "F#", "Ab": "G#", "Bb": "A#", "Cb": "B", "Fb": "E", "E#": "F", "B#": "C"}
DEG = ["I", "bII", "II", "bIII", "III", "IV", "#IV", "V", "bVI", "VI", "bVII", "VII"]
MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
SR, HOP = 22050, 512

QUAL = {
    "5": ([0, 7], 0.00),
    "m": ([0, 3, 7], 0.00),
    "": ([0, 4, 7], 0.00),
    "sus2": ([0, 2, 7], 0.02),
    "sus4": ([0, 5, 7], 0.02),
    "m7": ([0, 3, 7, 10], 0.03),
    "7": ([0, 4, 7, 10], 0.03),
    "maj7": ([0, 4, 7, 11], 0.04),
    "add9": ([0, 2, 4, 7], 0.04),
    "m9": ([0, 2, 3, 7, 10], 0.05),
}

# Bảng nhận diện thanh điệu tiếng Việt theo tổ hợp dấu Unicode NFD
TONE_COMBINING = {
    "\u0300": "huyền",
    "\u0301": "sắc",
    "\u0309": "hỏi",
    "\u0303": "ngã",
    "\u0323": "nặng",
}
VN_VOWELS = set("aăâeêioôơuưy")
VN_STOPWORDS = {
    "là", "và", "của", "cho", "với", "trong", "những", "một", "các", "đã", "đang", "sẽ",
    "như", "khi", "này", "đó", "thì", "mà", "để", "không", "chẳng", "còn", "vẫn", "cứ",
    "nhưng", "hay", "hoặc", "nếu", "vì", "dù", "từng", "bao", "nơi", "đến", "về", "vào",
    "ra", "lên", "xuống", "đi", "lại", "theo", "từ", "được", "phải", "có", "biết", "muốn",
    "rất", "hơn", "nhất", "cả", "lấy", "thật", "quá", "chỉ", "rồi", "thôi",
}


def tmpl(intervals: List[int]) -> np.ndarray:
    v = np.zeros(12)
    for k in intervals:
        v[k % 12] = 1.0
    return v / np.linalg.norm(v)


TM = {q: tmpl(iv) for q, (iv, _) in QUAL.items()}


def midi_to_note_name(midi_num: int) -> str:
    octave = (midi_num // 12) - 1
    return f"{NAMES[midi_num % 12]}{octave}"


def note_name_to_hz(name: str) -> float:
    m = re.match(r"^([A-G]#?)(-?\d+)$", name.strip())
    if not m:
        raise ValueError(f"Tên nốt không hợp lệ: {name}")
    pc = NAMES.index(m.group(1))
    octv = int(m.group(2))
    midi = (octv + 1) * 12 + pc
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def to_wav(src: str, out: str) -> Tuple[str, str]:
    os.makedirs(out, exist_ok=True)
    mono = os.path.join(out, "mono.wav")
    stereo = os.path.join(out, "stereo.wav")
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src, "-ac", "1", "-ar", str(SR), "-sample_fmt", "s16", mono],
        check=True,
    )
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src, "-ac", "2", "-ar", str(SR), "-sample_fmt", "s16", stereo],
        check=True,
    )
    return mono, stereo


def read_wav_pcm(path: str) -> Tuple[np.ndarray, int]:
    """Đọc WAV 16-bit PCM bằng thư viện chuẩn Python + NumPy (không cần soundfile/librosa)."""
    with wave.open(path, "rb") as wf:
        n_channels = wf.getnchannels()
        sr = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if n_channels > 1:
        data = data.reshape(-1, n_channels).T  # shape (channels, samples)
    return data, sr


def stft_mag_numpy(y: np.ndarray, n_fft: int = 2048, hop: int = HOP) -> np.ndarray:
    """Tính phổ biên độ STFT bằng NumPy (stride tricks, nhanh và gọn bộ nhớ)."""
    pad = n_fft // 2
    yp = np.pad(y, (pad, pad), mode="reflect")
    n_frames = 1 + (len(yp) - n_fft) // hop
    if n_frames <= 0:
        return np.zeros((n_fft // 2 + 1, 1), dtype=np.float32)
    shape = (n_frames, n_fft)
    strides = (yp.strides[0] * hop, yp.strides[0])
    frames = np.lib.stride_tricks.as_strided(yp, shape=shape, strides=strides)
    win = np.hanning(n_fft).astype(np.float32)
    spec = np.abs(np.fft.rfft(frames * win, axis=1)).T
    return spec.astype(np.float32)


def compute_chroma_and_bass_numpy(y: np.ndarray, sr: int = SR, hop: int = HOP) -> Tuple[np.ndarray, np.ndarray]:
    """Tính ma trận Chroma 12 bán cung và năng lượng Bass 12 bán cung bằng STFT n_fft=4096."""
    n_fft = 4096
    mag = stft_mag_numpy(y, n_fft=n_fft, hop=hop) ** 2
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sr)
    n_frames = mag.shape[1]

    chroma = np.zeros((12, n_frames), dtype=np.float32)
    bass = np.zeros((12, n_frames), dtype=np.float32)

    valid = (freqs >= 32.7) & (freqs <= 4186.0)
    midi = 69.0 + 12.0 * np.log2(freqs[valid] / 440.0)
    pcs = np.round(midi).astype(int) % 12
    sub_mag = mag[valid]
    sub_freqs = freqs[valid]

    for pc in range(12):
        mask_c = (pcs == pc) & (sub_freqs >= 65.4) & (sub_freqs <= 2093.0)
        if np.any(mask_c):
            chroma[pc] = sub_mag[mask_c].sum(axis=0)
        mask_b_low = (pcs == pc) & (sub_freqs >= 32.7) & (sub_freqs < 130.8)
        mask_b_mid = (pcs == pc) & (sub_freqs >= 130.8) & (sub_freqs < 261.6)
        if np.any(mask_b_low):
            bass[pc] += sub_mag[mask_b_low].sum(axis=0)
        if np.any(mask_b_mid):
            bass[pc] += 0.4 * sub_mag[mask_b_mid].sum(axis=0)

    chroma = np.sqrt(chroma + 1e-12)
    bass = np.sqrt(bass + 1e-12)
    return chroma, bass


def compute_tempo_and_beats_numpy(y: np.ndarray, sr: int = SR, hop: int = HOP) -> Tuple[float, np.ndarray]:
    """Ước lượng tempo (BPM) và vị trí phách (beat frames) thuần NumPy."""
    S = stft_mag_numpy(y, n_fft=2048, hop=hop)
    log_s = np.log1p(10.0 * S)
    flux = np.maximum(0.0, np.diff(log_s, axis=1)).sum(axis=0)
    flux = np.concatenate([[0.0], flux])
    if flux.max() > 0:
        flux = flux / flux.max()

    fps = sr / hop
    # Autocorrelation trên vùng có nhịp rõ (20% -> 85% thời lượng bài)
    i0, i1 = int(len(flux) * 0.2), int(len(flux) * 0.85)
    seg = flux[i0:i1] - np.mean(flux[i0:i1])
    ac = np.correlate(seg, seg, mode="full")[len(seg) - 1:]
    min_lag = max(1, int(fps * 60.0 / 160.0))
    max_lag = min(len(ac) - 1, int(fps * 60.0 / 60.0))
    # Ưu tiên nhẹ dải 75-145 BPM
    lags = np.arange(min_lag, max_lag + 1)
    bpms = fps * 60.0 / lags
    prior = np.exp(-0.5 * ((np.log2(bpms / 115.0)) / 0.55) ** 2)
    scores = ac[lags] * prior
    best_lag = int(lags[int(np.argmax(scores))])
    tempo = float(fps * 60.0 / best_lag)

    # Tìm pha khởi đầu của lưới beat khớp onset mạnh nhất
    period = fps * 60.0 / tempo
    best_phase, best_val = 0.0, -1.0
    for p in np.linspace(0.0, period, 40, endpoint=False):
        idx = np.round(np.arange(p, len(flux), period)).astype(int)
        idx = idx[idx < len(flux)]
        val = float(flux[idx].mean()) if len(idx) else 0.0
        if val > best_val:
            best_val, best_phase = val, p

    # Tinh chỉnh nhẹ từng beat trong cửa sổ +-2 frames quanh lưới
    grid = np.arange(best_phase, len(flux) - 2, period)
    beats = []
    for g in grid:
        gi = int(round(g))
        lo, hi = max(0, gi - 2), min(len(flux), gi + 3)
        local_idx = lo + int(np.argmax(flux[lo:hi]))
        beats.append(local_idx)
    return tempo, np.array(sorted(set(beats)), dtype=int)


def sync_by_beats_numpy(mat: np.ndarray, beats: np.ndarray, agg: str = "median") -> np.ndarray:
    """Đồng bộ ma trận đặc trưng (F, T) theo khoảng giữa các beat."""
    n_b = len(beats)
    if n_b == 0:
        return mat[:, :1]
    out = np.zeros((mat.shape[0], n_b), dtype=np.float32)
    fn = np.median if agg == "median" else np.mean
    for i in range(n_b):
        s = int(beats[i])
        e = int(beats[i + 1]) if i + 1 < n_b else mat.shape[1]
        if e <= s:
            e = min(s + 1, mat.shape[1])
        out[:, i] = fn(mat[:, s:e], axis=1)
    return out


def segment_sections_numpy(
    y: np.ndarray,
    chroma: np.ndarray,
    beats: np.ndarray,
    bt: np.ndarray,
    n_sections: int,
    sr: int = SR,
    hop: int = HOP,
) -> List[float]:
    """Phân đoạn cấu trúc bài dựa trên thay đổi năng lượng + spectral centroid + chroma."""
    S = stft_mag_numpy(y, n_fft=2048, hop=hop)
    freqs = np.fft.rfftfreq(2048, 1.0 / sr)[:, None]
    rms = np.sqrt(np.mean(S ** 2, axis=0) + 1e-12)
    cent = (S * freqs).sum(axis=0) / (S.sum(axis=0) + 1e-9)

    feat = np.vstack([
        (rms - rms.mean()) / (rms.std() + 1e-9),
        (cent - cent.mean()) / (cent.std() + 1e-9),
        chroma / (np.linalg.norm(chroma, axis=0, keepdims=True) + 1e-9),
    ])
    fb = sync_by_beats_numpy(feat, beats, agg="mean")
    # Tính novelty trên cửa sổ 8 phách (2 ô nhịp)
    win = 8
    nov = np.zeros(fb.shape[1], dtype=np.float32)
    for i in range(win, fb.shape[1] - win):
        left = fb[:, i - win:i].mean(axis=1)
        right = fb[:, i:i + win].mean(axis=1)
        nov[i] = float(np.linalg.norm(right - left))

    # Chọn n_sections - 1 đỉnh novelty cách nhau tối thiểu 16 phách (~4 ô nhịp)
    min_dist = max(12, fb.shape[1] // max(n_sections * 2, 4))
    candidates = np.argsort(nov)[::-1]
    chosen = []
    for c in candidates:
        if nov[c] <= 0:
            break
        if all(abs(int(c) - p) >= min_dist for p in chosen):
            chosen.append(int(c))
        if len(chosen) >= max(1, n_sections - 1):
            break
    chosen.sort()
    dur = len(y) / sr
    times = [0.0] + [float(bt[i]) for i in chosen if i < len(bt)] + [dur]
    return sorted(set(round(t, 2) for t in times))


def estimate_melody_numpy(y: np.ndarray, sr: int = SR) -> Optional[Tuple[np.ndarray, np.ndarray]]:
    """Ước lượng cao độ giai điệu nổi bật (C3–C6) bằng autocorrelation trên cửa sổ trượt."""
    win = 2048
    hop = 1024
    min_lag = int(sr / note_name_to_hz("C6"))
    max_lag = int(sr / note_name_to_hz("C3"))
    midi_vals = []
    for i in range(0, len(y) - win, hop):
        seg = y[i:i + win]
        energy = float(np.mean(seg ** 2))
        if energy < 1e-4:
            continue
        seg = seg - np.mean(seg)
        ac = np.correlate(seg, seg, mode="full")[win - 1:]
        if ac[0] <= 1e-9:
            continue
        sub = ac[min_lag:max_lag + 1]
        peak_i = int(np.argmax(sub))
        conf = float(sub[peak_i] / ac[0])
        if conf >= 0.45:
            lag = min_lag + peak_i
            hz = sr / lag
            midi_vals.append(69.0 + 12.0 * math.log2(hz / 440.0))
    if len(midi_vals) < 60:
        return None
    mm = np.array(midi_vals, dtype=np.float32)
    return mm, np.ones_like(mm)


def key_estimate(chroma: np.ndarray) -> Tuple[List[Tuple[float, str, int, str]], np.ndarray]:
    cm = chroma.mean(axis=1)
    sc = []
    for i in range(12):
        sc.append((float(np.corrcoef(cm, np.roll(MAJ, i))[0, 1]), NAMES[i] + " major", i, "maj"))
        sc.append((float(np.corrcoef(cm, np.roll(MIN, i))[0, 1]), NAMES[i] + " minor", i, "min"))
    sc.sort(reverse=True)
    return sc[:5], cm / (cm.max() + 1e-9)


# ============================================================================
# PHÂN TÍCH LỜI HÁT & THANH ĐIỆU TIẾNG VIỆT (LYRICS & PROSODY)
# ============================================================================

def detect_vietnamese_tone(word: str) -> str:
    """Xác định 1 trong 6 thanh điệu tiếng Việt (ngang, huyền, sắc, hỏi, ngã, nặng)."""
    nfd = unicodedata.normalize("NFD", word.lower())
    for ch in nfd:
        if ch in TONE_COMBINING:
            return TONE_COMBINING[ch]
    return "ngang"


def extract_rhyme_part(word: str) -> str:
    """Trích phần vần (nguyên âm chính + âm cuối, bỏ dấu thanh) của một từ tiếng Việt."""
    nfd = unicodedata.normalize("NFD", word.lower())
    stripped = "".join(c for c in nfd if c not in TONE_COMBINING)
    nfc = unicodedata.normalize("NFC", stripped)
    nfc = re.sub(r"[^a-zà-ỹăâêôơưđ]", "", nfc)
    # Xử lý phụ âm đầu gi / qu
    if nfc.startswith("qu") and len(nfc) > 2:
        nfc = nfc[2:]
    elif nfc.startswith("gi") and len(nfc) > 2 and nfc[2] in VN_VOWELS:
        nfc = nfc[2:]
    for idx, ch in enumerate(nfc):
        if ch in VN_VOWELS:
            return nfc[idx:]
    return nfc


def parse_lyrics_source(
    lyrics_path: Optional[Path] = None,
    audio_path: Optional[Path] = None,
    allow_transcribe: bool = False,
) -> Tuple[List[Dict[str, Any]], str]:
    """
    Nạp lời bài hát từ file .lrc / .txt (tự tìm trong input/lyrics/ nếu trùng tên)
    hoặc trích xuất bằng faster-whisper local nếu bật --transcribe.
    """
    chosen: Optional[Path] = None
    if lyrics_path and lyrics_path.is_file():
        chosen = lyrics_path
    elif audio_path:
        # Tự tìm file .lrc hoặc .txt cùng stem trong input/lyrics/
        candidate_dir = Path(__file__).resolve().parents[3] / "input" / "lyrics"
        if not candidate_dir.is_dir():
            candidate_dir = audio_path.parent.parent / "lyrics"
        if candidate_dir.is_dir():
            for ext in (".lrc", ".txt"):
                p = candidate_dir / f"{audio_path.stem}{ext}"
                if p.is_file():
                    chosen = p
                    break

    if chosen:
        raw = unicodedata.normalize("NFC", chosen.read_text(encoding="utf-8", errors="replace"))
        lrc_pat = re.compile(r"^\[(\d{1,2}):(\d{2})(?:\.(\d{2,3}))?\](.*)$")
        word_tag_pat = re.compile(r"<\d{1,2}:\d{2}(?:\.\d{2,3})?>\s*")
        lines: List[Dict[str, Any]] = []
        has_ts = False
        for ln in raw.splitlines():
            ln = ln.strip()
            if not ln or re.match(r"^\[(ti|ar|al|by|re|ve|offset):", ln, re.IGNORECASE):
                continue
            m = lrc_pat.match(ln)
            if m:
                has_ts = True
                mins, secs, ms = int(m.group(1)), int(m.group(2)), m.group(3) or "0"
                ts = mins * 60 + secs + float(f"0.{ms}")
                clean = word_tag_pat.sub("", m.group(4)).strip()
                clean = re.sub(r"\s+", " ", clean)
                if clean:
                    lines.append({"start_s": round(ts, 2), "text": clean})
            else:
                if not (ln.startswith("[") and ln.endswith("]")):
                    lines.append({"start_s": None, "text": re.sub(r"\s+", " ", ln)})
        src_desc = f"file:{chosen.name} ({'LRC có timestamp' if has_ts else 'TXT thuần'})"
        return lines, src_desc

    if allow_transcribe and audio_path:
        try:
            from faster_whisper import WhisperModel  # type: ignore
            model = WhisperModel("base", device="cpu", compute_type="int8", local_files_only=True)
            segs, _ = model.transcribe(str(audio_path), language="vi", vad_filter=True, condition_on_previous_text=False)
            hallucinations = ("subscribe", "ghiền mì gõ", "cảm ơn các bạn đã theo dõi")
            lines = []
            for s in segs:
                txt = unicodedata.normalize("NFC", re.sub(r"\s+", " ", s.text).strip())
                if txt and not any(h in txt.lower() for h in hallucinations):
                    lines.append({"start_s": round(float(s.start), 2), "text": txt})
            if lines:
                return lines, "faster-whisper (local model base - cần soát lại chính tả)"
        except Exception as exc:
            return [], f"không trích được lời tự động ({exc})"

    return [], "chưa cung cấp lời"


def analyze_lyrics_prosody(
    lines: List[Dict[str, Any]],
    duration_s: float,
    sections: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Phân tích lời hát, vần, 6 thanh điệu tiếng Việt, mật độ âm tiết và ánh xạ theo đoạn nhạc."""
    if not lines:
        return {"available": False, "note": "Chưa có dữ liệu lời bài hát."}

    all_words: List[str] = []
    line_lengths: List[int] = []
    end_rhymes: Counter = Counter()
    tone_counts: Counter = Counter()
    keyword_counts: Counter = Counter()

    for ln in lines:
        tokens = re.findall(r"[A-Za-zÀ-ỹăâêôơưđ]+", ln["text"])
        if not tokens:
            continue
        line_lengths.append(len(tokens))
        all_words.extend(tokens)
        for tok in tokens:
            tone_counts[detect_vietnamese_tone(tok)] += 1
            low = tok.lower()
            if len(low) >= 2 and low not in VN_STOPWORDS:
                keyword_counts[low] += 1
        end_r = extract_rhyme_part(tokens[-1])
        if end_r:
            end_rhymes[end_r] += 1

    total_syllables = len(all_words)
    timed_lines = [ln for ln in lines if ln.get("start_s") is not None]
    if len(timed_lines) >= 2:
        vocal_span_s = max(1.0, timed_lines[-1]["start_s"] - timed_lines[0]["start_s"] + 4.0)
        vocal_onset_s = timed_lines[0]["start_s"]
    else:
        vocal_span_s = max(1.0, duration_s * 0.78)
        vocal_onset_s = None

    syl_per_sec = round(total_syllables / vocal_span_s, 2)
    tone_pct = {
        t: round(tone_counts.get(t, 0) * 100.0 / max(1, total_syllables), 1)
        for t in ("ngang", "huyền", "sắc", "hỏi", "ngã", "nặng")
    }
    # Đánh giá đặc tính thanh điệu (thanh bằng: ngang+huyền vs thanh trắc: sắc+hỏi+ngã+nặng)
    bang_pct = round(tone_pct["ngang"] + tone_pct["huyền"], 1)
    trac_pct = round(100.0 - bang_pct, 1)

    # Khuyến nghị cửa sổ tempo an toàn cho lời hát (giữ syllables/sec trong 1.2 - 3.6)
    safe_mult_min = round(max(0.50, 1.15 / max(syl_per_sec, 0.5)), 2)
    safe_mult_max = round(min(1.45, 3.60 / max(syl_per_sec, 0.5)), 2)

    # Ánh xạ lời vào từng đoạn cấu trúc nếu có timestamp
    section_lyric_map: List[Dict[str, Any]] = []
    if timed_lines and sections:
        for idx, sec in enumerate(sections, 1):
            s0, s1 = sec["start_s"], sec["end_s"]
            sec_lines = [ln for ln in timed_lines if s0 - 0.5 <= ln["start_s"] < s1 - 0.2]
            sec_syls = sum(len(re.findall(r"[A-Za-zÀ-ỹăâêôơưđ]+", l["text"])) for l in sec_lines)
            sec["lyric_line_count"] = len(sec_lines)
            sec["lyric_first_line"] = sec_lines[0]["text"] if sec_lines else "(Không lời / Nhạc dạo)"
            sec["syllables_per_sec"] = round(sec_syls / max(1.0, s1 - s0), 2)
            section_lyric_map.append({
                "section_index": idx,
                "start_s": s0,
                "end_s": s1,
                "line_count": len(sec_lines),
                "first_line": sec["lyric_first_line"],
                "syllables_per_sec": sec["syllables_per_sec"],
            })

    return {
        "available": True,
        "line_count": len(lines),
        "total_syllables": total_syllables,
        "avg_syllables_per_line": round(float(np.mean(line_lengths)), 1) if line_lengths else 0.0,
        "vocal_onset_s": vocal_onset_s,
        "vocal_span_s": round(vocal_span_s, 1),
        "syllables_per_sec": syl_per_sec,
        "safe_tempo_multiplier_range": [safe_mult_min, safe_mult_max],
        "tone_distribution_pct": tone_pct,
        "bang_trac_ratio_pct": {"bằng (ngang+huyền)": bang_pct, "trắc (sắc+hỏi+ngã+nặng)": trac_pct},
        "top_end_rhymes": end_rhymes.most_common(8),
        "top_keywords": keyword_counts.most_common(12),
        "section_lyric_map": section_lyric_map,
    }


def auto_label_sections_and_intensity(sections: List[Dict[str, Any]]) -> None:
    """Gán nhãn vai trò gợi ý (Intro, Verse, Chorus, Bridge, Outro) và mức intensity 0-4."""
    if not sections:
        return
    dbs = [s["rms_db"] for s in sections]
    db_min, db_max = min(dbs), max(dbs)
    span = max(1.0, db_max - db_min)

    for idx, s in enumerate(sections):
        norm = (s["rms_db"] - db_min) / span
        has_lyrics = s.get("lyric_line_count")
        if idx == 0 and (has_lyrics == 0 or norm < 0.35):
            role, inten = "Intro", 0
        elif idx == len(sections) - 1 and (norm < 0.4 or s["bars"] <= 8):
            role, inten = "Outro", 0 if norm < 0.45 else 4
        elif has_lyrics == 0:
            role, inten = "Interlude", 0
        elif norm >= 0.85:
            role, inten = ("Final Chorus" if idx >= len(sections) - 2 else "Chorus"), (4 if idx >= len(sections) - 2 else 3)
        elif norm >= 0.62:
            role, inten = "Chorus", 3
        elif norm >= 0.38:
            role, inten = "Pre-Chorus / Verse 2", 2
        else:
            role, inten = "Verse / Breakdown", 1
        s["suggested_role"] = role
        s["suggested_intensity"] = inten


def build_auto_blueprint(R: Dict[str, Any], title: str) -> Dict[str, Any]:
    """Tạo sẵn Cover Blueprint JSON trực tiếp từ báo cáo phân tích."""
    top_key = R["key_top"][0][0] if R.get("key_top") else "C major"
    mode = "minor" if "minor" in top_key.lower() else "major"
    tonic = R.get("tonic_used", top_key.split()[0])
    loop_chords = [item["chords"].split(" / ")[0] for item in R.get("loop_8bar_consensus", [])]
    if not loop_chords:
        loop_chords = [tonic + ("m" if mode == "minor" else "")] * 8

    # Tạo 2 vòng: A (vòng đồng thuận 8 ô) và B (vòng cao trào mở đầu bằng bậc chủ/IV hoặc giữ đồng thuận)
    out_chord = tonic + ("m" if mode == "minor" else "")
    sections_bp = []
    for i, s in enumerate(R.get("sections", []), 1):
        bars = max(4, int(round(s["bars"] / 4.0)) * 4)
        inten = int(s.get("suggested_intensity", 1))
        role = s.get("suggested_role", f"Section {i}")
        entry: Dict[str, Any] = {
            "name": role,
            "loop": "OUT" if role == "Outro" else "A",
            "bars": min(bars, 24),
            "intensity": inten,
        }
        if role in ("Bridge", "Pre-Chorus / Verse 2") and i < len(R["sections"]):
            nxt_inten = int(R["sections"][i].get("suggested_intensity", inten))
            if nxt_inten - inten >= 2:
                entry["stop_last_bar"] = True
        sections_bp.append(entry)

    return {
        "title": unicodedata.normalize("NFC", title),
        "key_tonic": tonic,
        "mode": mode,
        "tempo": R.get("tempo_bpm", 100),
        "time_signature": "4/4",
        "style": "acoustic_ballad",
        "notes": "Blueprint tự động sinh từ phan_tich_nhac.py. Nên đối chiếu lại giọng chủ, hợp âm và số ô nhịp bằng tai trước khi thu âm chính thức.",
        "loops": {
            "A": loop_chords,
            "OUT": [out_chord, out_chord, out_chord, tonic],
        },
        "sections": sections_bp,
    }


def main():
    ap = argparse.ArgumentParser(description="Phân tích bài nhạc & lời hát tiếng Việt tự động.")
    ap.add_argument("audio", help="Đường dẫn file âm thanh (webm/mp3/m4a/wav...)")
    ap.add_argument("--out", default="ket_qua", help="Thư mục xuất báo cáo")
    ap.add_argument("--lyrics", help="File lời bài hát (.lrc hoặc .txt); tự tìm trong input/lyrics/ nếu bỏ trống")
    ap.add_argument("--title", help="Tên bài hát hiển thị trong báo cáo & blueprint")
    ap.add_argument("--tonic", help="Ép giọng chủ (ví dụ: B, F#, A) nếu đã biết")
    ap.add_argument("--sections", type=int, default=9, help="Số phân đoạn cấu trúc cần tách (mặc định: 9)")
    ap.add_argument("--no-vocal", action="store_true", help="Bỏ qua ước lượng âm vực giai điệu")
    ap.add_argument("--transcribe", action="store_true", help="Thử tách lời bằng faster-whisper local nếu chưa có file lời")
    a = ap.parse_args()

    audio_path = Path(a.audio).resolve()
    out_dir = Path(a.out).resolve()
    title = a.title or audio_path.stem.replace("_", " ")

    mono, stereo = to_wav(str(audio_path), str(out_dir))
    if HAS_LIBROSA:
        y, _ = librosa.load(mono, sr=SR, mono=True)
        ys, _ = librosa.load(stereo, sr=SR, mono=False)
        backend = "librosa"
    else:
        y, _ = read_wav_pcm(mono)
        ys, _ = read_wav_pcm(stereo)
        backend = "numpy-dsp (fallback không cần librosa)"

    dur = len(y) / SR
    R: Dict[str, Any] = {
        "title": unicodedata.normalize("NFC", title),
        "audio_file": audio_path.name,
        "dsp_backend": backend,
        "duration_s": round(dur, 1),
    }

    # ---- Tempo, Beats, Chroma & Bass
    if HAS_LIBROSA:
        yh, yp = librosa.effects.hpss(y)
        oenv = librosa.onset.onset_strength(y=yp, sr=SR, hop_length=HOP)
        tempo, beats = librosa.beat.beat_track(onset_envelope=oenv, sr=SR, hop_length=HOP, tightness=100)
        tempo = float(np.atleast_1d(tempo)[0])
        bt = librosa.frames_to_time(beats, sr=SR, hop_length=HOP)
        chroma = librosa.feature.chroma_cqt(y=yh, sr=SR, hop_length=HOP)
        C = np.abs(librosa.cqt(yh, sr=SR, hop_length=HOP, fmin=librosa.note_to_hz("C1"), n_bins=36, bins_per_octave=12))
        bass = np.zeros((12, C.shape[1]))
        for i in range(36):
            bass[i % 12] += C[i] * (1.0 if i < 24 else 0.4)
        bass_b = librosa.util.sync(bass, beats, aggregate=np.median)
        chr_b = librosa.util.sync(chroma, beats, aggregate=np.median)
    else:
        tempo, beats = compute_tempo_and_beats_numpy(y, sr=SR, hop=HOP)
        bt = beats * HOP / float(SR)
        chroma, bass = compute_chroma_and_bass_numpy(y, sr=SR, hop=HOP)
        bass_b = sync_by_beats_numpy(bass, beats, agg="median")
        chr_b = sync_by_beats_numpy(chroma, beats, agg="median")

    R["tempo_bpm"] = round(tempo, 1)
    R["tempo_note"] = (
        f"Nếu bài chậm/ballad, nhịp thực tế có thể là nửa tốc độ ({tempo / 2:.1f} BPM) hoặc gấp đôi ({tempo * 2:.1f} BPM)"
    )

    # ---- Key
    top, pcp = key_estimate(chroma)
    R["key_top"] = [(n, round(s, 3)) for s, n, _, _ in top]
    R["pitch_class_profile"] = {NAMES[i]: round(float(pcp[i]), 2) for i in range(12)}
    R["pitch_classes_strong(>=0.5)"] = [NAMES[i] for i in range(12) if pcp[i] >= 0.5]
    R["pitch_classes_weak(0.3-0.5)"] = [NAMES[i] for i in range(12) if 0.3 <= pcp[i] < 0.5]
    if a.tonic:
        t_clean = FLAT_MAP.get(a.tonic.strip(), a.tonic.strip())
        tonic = NAMES.index(t_clean)
    else:
        tonic = top[0][2]
    R["tonic_used"] = NAMES[tonic]

    # ---- Downbeat phase & half-bar chords
    root_b = bass_b.argmax(axis=0)
    ch = (np.diff(root_b) != 0).astype(float)
    sc = [float(ch[np.arange(p, len(ch), 4)].mean()) if len(ch) > p else 0.0 for p in range(4)]
    phase = int(np.argmax(sc)) + 1
    srt = sorted(sc)
    R["downbeat_phase_confidence"] = round(float(srt[-1] - srt[-2]), 2)
    nb = max(1, (len(beats) - phase) // 4)
    bar_t = [float(bt[phase + 4 * i]) for i in range(nb) if phase + 4 * i < len(bt)]

    half = []
    for i in range(nb):
        for h in (0, 2):
            b0 = phase + 4 * i + h
            if b0 + 2 > bass_b.shape[1]:
                continue
            r = int(bass_b[:, b0:b0 + 2].sum(axis=1).argmax())
            c = chr_b[:, b0:b0 + 2].mean(axis=1)
            c = c / (np.linalg.norm(c) + 1e-9)
            best, bq = -9.0, ""
            for q, (iv, pen) in QUAL.items():
                s = float(c @ np.roll(TM[q], r)) - pen
                if s > best:
                    best, bq = s, q
            half.append((r, bq))

    def chord_name(r: int, q: str) -> str:
        return NAMES[r] + q

    # ---- 8-bar loop consensus
    nb_eff = len(half) // 2
    best_off, best_sc = 0, -1
    for off in range(min(8, max(1, nb_eff))):
        tot = 0
        for pos in range(8):
            roots = [
                half[2 * (off + pos + 8 * k)][0]
                for k in range(max(0, (nb_eff - off - pos) // 8))
                if 2 * (off + pos + 8 * k) < len(half)
            ]
            tot += Counter(roots).most_common(1)[0][1] if roots else 0
        if tot > best_sc:
            best_sc, best_off = tot, off

    loop = []
    for pos in range(8):
        names_h, votes_h = [], []
        for h in (0, 1):
            roots, chs = [], []
            for k in range(max(1, (nb_eff - best_off - pos + 7) // 8)):
                bi = best_off + pos + 8 * k
                j = 2 * bi + h
                if j < len(half):
                    roots.append(half[j][0])
                    b0 = phase + 4 * bi + 2 * h
                    if b0 + 2 <= chr_b.shape[1]:
                        chs.append(chr_b[:, b0:b0 + 2].mean(axis=1))
            if not roots:
                names_h.append(NAMES[tonic])
                votes_h.append((0, 0))
                continue
            r, n = Counter(roots).most_common(1)[0]
            sel = [c for rr, c in zip(roots, chs) if rr == r]
            c = np.mean(sel, axis=0) if sel else np.zeros(12)
            c = c / (np.linalg.norm(c) + 1e-9)
            best, bq = -9.0, ""
            for q, (iv, pen) in QUAL.items():
                s = float(c @ np.roll(TM[q], r)) - pen
                if s > best:
                    best, bq = s, q
            names_h.append(chord_name(r, bq))
            votes_h.append((n, len(roots)))
        loop.append({
            "bar": pos + 1,
            "chords": names_h[0] if names_h[0] == names_h[1] else f"{names_h[0]} / {names_h[1]}",
            "votes": votes_h[0][0],
            "of": votes_h[0][1],
        })
    R["loop_8bar_consensus"] = loop
    R["loop_alignment_note"] = f"Bar 1 của vòng = bar số {best_off + 1} (tính từ bar đầu tiên @ {bar_t[0] if bar_t else 0:.1f}s)"

    def parse_root(s: str) -> int:
        s = s.split(" / ")[0]
        return NAMES.index(s[:2]) if len(s) > 1 and s[1] == "#" else NAMES.index(s[0])

    R["loop_roman"] = [DEG[(parse_root(l["chords"]) - tonic) % 12] for l in loop]

    # ---- Sections
    if HAS_LIBROSA:
        mf = librosa.feature.mfcc(y=y, sr=SR, n_mfcc=13, hop_length=HOP)
        feat = np.vstack([librosa.util.normalize(mf, axis=1), librosa.util.normalize(chroma, axis=1)])
        fs = librosa.util.sync(feat, beats, aggregate=np.mean)
        bounds = sorted(set(int(b) for b in librosa.segment.agglomerative(fs, a.sections)))
        btimes = np.concatenate([[0.0], bt])
        st = sorted(set([0.0] + [float(btimes[b]) for b in bounds if b < len(btimes)])) + [dur]
        rms = librosa.feature.rms(y=y, hop_length=HOP)[0]
        cent = librosa.feature.spectral_centroid(y=y, sr=SR, hop_length=HOP)[0]
    else:
        st = segment_sections_numpy(y, chroma, beats, bt, a.sections, sr=SR, hop=HOP)
        S_all = stft_mag_numpy(y, n_fft=2048, hop=HOP)
        fr_all = np.fft.rfftfreq(2048, 1.0 / SR)[:, None]
        rms = np.sqrt(np.mean(S_all ** 2, axis=0) + 1e-12)
        cent = (S_all * fr_all).sum(axis=0) / (S_all.sum(axis=0) + 1e-9)

    secs: List[Dict[str, Any]] = []
    for s0, s1 in zip(st[:-1], st[1:]):
        f0, f1 = int(s0 * SR / HOP), int(s1 * SR / HOP)
        if f1 - f0 < 4:
            continue
        sd = float("nan")
        if ys.ndim == 2:
            L = ys[0][int(s0 * SR):int(s1 * SR)]
            Rr = ys[1][int(s0 * SR):int(s1 * SR)]
            M, S_side = (L + Rr) / 2.0, (L - Rr) / 2.0
            sd = float(np.sqrt((S_side ** 2).mean() / ((M ** 2).mean() + 1e-12)))
        pc = chroma[:, f0:f1].mean(axis=1)
        secs.append({
            "start_s": round(s0, 1),
            "end_s": round(s1, 1),
            "bars": round((s1 - s0) / (60.0 / tempo * 4.0), 1),
            "rms_db": round(float(20 * np.log10(rms[f0:f1].mean() + 1e-9)), 1),
            "centroid_hz": int(cent[f0:f1].mean()),
            "side_mid": round(sd, 2) if not math.isnan(sd) else None,
            "top_pitch_classes": [NAMES[i] for i in np.argsort(pc)[::-1][:6]],
        })
    R["sections"] = secs

    # ---- Groove 16th grid (3 dải tần)
    S_g = np.abs(librosa.stft(y, n_fft=2048, hop_length=HOP)) if HAS_LIBROSA else stft_mag_numpy(y, n_fft=2048, hop=HOP)
    fr = np.fft.rfftfreq(2048, 1.0 / SR)
    groove: Dict[str, List[int]] = {}
    for name, (lo, hi) in {"low": (30, 150), "mid": (150, 2000), "high": (5000, 10000)}.items():
        m = (fr >= lo) & (fr < hi)
        sub_db = 20.0 * np.log10(S_g[m] + 1e-6)
        env = np.maximum(0.0, np.diff(sub_db, axis=1)).mean(axis=0)
        env = np.concatenate([[0.0], env])
        prof, cnt = np.zeros(16), np.zeros(16)
        for i in range(nb):
            b0 = phase + 4 * i
            if b0 + 4 >= len(bt):
                break
            for k in range(16):
                t0 = bt[b0 + k // 4] + (bt[b0 + k // 4 + 1] - bt[b0 + k // 4]) * (k % 4) / 4.0
                fi = int(t0 * SR / HOP)
                if fi < len(env):
                    prof[k] += env[max(fi - 1, 0):fi + 2].max()
                    cnt[k] += 1
        p = prof / np.maximum(cnt, 1)
        groove[name] = [int(round(9 * v)) for v in p / (p.max() + 1e-9)]
    R["groove_16th_grid(0-9)"] = groove
    odd = float(np.mean([groove["mid"][k] for k in (1, 3, 5, 7, 9, 11, 13, 15)]))
    even = float(np.mean([groove["mid"][k] for k in (0, 2, 4, 6, 8, 10, 12, 14)]))
    R["feel"] = "straight (16th lẻ yếu hơn nhiều)" if odd < 0.7 * even else "có thể có swing/syncopation 16th"

    # ---- Vocal melody range estimate (rough)
    if not a.no_vocal:
        mm = None
        if HAS_LIBROSA:
            f0, vf, vp = librosa.pyin(
                yh, fmin=librosa.note_to_hz("C3"), fmax=librosa.note_to_hz("C6"),
                sr=SR, frame_length=2048, hop_length=HOP, fill_na=np.nan,
            )
            good = (vp > 0.5) & ~np.isnan(f0)
            if good.sum() > 100:
                mm = librosa.hz_to_midi(f0[good])
        else:
            est = estimate_melody_numpy(y, sr=SR)
            if est is not None:
                mm = est[0]
        if mm is not None and len(mm) > 50:
            R["melody_range_est"] = {
                "p5": midi_to_note_name(int(round(float(np.percentile(mm, 5))))),
                "median": midi_to_note_name(int(round(float(np.median(mm))))),
                "p95": midi_to_note_name(int(round(float(np.percentile(mm, 95))))),
            }
            h = np.bincount(np.round(mm).astype(int) % 12, minlength=12) / len(mm)
            R["melody_scale_degrees_pct"] = {DEG[(i - tonic) % 12]: round(float(h[i] * 100)) for i in np.argsort(h)[::-1][:7]}
            R["melody_note"] = "Ước lượng trên âm thanh trộn (còn cả nhạc cụ), chỉ dùng tham khảo"

    # ---- Lyrics & Prosody Analysis
    lyr_path = Path(a.lyrics).resolve() if a.lyrics else None
    lyric_lines, lyr_src = parse_lyrics_source(lyr_path, audio_path=audio_path, allow_transcribe=a.transcribe)
    R["lyrics_source"] = lyr_src
    R["lyrics_analysis"] = analyze_lyrics_prosody(lyric_lines, dur, secs)

    # Gán nhãn vai trò và intensity 0-4 sau khi có cả dữ liệu audio lẫn lời
    auto_label_sections_and_intensity(secs)

    # ---- Export JSON, Markdown & Auto Blueprint
    (out_dir / "bao_cao.json").write_text(
        unicodedata.normalize("NFC", json.dumps(R, ensure_ascii=False, indent=2, default=str)),
        encoding="utf-8",
    )

    blueprint = build_auto_blueprint(R, title=title)
    (out_dir / "blueprint_auto.json").write_text(
        unicodedata.normalize("NFC", json.dumps(blueprint, ensure_ascii=False, indent=2)),
        encoding="utf-8",
    )

    L = [
        f"# Báo cáo phân tích âm nhạc & lời hát: {title}",
        "",
        f"- **File nguồn:** `{audio_path.name}` | **Backend DSP:** `{backend}`",
        f"- **Thời lượng:** `{R['duration_s']} s` | **Tempo:** `{R['tempo_bpm']} BPM` ({R['tempo_note']})",
        f"- **Giọng (Top 5 Krumhansl):** `{R['key_top']}`",
        f"- **Giọng chủ dùng để quy bậc:** `{R['tonic_used']}`",
        f"- **Cao độ mạnh (>=0.5):** `{R['pitch_classes_strong(>=0.5)']}` | **Yếu (0.3–0.5):** `{R['pitch_classes_weak(0.3-0.5)']}`",
        f"- **Độ tin cậy downbeat:** `{R['downbeat_phase_confidence']}` | {R['loop_alignment_note']}",
        "",
        "## 1. Vòng hợp âm 8 ô nhịp (đồng thuận)",
        "",
        "| Ô nhịp | Hợp âm | Bậc | Số phiếu |",
        "| :---: | :--- | :---: | :---: |",
    ]
    for l_item, rm in zip(loop, R["loop_roman"]):
        L.append(f"| {l_item['bar']} | {l_item['chords']} | {rm} | {l_item['votes']}/{l_item['of']} |")

    L += [
        "",
        "## 2. Cấu trúc các đoạn & Cường độ (Intensity)",
        "",
        "| Bắt đầu | Kết thúc | Ô nhịp | dB | Centroid (Hz) | Side/Mid | Vai trò gợi ý | Intensity | Câu mở đầu (nếu có lời) |",
        "| :---: | :---: | :---: | :---: | :---: | :---: | :--- | :---: | :--- |",
    ]
    for s in secs:
        first_l = s.get("lyric_first_line", "—")
        L.append(
            f"| {s['start_s']}s | {s['end_s']}s | {s['bars']} | {s['rms_db']} | {s['centroid_hz']} | "
            f"{s['side_mid']} | {s.get('suggested_role', '—')} | {s.get('suggested_intensity', '—')} | {first_l} |"
        )

    L += ["", f"## 3. Lưới Groove 16 nốt — Cảm giác nhịp: {R['feel']}", "", "```text"]
    for k, v in groove.items():
        L.append(f"{k:5s}: " + " ".join(map(str, v)))
    L.append("```")

    if "melody_range_est" in R:
        L += [
            "",
            "## 4. Ước lượng âm vực giai điệu (tham khảo trên bản mix)",
            f"- **Âm vực:** p5=`{R['melody_range_est']['p5']}`, trung vị=`{R['melody_range_est']['median']}`, p95=`{R['melody_range_est']['p95']}`",
            f"- **Phân bố bậc âm giai (%):** `{R['melody_scale_degrees_pct']}`",
        ]

    la = R["lyrics_analysis"]
    L += ["", f"## 5. Phân tích lời hát & thanh điệu tiếng Việt (Nguồn: `{lyr_src}`)"]
    if la.get("available"):
        L += [
            f"- **Số câu:** `{la['line_count']}` | **Tổng âm tiết:** `{la['total_syllables']}` | **Trung bình:** `{la['avg_syllables_per_line']} âm tiết/câu`",
            f"- **Mật độ hát:** `{la['syllables_per_sec']} âm tiết/giây` (vào giọng tại `{la['vocal_onset_s']}s`)" if la.get("vocal_onset_s") is not None else f"- **Mật độ hát ước lượng:** `{la['syllables_per_sec']} âm tiết/giây`",
            f"- **Khoảng hệ số đổi tempo an toàn cho lời:** `{la['safe_tempo_multiplier_range'][0]}x – {la['safe_tempo_multiplier_range'][1]}x`",
            f"- **Tỷ lệ Bằng / Trắc:** Bằng `{la['bang_trac_ratio_pct']['bằng (ngang+huyền)']}%` | Trắc `{la['bang_trac_ratio_pct']['trắc (sắc+hỏi+ngã+nặng)']}%`",
            f"- **Phân bố 6 thanh điệu (%):** `{la['tone_distribution_pct']}`",
            f"- **Nhóm vần cuối câu nổi bật:** `{la['top_end_rhymes']}`",
            f"- **Từ khóa chủ đề lặp nhiều:** `{la['top_keywords']}`",
        ]
    else:
        L.append(f"- {la.get('note', 'Chưa có lời bài hát.')}")

    L += [
        "",
        "## 6. File đầu ra đã tạo",
        "- `bao_cao.json` — dữ liệu phân tích đầy đủ dạng máy đọc.",
        "- `bao_cao.md` — báo cáo phân tích này.",
        "- `blueprint_auto.json` — bản kế hoạch cover tự động để nạp vào `tao_midi_cover.py`.",
    ]

    md_text = unicodedata.normalize("NFC", "\n".join(L) + "\n")
    (out_dir / "bao_cao.md").write_text(md_text, encoding="utf-8")
    print(md_text)


if __name__ == "__main__":
    main()
