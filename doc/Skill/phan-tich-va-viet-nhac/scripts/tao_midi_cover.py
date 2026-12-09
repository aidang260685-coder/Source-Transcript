#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tao_midi_cover.py - Sinh nền MIDI (4 track: comp, bass, pad, drums), kiểm chứng ngược MIDI
và xuất bản hướng dẫn cover chi tiết (Chord Chart, Capo, Phối khí, Cách hát theo lời) cho 9 phong cách.

Chạy độc lập hoàn toàn (Pure-Python SMF Type 1 writer/reader, tự động dùng mido nếu có).

Cách dùng:
  python tao_midi_cover.py blueprint.json --out cover.mid [--style lofi_chill] [--transpose -2] [--tempo 80] [--guide] [--report bao_cao.json]
  python tao_midi_cover.py blueprint.json --all-styles --out-dir ket_qua_cover [--transpose 0] [--report bao_cao.json]
  python tao_midi_cover.py --list-styles
  python tao_midi_cover.py --verify file.mid
"""
import argparse
import json
import re
import struct
import sys
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

try:
    import mido  # type: ignore
    HAS_MIDO = True
except ImportError:
    mido = None
    HAS_MIDO = False

NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
DEG = ["I", "bII", "II", "bIII", "III", "IV", "#IV", "V", "bVI", "VI", "bVII", "VII"]
FLAT = {"Db": "C#", "Eb": "D#", "Gb": "F#", "Ab": "G#", "Bb": "A#", "Cb": "B", "Fb": "E", "E#": "F", "B#": "C"}
QUAL = {
    "": [0, 4, 7],
    "m": [0, 3, 7],
    "5": [0, 7],
    "7": [0, 4, 7, 10],
    "m7": [0, 3, 7, 10],
    "maj7": [0, 4, 7, 11],
    "m9": [0, 3, 7, 10, 14],
    "9": [0, 4, 7, 10, 14],
    "maj9": [0, 4, 7, 11, 14],
    "sus2": [0, 2, 7],
    "sus4": [0, 5, 7],
    "add9": [0, 4, 7, 14],
    "m11": [0, 3, 7, 10, 14, 17],
    "7b9": [0, 4, 7, 10, 13],
    "m(maj7)": [0, 3, 7, 11],
    "dim": [0, 3, 6],
    "m7b5": [0, 3, 6, 10],
    "6": [0, 4, 7, 9],
}
K, S, SN, HH, OH, RIM, CLAP, RIDE, CRASH, SHK, BGH, BGL, CLV, PED = (
    36, 0, 38, 42, 46, 37, 39, 51, 49, 70, 60, 61, 75, 44
)

# Bảng key signature SMF: (sf: số dấu hóa -7..+7, mi: 0=major, 1=minor)
KEYSIG_MAP = {
    "C": (0, 0), "G": (1, 0), "D": (2, 0), "A": (3, 0), "E": (4, 0), "B": (5, 0), "F#": (6, 0), "C#": (7, 0),
    "F": (-1, 0), "A#": (-2, 0), "D#": (-3, 0), "G#": (-4, 0),
    "Am": (0, 1), "Em": (1, 1), "Bm": (2, 1), "F#m": (3, 1), "C#m": (4, 1), "G#m": (5, 1), "D#m": (6, 1), "A#m": (7, 1),
    "Dm": (-1, 1), "Gm": (-2, 1), "Cm": (-3, 1), "Fm": (-4, 1),
}

# step = 1/16 note, 16 steps/bar. comp: (step, length_steps, velocity)
STYLES: Dict[str, Dict[str, Any]] = {
    "acoustic_piano_unplugged": dict(
        label="Acoustic / Piano Unplugged",
        tempo_mult=0.94, swing8=0, comp=25, bass=32, pad=48, strum=10,
        comp_pat=[(0, 4, 84), (4, 2, 68), (6, 2, 62), (8, 4, 76), (12, 2, 68), (14, 2, 62)],
        bass_pat=[(0, 8, "root"), (8, 4, "fifth"), (12, 4, "root")],
        ext={"": "", "m": "m", "m7": "m7", "7": "7", "maj7": "maj7"},
        drums_light={SHK: list(range(0, 16, 4))},
        drums_full={K: [0, 10], RIM: [8], SHK: list(range(0, 16, 2))},
        groove_desc="Intro/Verse rải Acoustic Guitar & Piano mộc nhẹ nhàng; Pre-Chorus thêm Strings pad & Shaker; Chorus quạt 8th ấm cùng Cajon bass & Rim; Breakdown rút về Piano tĩnh lặng.",
        instruments="Acoustic Steel Guitar + Grand Piano (tầng đệm), Acoustic Bass, Cello/Strings Pad, Cajon & Shaker mộc.",
        vocal_tip="Hát gần micro, tự sự mềm ở Verse; ngắt hơi nhanh sau câu dài ở Chorus; riêng Outro hạ dần xuống giọng gió (falsetto/head voice) mỏng tan nhẹ vào cuối bài.",
        feel_desc="Mộc mạc, sâu lắng và tối ưu cảm xúc (Unplugged Live), giúp ca từ tự sự và thanh điệu tiếng Việt nổi bật tối đa.",
    ),
    "acoustic_ballad": dict(
        label="Acoustic Ballad (Guitar mộc)",
        tempo_mult=1.0, swing8=0, comp=25, bass=33, pad=48, strum=8,
        comp_pat=[(0, 4, 90), (4, 2, 70), (6, 2, 60), (10, 2, 70), (12, 4, 80), (14, 2, 60)],
        bass_pat=[(0, 6, "root"), (8, 4, "root"), (12, 4, "fifth")],
        drums_light={K: [0, 10], HH: list(range(0, 16, 4))},
        drums_full={K: [0, 10], SN: [8], SHK: list(range(0, 16, 2))},
        groove_desc="Strum 8th (Xuống – Xuống – Lên – Lên – Xuống – Lên) hoặc rải p-i-m-a, nhấn phách 3.",
        instruments="Guitar steel/nylon, Bass nhẹ, Shaker/Cajon, Strings pad dịu.",
        vocal_tip="Hát gần micro, tự sự mộc mạc ở Verse; mở hơi ấm và chắc ở Chorus, hạn chế lạm dụng vibrato dày.",
        feel_desc="Mộc mạc, gần gũi, giữ trọn mạch tự sự của bản gốc nhưng nhẹ nhàng, dễ biểu diễn live.",
    ),
    "piano_ballad": dict(
        label="Piano Ballad",
        tempo_mult=0.85, swing8=0, comp=0, bass=32, pad=48, arp=True,
        comp_pat=[(s, 2, 70 if s % 4 else 82) for s in range(0, 16, 2)],
        bass_pat=[(0, 8, "root"), (8, 8, "fifth")],
        ext={"": "", "m": "m", "7": "7"},
        drums_light={},
        drums_full={K: [0, 8], RIM: [4, 12]},
        groove_desc="Tay trái giữ root/octave rộng, tay phải rải arpeggio 8th mượt; Chorus lên 1 quãng tám.",
        instruments="Grand Piano chủ đạo, Strings pad, Acoustic Bass, Rim/Kick rất tiết chế ở cao trào.",
        vocal_tip="Có thể nới nhịp nhẹ (rubato) ở câu mở đầu và Breakdown; chú trọng kiểm soát độ ngân và thanh điệu cuối câu.",
        feel_desc="Sâu lắng, giàu nội tâm và không gian điện ảnh, làm nổi bật tối đa giọng hát và ca từ.",
    ),
    "lofi_chill": dict(
        label="Lo-fi Chill",
        tempo_mult=0.63, swing8=0.0, swing16=0.28, comp=4, bass=33, pad=89,
        comp_pat=[(0, 6, 80), (6, 2, 60), (10, 6, 70)],
        bass_pat=[(0, 6, "root"), (10, 4, "fifth")],
        ext={"m": "m9", "m7": "m9", "": "maj9", "7": "9", "maj7": "maj9", "m9": "m9"},
        drums_light={K: [0], HH: list(range(0, 16, 4))},
        drums_full={K: [0, 7, 10], SN: [8], HH: list(range(0, 16, 2))},
        groove_desc="Boom-bap chậm có swing 16th (~28%), hợp âm Electric Piano nhả chậm, ít cao trào đột ngột.",
        instruments="Electric Piano (Rhodes), Finger Bass mượt, Warm Pad, trống Boom-bap (có thể thêm vinyl noise).",
        vocal_tip="Hát nhẹ, nhiều hơi (breathy), nhả chữ hơi trễ sau beat (laid-back), không gào ở Chorus để giữ mood chill.",
        feel_desc="Êm dịu, hoài niệm, mang cảm giác nghe nhạc đêm khuya với màu hòa âm m9/maj9 sang mượt.",
    ),
    "edm_pop": dict(
        label="Dance / EDM Pop",
        tempo_mult=1.0, swing8=0, comp=81, bass=38, pad=89,
        comp_pat=[(2, 2, 90), (6, 2, 90), (10, 2, 90), (14, 2, 90)],
        bass_pat=[(2, 2, "root"), (6, 2, "root"), (10, 2, "root"), (14, 2, "root")],
        drums_light={K: [0, 4, 8, 12]},
        drums_full={K: [0, 4, 8, 12], CLAP: [4, 12], OH: [2, 6, 10, 14], HH: [1, 3, 5, 7, 9, 11, 13, 15]},
        groove_desc="Kick 4-on-the-floor, Clap phách 2–4, Synth chord & Bass đánh lệch phách (off-beat pumping/sidechain).",
        instruments="Lead/Saw Synth stabs, Synth Bass, Warm Pad, Drum Machine (Kick/Clap/Open Hat).",
        vocal_tip="Hát gọn gàng, bám chắc nhịp (on-beat), nhả chữ sắc nét để giọng không bị chìm dưới lớp synth và kick.",
        feel_desc="Hiện đại, năng lượng cao, biến nỗi buồn thành nhịp điệu cuốn hút kiểu Sad-Banger / Melodic House.",
    ),
    "bossa_nova": dict(
        label="Bossa Nova / Latin",
        tempo_mult=0.98, swing8=0, comp=24, bass=32, pad=73,
        comp_pat=[(0, 3, 75), (6, 3, 65), (8, 3, 70), (12, 3, 65)],
        bass_pat=[(0, 6, "root"), (8, 6, "fifth")],
        ext={"m": "m9", "m7": "m9", "": "maj9", "7": "7b9", "maj7": "maj9"},
        drums_light={RIM: [0, 6, 12]},
        drums_full={RIM: [0, 6, 12], HH: list(range(0, 16, 2))},
        groove_desc="Clave Bossa Nova lệch phách đặc trưng, Guitar nylon chập nhẹ, Bass đi root–bậc 5 đều đặn.",
        instruments="Guitar Nylon, Acoustic Bass, Flute đệm mềm, Rim click & Hi-hat nhỏ.",
        vocal_tip="Hát thư thái, gần như kể chuyện, ít gồng lực; tránh nhấn cứng phách 2–4 kiểu Pop để giữ chất lả lơi Latin.",
        feel_desc="Tinh tế, bay bổng và lãng mạn kiểu quán cà phê ven biển, xóa bớt sự nặng nề của bản gốc.",
    ),
    "jazz_ballad": dict(
        label="Jazz Ballad / Neo-Soul",
        tempo_mult=0.55, swing8=0.33, comp=4, bass=32, pad=49, walk=True,
        comp_pat=[(0, 6, 70), (10, 4, 60)],
        bass_pat=[],
        ext={"m": "m9", "m7": "m9", "": "maj9", "7": "9", "maj7": "maj9"},
        drums_light={RIDE: [0, 4, 6, 8, 12, 14]},
        drums_full={RIDE: [0, 4, 6, 8, 12, 14], PED: [4, 12]},
        groove_desc="Swing 8th (~33%), Upright Bass walking 4 nốt/ô (root–5–3–approach), Ride cymbal & Pedal hi-hat phách 2–4.",
        instruments="Electric Piano (Rhodes), Upright Walking Bass, Slow Strings, Ride/Brush drums.",
        vocal_tip="Tự do phrasing, kéo lùi hoặc đẩy câu linh hoạt quanh phách; luyến nhẹ theo màu hợp âm 9 mà vẫn giữ đúng dấu thanh tiếng Việt.",
        feel_desc="Sang trọng, quyến rũ và ngẫu hứng kiểu phòng trà Jazz, mở rộng chiều sâu hòa âm.",
    ),
    "pop_rock": dict(
        label="Pop-Rock / Power Rock",
        tempo_mult=1.1, swing8=0, comp=30, bass=34, pad=48, force_quality="5",
        comp_pat=[(s, 2, 92 if s % 4 == 0 else 78) for s in range(0, 16, 2)],
        bass_pat=[(s, 2, "root") for s in range(0, 16, 2)],
        drums_light={K: [0, 8], HH: list(range(0, 16, 2))},
        drums_full={K: [0, 8, 10], SN: [4, 12], HH: list(range(0, 16, 2))},
        groove_desc="Đẩy nhịp nhanh hơn ~10%, Guitar điện Power Chord (5) đánh 8th dồn dập, Snare chắc phách 2–4.",
        instruments="Overdrive Electric Guitar (power chords), Picked Electric Bass, Strings dày, Full Rock Drum Kit.",
        vocal_tip="Hát đầy nội lực, chắc hơi bụng (chest/mix belt), đẩy giọng sáng và gằn nhẹ ở điệp khúc và đoạn cao trào.",
        feel_desc="Mạnh mẽ, bùng nổ và giải tỏa cảm xúc, phù hợp trình diễn sân khấu lớn với ban nhạc sống.",
    ),
    "orchestral": dict(
        label="Orchestral / Cinematic",
        tempo_mult=0.9, swing8=0, comp=48, bass=42, pad=49,
        comp_pat=[(0, 16, 70)],
        bass_pat=[(0, 16, "root")],
        drums_light={},
        drums_full={K: [0], CRASH: []},
        groove_desc="Hợp âm dàn dây kéo dài (legato), Cello giữ nền trầm rộng, crescendo dần tới cao trào cuối bài.",
        instruments="String Ensemble, Slow Strings, Cello bass, Timpani/Bass drum điểm nhấn đầu ô cao trào.",
        vocal_tip="Hát dài hơi, kiểm soát crescendo/decrescendo theo dàn dây; chú ý độ vang và sự uyển chuyển ở các nốt ngân dài.",
        feel_desc="Hùng tráng, giàu tính điện ảnh và chiều sâu cảm xúc như nhạc phim (OST).",
    ),
    "bolero": dict(
        label="Bolero / Nhạc trữ tình",
        tempo_mult=0.65, swing8=0, comp=24, bass=32, pad=48,
        comp_pat=[(0, 2, 80), (4, 2, 60), (6, 2, 60), (8, 2, 70), (10, 2, 60), (12, 4, 60)],
        bass_pat=[(0, 6, "root"), (8, 4, "fifth"), (12, 4, "root")],
        drums_light={CLV: [0, 6, 12]},
        drums_full={CLV: [0, 6, 12], BGH: [4, 10], BGL: [0, 8]},
        groove_desc="Điệu Bolero/Rumba truyền thống (chập chùm 3 đặc trưng), Guitar nylon rải, Bass root–5–root, Clave & Bongo.",
        instruments="Guitar Nylon, Acoustic Bass, Strings mượt, Clave & Bongo cao/thấp.",
        vocal_tip="Hát ngọt ngào, mềm mại, dùng vibrato vừa phải và luyến láy tròn trịa đúng 6 thanh điệu tiếng Việt (đặc biệt dấu hỏi/ngã/huyền).",
        feel_desc="Trữ tình, mùi mẫn và gần gũi với khán giả Việt Nam, tạo cú chuyển màu thú vị từ V-Pop sang Bolero.",
    ),
}

INTENSITY_LAYERS = {
    0: ("pad",),
    1: ("pad", "comp", "bass"),
    2: ("pad", "comp", "bass", "drums_light"),
    3: ("pad", "comp", "bass", "drums_full"),
    4: ("pad", "comp", "bass", "drums_full", "extra"),
}


def midi_to_note_name(midi_num: int) -> str:
    return f"{NAMES[midi_num % 12]}{(midi_num // 12) - 1}"


def parse_chord(txt: str, shift: int) -> Tuple[int, str]:
    m = re.match(r"^([A-G][#b]?)(.*)$", txt.strip())
    if not m:
        raise ValueError(f"Hợp âm không hợp lệ: {txt!r}")
    root = FLAT.get(m.group(1), m.group(1))
    q = m.group(2).split("/")[0]
    if q not in QUAL:
        q = "m" if q.startswith("m") and not q.startswith("maj") else ""
    return (NAMES.index(root) + shift) % 12, q


def simplify_chord(root_pc: int, q: str) -> str:
    """Giản lược hợp âm cho người mới chơi (vd m9/m7 -> m, maj9/add9 -> trưởng, 7b9 -> 7)."""
    if q.startswith("m") and not q.startswith("maj"):
        return NAMES[root_pc] + "m"
    if q in ("7", "9", "7b9"):
        return NAMES[root_pc] + "7"
    if q == "5":
        return NAMES[root_pc] + "5"
    return NAMES[root_pc]


def suggest_guitar_capo(tonic_pc: int, mode: str) -> str:
    """Gợi ý vị trí Capo tối ưu để đàn bằng các thế hợp âm mở (Em, Am, Dm / C, G, D, A, E)."""
    is_minor = mode.lower().startswith("min")
    open_shapes = [(4, "Em"), (9, "Am"), (2, "Dm")] if is_minor else [(0, "C"), (7, "G"), (2, "D"), (9, "A"), (4, "E")]
    best_capo, best_shape = 0, open_shapes[0][1]
    best_cost = 99
    for shape_pc, shape_name in open_shapes:
        capo = (tonic_pc - shape_pc) % 12
        if capo <= 7 and capo < best_cost:
            best_cost, best_capo, best_shape = capo, capo, shape_name
    if best_capo == 0:
        return f"Không cần Capo (đàn trực tiếp thế {best_shape})"
    return f"Capo ngăn {best_capo} (đàn thế hợp âm mở {best_shape})"


def voice(root: int, q: str, prev: Optional[List[int]], center: int = 62) -> List[int]:
    """Tịnh âm (voice-leading): đưa các nốt gần center và nối mượt với hợp âm trước."""
    pcs = sorted({(root + i) % 12 for i in QUAL[q]})
    notes = [pc + 12 * round((center - pc) / 12) for pc in pcs]
    notes.sort()
    if prev:
        avg = sum(prev) / len(prev)
        shift = 12 * round((avg - sum(notes) / len(notes)) / 12)
        notes = [n + shift for n in notes]
    while max(notes) > 76:
        notes = [n - 12 for n in notes]
    while min(notes) < 50:
        notes = [n + 12 for n in notes]
    return notes


def bass_note(root: int, kind: str, nxt_root: Optional[int] = None, q: str = "") -> int:
    base = 28 + ((root - 28) % 12)
    if kind == "fifth":
        return base + 7 if base + 7 <= 43 else base - 5
    if kind == "third":
        return base + (3 if q.startswith("m") else 4)
    if kind == "approach":
        n = 28 + (((nxt_root if nxt_root is not None else root) - 28) % 12)
        return n - 1 if n - 1 >= 26 else n + 11
    return base


def keysig(tonic: str, mode: str, shift: int) -> str:
    pc = (NAMES.index(FLAT.get(tonic, tonic)) + shift) % 12
    return NAMES[pc] + ("m" if mode.lower().startswith("min") else "")


# ============================================================================
# PURE-PYTHON STANDARD MIDI FILE (SMF TYPE 1) WRITER & VERIFIER
# ============================================================================

def _encode_vlq(value: int) -> bytes:
    """Mã hoá Variable Length Quantity chuẩn MIDI."""
    value = max(0, int(value))
    out = [value & 0x7F]
    value >>= 7
    while value:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    return bytes(reversed(out))


def _decode_vlq(data: bytes, offset: int) -> Tuple[int, int]:
    val = 0
    while offset < len(data):
        b = data[offset]
        offset += 1
        val = (val << 7) | (b & 0x7F)
        if not (b & 0x80):
            break
    return val, offset


def _build_smf_track(events: List[Tuple[int, bytes]]) -> bytes:
    """Đóng gói 1 track MIDI từ danh sách (delta_ticks, raw_message_bytes)."""
    body = bytearray()
    for delta, payload in events:
        body.extend(_encode_vlq(delta))
        body.extend(payload)
    # End of Track meta event
    body.extend(b"\x00\xFF\x2F\x00")
    return b"MTrk" + struct.pack(">I", len(body)) + bytes(body)


def _to_ascii_clean(text: str) -> str:
    """Chuyển chuỗi tiếng Việt sang ASCII sạch không dấu (tránh ký tự '?' trong SMF Meta Track)."""
    s = text.replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", s)
    stripped = "".join(c for c in nfd if unicodedata.category(c) != "Mn")
    return re.sub(r"[^\x20-\x7E]", "", stripped).strip()[:64] or "Cover"


def _write_midi_pure_python(
    out_path: Path,
    tpb: int,
    title: str,
    bpm: float,
    key_str: str,
    tracks_events: Dict[str, List[Tuple[int, int, str, int, int, int]]],
    prog_map: Dict[str, Tuple[int, int]],
) -> None:
    """Xuất file Standard MIDI File Type 1 chuẩn 100% không cần thư viện ngoài."""
    raw_tracks: List[bytes] = []

    # Track 0: Meta track
    title_bytes = _to_ascii_clean(title).encode("ascii", errors="ignore")
    tempo_us = int(round(60_000_000 / max(20.0, bpm)))
    sf, mi = KEYSIG_MAP.get(key_str, (0, 0))
    meta_evs: List[Tuple[int, bytes]] = [
        (0, b"\xFF\x03" + _encode_vlq(len(title_bytes)) + title_bytes),
        (0, b"\xFF\x51\x03" + tempo_us.to_bytes(3, "big")),
        (0, b"\xFF\x58\x04\x04\x02\x18\x08"),
        (0, b"\xFF\x59\x02" + struct.pack(">bB", sf, mi)),
    ]
    raw_tracks.append(_build_smf_track(meta_evs))

    # Tracks 1..4: comp, bass, pad, drums
    for name in ("comp", "bass", "pad", "drums"):
        evs = sorted(tracks_events[name], key=lambda e: (e[0], e[1]))
        tr_evs: List[Tuple[int, bytes]] = []
        name_b = name.encode("ascii", errors="replace")
        tr_evs.append((0, b"\xFF\x03" + _encode_vlq(len(name_b)) + name_b))
        if name != "drums":
            program, ch = prog_map[name]
            tr_evs.append((0, bytes([0xC0 | (ch & 0x0F), program & 0x7F])))
        last_t = 0
        for t, _, kind, note, vel, ch in evs:
            delta = max(0, int(t) - last_t)
            last_t = int(t)
            status = (0x90 if kind == "note_on" else 0x80) | (ch & 0x0F)
            tr_evs.append((delta, bytes([status, int(note) & 0x7F, int(vel) & 0x7F])))
        raw_tracks.append(_build_smf_track(tr_evs))

    header = b"MThd" + struct.pack(">IHHH", 6, 1, len(raw_tracks), tpb)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(header + b"".join(raw_tracks))


def verify_midi_file(midi_path: Path) -> Dict[str, Any]:
    """Đọc ngược file MIDI chuẩn SMF để kiểm chứng số track, số nốt, âm vực và nốt treo."""
    data = midi_path.read_bytes()
    if len(data) < 14 or data[:4] != b"MThd":
        raise ValueError(f"File MIDI không hợp lệ: {midi_path}")
    _, fmt, n_tracks, tpb = struct.unpack(">IHHH", data[4:14])
    pos = 14
    tracks_summary = []
    tempo_bpm = 120.0
    max_tick = 0
    total_stuck = 0

    for ti in range(n_tracks):
        if data[pos:pos + 4] != b"MTrk":
            raise ValueError(f"Thiếu header MTrk tại track {ti}")
        tr_len = struct.unpack(">I", data[pos + 4:pos + 8])[0]
        tr_end = pos + 8 + tr_len
        p = pos + 8
        tick = 0
        running_status = 0
        tr_name = f"track_{ti}"
        active_notes: Dict[Tuple[int, int], int] = {}
        notes_played: List[int] = []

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
                        tempo_bpm = round(60_000_000 / us, 2)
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
                if cmd in (0xC0, 0xD0):
                    p += 1
                else:
                    d1, d2 = data[p], data[p + 1]
                    p += 2
                    if cmd == 0x90 and d2 > 0:
                        active_notes[(ch, d1)] = active_notes.get((ch, d1), 0) + 1
                        notes_played.append(d1)
                    elif cmd == 0x80 or (cmd == 0x90 and d2 == 0):
                        if active_notes.get((ch, d1), 0) > 0:
                            active_notes[(ch, d1)] -= 1
                            if active_notes[(ch, d1)] == 0:
                                del active_notes[(ch, d1)]

        stuck = sum(active_notes.values())
        total_stuck += stuck
        max_tick = max(max_tick, tick)
        tracks_summary.append({
            "name": tr_name,
            "note_count": len(notes_played),
            "min_note": midi_to_note_name(min(notes_played)) if notes_played else None,
            "max_note": midi_to_note_name(max(notes_played)) if notes_played else None,
            "stuck_notes": stuck,
        })
        pos = tr_end

    duration_s = round((max_tick / max(1, tpb)) * (60.0 / max(1.0, tempo_bpm)), 1)
    return {
        "file": midi_path.name,
        "format": fmt,
        "tracks": n_tracks,
        "tpb": tpb,
        "tempo_bpm": tempo_bpm,
        "duration_s": duration_s,
        "total_stuck_notes": total_stuck,
        "tracks_detail": tracks_summary,
    }


def generate_cover_midi(
    bp: Dict[str, Any],
    out_path: Path,
    style: Optional[str] = None,
    transpose: int = 0,
    tempo_override: Optional[float] = None,
) -> Dict[str, Any]:
    """Sinh file MIDI cover từ blueprint và trả về metadata chi tiết + báo cáo verify."""
    st_name = style or bp.get("style", "acoustic_ballad")
    if st_name not in STYLES:
        raise ValueError(f"Phong cách không hỗ trợ: {st_name}")

    P = STYLES[st_name]
    orig_bpm = float(bp.get("tempo", 100))
    bpm = float(tempo_override) if tempo_override else round(orig_bpm * P["tempo_mult"], 1)
    TPB = 480
    STEP = TPB // 4
    BAR = TPB * 4

    tracks_events: Dict[str, List[Tuple[int, int, str, int, int, int]]] = {
        n: [] for n in ("comp", "bass", "pad", "drums")
    }

    def add(track: str, t: float, dur: float, note: int, vel: int, ch: int) -> None:
        t_i = max(0, int(round(t)))
        d_i = max(1, int(round(dur)))
        tracks_events[track].append((t_i, 1, "note_on", int(note), int(vel), ch))
        tracks_events[track].append((t_i + d_i, 0, "note_off", int(note), 0, ch))

    def swing(step: int, t: float) -> float:
        d = 0.0
        if P.get("swing8") and step % 4 == 2:
            d = P["swing8"] * 2 * STEP
        if P.get("swing16") and step % 2 == 1:
            d = P["swing16"] * STEP
        return t + d

    secs = bp["sections"]
    loops = bp["loops"]
    key_tonic = bp.get("key_tonic", "C")
    mode = bp.get("mode", "major")
    new_tonic_pc = (NAMES.index(FLAT.get(key_tonic, key_tonic)) + transpose) % 12

    t0 = 0
    prev: Optional[List[int]] = None
    section_reports = []

    for si, sec in enumerate(secs):
        chords = loops[sec["loop"]]
        inten = int(sec.get("intensity", 1))
        layers = INTENSITY_LAYERS[inten]
        nxt_int = int(secs[si + 1].get("intensity", inten)) if si + 1 < len(secs) else None

        styled_chords = []
        simple_chords = []
        roman_chords = []
        for idx_c in range(min(8, sec["bars"])):
            cname = chords[idx_c % len(chords)]
            r_pc, q = parse_chord(cname, transpose)
            q_eff = P.get("force_quality") or P.get("ext", {}).get(q, q)
            if q_eff not in QUAL:
                q_eff = q
            styled_chords.append(NAMES[r_pc] + q_eff)
            simple_chords.append(simplify_chord(r_pc, q_eff))
            roman_chords.append(DEG[(r_pc - new_tonic_pc) % 12] + ("m" if q_eff.startswith("m") and not q_eff.startswith("maj") else ""))

        section_reports.append({
            "name": sec["name"],
            "start_s": round(t0 / TPB * 60.0 / bpm, 1),
            "bars": sec["bars"],
            "intensity": inten,
            "stop_last_bar": bool(sec.get("stop_last_bar")),
            "layers": list(layers),
            "orig_chords": [chords[i % len(chords)] for i in range(min(8, sec["bars"]))],
            "styled_chords": styled_chords,
            "simple_chords": simple_chords,
            "roman_chords": roman_chords,
        })

        for b in range(sec["bars"]):
            tb = t0 + b * BAR
            name = chords[b % len(chords)]
            nxt_name = chords[(b + 1) % len(chords)]
            root, q = parse_chord(name, transpose)
            nroot, _ = parse_chord(nxt_name, transpose)
            q_eff = P.get("force_quality") or P.get("ext", {}).get(q, q)
            if q_eff not in QUAL:
                q_eff = q
            notes = voice(root, q_eff, prev)
            prev = notes
            last_bar = b == sec["bars"] - 1
            stop = bool(sec.get("stop_last_bar")) and last_bar

            if "pad" in layers and not stop:
                for n in notes[:3]:
                    add("pad", tb, BAR - 10, n - 12 if n - 12 >= 40 else n, 45 if inten < 3 else 58, 2)

            if "comp" in layers:
                if stop:
                    for n in notes:
                        add("comp", tb, TPB, n, 95, 0)
                elif P.get("arp"):
                    order = notes + notes[::-1][1:-1] if len(notes) > 2 else notes
                    for k, (s_step, l_step, v_vel) in enumerate(P["comp_pat"]):
                        add("comp", swing(s_step, tb + s_step * STEP), l_step * STEP - 5, order[k % len(order)], v_vel, 0)
                else:
                    for (s_step, l_step, v_vel) in P["comp_pat"]:
                        for j, n in enumerate(notes):
                            add("comp", swing(s_step, tb + s_step * STEP) + j * P.get("strum", 0), l_step * STEP - 5, n, max(30, v_vel - 4 * j), 0)
                        if "extra" in layers:
                            top_n = notes[-1] + 12 if notes[-1] + 12 < 96 else notes[-1]
                            add("comp", swing(s_step, tb + s_step * STEP), l_step * STEP - 5, top_n, max(30, v_vel - 20), 0)
            elif inten == 0 and not stop:
                for n in notes:
                    add("comp", tb, BAR - 10, n, 40, 0)

            if "bass" in layers and not stop:
                if P.get("walk"):
                    for beat, kind in enumerate(["root", "fifth", "third", "approach"]):
                        add("bass", tb + beat * TPB, TPB - 10, bass_note(root, kind, nroot, q_eff), 78, 1)
                else:
                    for (s_step, l_step, kind) in P["bass_pat"]:
                        add("bass", swing(s_step, tb + s_step * STEP), l_step * STEP - 8, bass_note(root, kind, nroot, q_eff), 90, 1)
                    if "extra" in layers:
                        add("bass", tb, BAR - 10, bass_note(root, "root") + 12, 40, 1)

            dkey = "drums_full" if "drums_full" in layers else ("drums_light" if "drums_light" in layers else None)
            if dkey and not stop:
                for note_d, stp in P[dkey].items():
                    for s_step in stp:
                        add("drums", swing(s_step, tb + s_step * STEP), STEP - 5, note_d, 100 if note_d in (K, SN, CLAP) else 62, 9)
                if b == 0 and inten >= 3:
                    add("drums", tb, TPB, CRASH, 105, 9)
                if last_bar and nxt_int is not None and nxt_int > inten and inten >= 2:
                    for s_step in (12, 13, 14, 15):
                        add("drums", tb + s_step * STEP, STEP - 5, SN, 70 + 10 * (s_step - 12), 9)
            if stop and ("drums_full" in layers or "drums_light" in layers):
                add("drums", tb, TPB, CRASH, 100, 9)
        t0 += sec["bars"] * BAR

    prog_map = {"comp": (P["comp"], 0), "bass": (P["bass"], 1), "pad": (P["pad"], 2), "drums": (0, 9)}
    key_str = keysig(key_tonic, mode, transpose)

    if HAS_MIDO:
        mid = mido.MidiFile(type=1, ticks_per_beat=TPB)
        meta = mido.MidiTrack()
        meta.append(mido.MetaMessage("track_name", name=_to_ascii_clean(bp.get("title", "cover")), time=0))
        meta.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm), time=0))
        meta.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
        try:
            meta.append(mido.MetaMessage("key_signature", key=key_str, time=0))
        except Exception:
            pass
        mid.tracks.append(meta)
        for name in ("comp", "bass", "pad", "drums"):
            tr = mido.MidiTrack()
            tr.append(mido.MetaMessage("track_name", name=name, time=0))
            if name != "drums":
                tr.append(mido.Message("program_change", program=prog_map[name][0], channel=prog_map[name][1], time=0))
            evs = sorted(tracks_events[name], key=lambda e: (e[0], e[1]))
            last_t = 0
            for t, _, kind, note, vel, ch in evs:
                tr.append(mido.Message(kind, note=note, velocity=vel, channel=ch, time=max(0, t - last_t)))
                last_t = t
            mid.tracks.append(tr)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        mid.save(str(out_path))
    else:
        _write_midi_pure_python(out_path, TPB, bp.get("title", "cover"), bpm, key_str, tracks_events, prog_map)

    verified = verify_midi_file(out_path)
    return {
        "style": st_name,
        "style_label": P["label"],
        "orig_bpm": orig_bpm,
        "bpm": bpm,
        "tempo_ratio": round(bpm / max(1.0, orig_bpm), 2),
        "orig_key": keysig(key_tonic, mode, 0),
        "new_key": key_str,
        "transpose": transpose,
        "capo_suggestion": suggest_guitar_capo(new_tonic_pc, mode),
        "total_bars": sum(s["bars"] for s in secs),
        "duration_s": round(t0 / TPB * 60.0 / bpm, 1),
        "midi_path": str(out_path),
        "midi_verified": verified,
        "sections": section_reports,
    }


def export_scaled_lrc(
    source_lrc_path: Path,
    tempo_ratio: float,
    out_lrc_path: Path,
    title: str,
    style_label: str,
) -> Optional[Path]:
    """Co giãn mốc thời gian file .lrc gốc theo tỷ lệ tempo bản cover để nối lại với process_music.py."""
    if not source_lrc_path or not source_lrc_path.is_file() or tempo_ratio <= 0:
        return None
    raw = unicodedata.normalize("NFC", source_lrc_path.read_text(encoding="utf-8", errors="replace"))
    time_scale = 1.0 / tempo_ratio

    def _fmt_ts(sec: float) -> str:
        sec = max(0.0, sec)
        cs = int(round(sec * 100))
        mins, rem = divmod(cs, 6000)
        secs, hun = divmod(rem, 100)
        return f"{mins:02d}:{secs:02d}.{hun:02d}"

    def _scale_match(m: re.Match, open_ch: str, close_ch: str) -> str:
        t = int(m.group(1)) * 60 + int(m.group(2)) + float(f"0.{m.group(3) or '0'}")
        return f"{open_ch}{_fmt_ts(t * time_scale)}{close_ch}"

    out_lines = [f"[ti:{title} ({style_label} Cover)]", "[re:KTT Music Cover Harness]"]
    for ln in raw.splitlines():
        if re.match(r"^\[(ti|re):", ln.strip(), re.IGNORECASE):
            continue
        scaled = re.sub(r"\[(\d{1,2}):(\d{2})(?:\.(\d{2,3}))?\]", lambda m: _scale_match(m, "[", "]"), ln)
        scaled = re.sub(r"<(\d{1,2}):(\d{2})(?:\.(\d{2,3}))?>", lambda m: _scale_match(m, "<", ">"), scaled)
        out_lines.append(scaled)
    out_lrc_path.parent.mkdir(parents=True, exist_ok=True)
    out_lrc_path.write_text(unicodedata.normalize("NFC", "\n".join(out_lines) + "\n"), encoding="utf-8")
    return out_lrc_path


def build_cover_guide_markdown(
    meta: Dict[str, Any],
    bp: Dict[str, Any],
    report: Optional[Dict[str, Any]] = None,
    lyrics_lines: Optional[List[Dict[str, Any]]] = None,
    audio_info: Optional[Dict[str, Any]] = None,
) -> str:
    """Xuất tài liệu hướng dẫn Cover chuẩn Harness (Thông số + Mức độ tin cậy + Chord Chart + Cue Sheet + Verify MIDI)."""
    st = STYLES[meta["style"]]
    title = bp.get("title", "Bài hát")
    src_audio = (report or {}).get("audio_file", bp.get("source_audio", "blueprint.json"))
    src_lyrics = (report or {}).get("lyrics_source", "chưa cung cấp")
    db_conf = float((report or {}).get("downbeat_phase_confidence", 0.0))
    downbeat_level = "Cao" if db_conf >= 0.30 else ("Vừa" if db_conf >= 0.15 else "Thấp — cần kiểm tra phách 1 bằng tai")
    key_level = "Cao (đã chốt theo blueprint)" if bp.get("key_verified") else "Vừa — nên đối chiếu nốt kết cuối bài"

    lyric_tempo_note = "Chưa có dữ liệu lời để kiểm tra mật độ âm tiết."
    if report and report.get("lyrics_analysis", {}).get("available"):
        la = report["lyrics_analysis"]
        orig_sps = float(la["syllables_per_sec"])
        new_sps = round(orig_sps * meta["tempo_ratio"], 2)
        if new_sps > 3.5:
            status = "⚠️ Hơi nhanh với lời gốc — nên bỏ bớt từ nối hoặc giảm nhẹ BPM."
        elif new_sps < 1.15:
            status = "⚠️ Khá chậm — nên ngân dài câu hoặc hát dạng half-time/rubato để không bị hụt hơi."
        else:
            status = "✅ Rất vừa vặn, dễ hát rõ lời và giữ trọn thanh điệu tiếng Việt."
        lyric_tempo_note = (
            f"Gốc `{orig_sps} âm tiết/giây` → Bản cover `{new_sps} âm tiết/giây` (tỷ lệ `{meta['tempo_ratio']}x`) — {status}"
        )

    lines = [
        f"# Kế hoạch Cover: {title} — Phong cách {meta['style_label']}",
        "",
        f"> **Cảm giác phiên bản cover:** {st['feel_desc']}",
        f"> **Truy vết nguồn (`source_id`):** Audio=`{src_audio}` | Lyrics=`{src_lyrics}`",
        "",
        "## 1. Bảng thông số chuyển đổi & Mức độ tin cậy",
        "",
        "| Hạng mục | Bản gốc | Bản Cover | Mức độ tin cậy |",
        "| :--- | :--- | :--- | :--- |",
        f"| **Phong cách** | Theo file nguồn | **{meta['style_label']}** (`{meta['style']}`) | Cao (tất định) |",
        f"| **Giọng (Key)** | `{meta['orig_key']}` | **`{meta['new_key']}`** (Dịch giọng: `{meta['transpose']:+d}` bán cung) | {key_level} |",
        f"| **Tempo (BPM)** | `{meta['orig_bpm']} BPM` | **`{meta['bpm']} BPM`** (`{meta['tempo_ratio']}x`) | Cao (đo DSP + đối chiếu) |",
        f"| **Phách 1 / Ô nhịp** | `{bp.get('time_signature', '4/4')}` | `~{meta['duration_s']} s` (`{meta['total_bars']}` ô nhịp) | {downbeat_level} |",
        f"| **Gợi ý Capo Guitar** | — | {meta['capo_suggestion']} | Cao (tất định) |",
        f"| **Nhạc cụ chính** | — | {st['instruments']} | Cao (theo preset) |",
        f"| **Độ khớp tốc độ lời** | — | {lyric_tempo_note} | Cao (từ file lời) |",
        "",
        "## 2. Chord Chart & Phối khí theo từng đoạn",
        "",
        "| Đoạn | Mốc | Ô nhịp | Intensity | Hợp âm phong cách (Tái hòa âm) | Hợp âm giản lược | Bậc La Mã | Ghi chú |",
        "| :--- | :---: | :---: | :---: | :--- | :--- | :--- | :--- |",
    ]
    for s in meta["sections"]:
        note_s = "Dừng nhạc ở ô cuối (Stop)" if s["stop_last_bar"] else f"Lớp: {', '.join(s['layers'])}"
        styled_str = " \\| ".join(s["styled_chords"])
        simple_str = " \\| ".join(s["simple_chords"])
        roman_str = " – ".join(s["roman_chords"])
        lines.append(
            f"| **{s['name']}** | `{s['start_s']}s` | {s['bars']} | `{s['intensity']}/4` | "
            f"`{styled_str}` | `{simple_str}` | "
            f"`{roman_str}` | {note_s} |"
        )

    lines += [
        "",
        "## 3. Điệu đàn, Groove & Gợi ý hát",
        f"- **Điệu đàn / Groove:** {st['groove_desc']}",
        f"- **Gợi ý cách hát & hơi thở:** {st['vocal_tip']}",
    ]

    if report and report.get("lyrics_analysis", {}).get("available"):
        la = report["lyrics_analysis"]
        lines += [
            f"- **Lưu ý thanh điệu tiếng Việt (Prosody):** Tỷ lệ Bằng `{la['bang_trac_ratio_pct']['bằng (ngang+huyền)']}%` / Trắc `{la['bang_trac_ratio_pct']['trắc (sắc+hỏi+ngã+nặng)']}%`. "
            "Khi đổi phong cách và thêm luyến láy, tuyệt đối giữ đúng hướng dấu thanh (nhất là dấu hỏi/ngã/huyền) để không bị lệch nghĩa ca từ.",
        ]

    # Cue Sheet lời hát theo đoạn (nếu có dữ liệu lời)
    if lyrics_lines:
        lines += [
            "",
            "## 4. Cue Sheet Lời hát & Mốc vào giọng (theo bản Cover)",
            "",
            "> Mốc thời gian dưới đây đã tự động quy đổi theo tỷ lệ tempo bản cover (`1 / tempo_ratio`). Chú ý lấy hơi ở các câu dài > 12 âm tiết.",
            "",
        ]
        time_scale = 1.0 / max(0.1, meta["tempo_ratio"])
        for idx_s, s in enumerate(meta["sections"]):
            s_start = s["start_s"]
            s_end = meta["sections"][idx_s + 1]["start_s"] if idx_s + 1 < len(meta["sections"]) else (meta["duration_s"] + 5.0)
            sec_lyrs = [
                ln for ln in lyrics_lines
                if ln.get("start_s") is not None and (s_start - 1.5 <= ln["start_s"] * time_scale < s_end - 0.3)
            ]
            lines.append(f"### [{s['start_s']}s] {s['name']} — Intensity `{s['intensity']}/4` | Hợp âm: `{' | '.join(s['styled_chords'][:4])}`")
            if not sec_lyrs:
                lines.append("*(Đoạn nhạc dạo / Không lời — tập trung dựng không gian nhạc cụ)*")
            else:
                for ln in sec_lyrs:
                    t_cov = ln["start_s"] * time_scale
                    mm, ss = divmod(int(t_cov), 60)
                    syl_cnt = len(re.findall(r"[A-Za-zÀ-ỹăâêôơưđ]+", ln["text"]))
                    breath = " *(ngắt hơi nhẹ giữa câu)*" if syl_cnt >= 13 else ""
                    lines.append(f"- `{mm:02d}:{ss:02d}` — {ln['text']}{breath}")
            lines.append("")

    mv = meta["midi_verified"]
    sec_num = 5 if lyrics_lines else 4
    lines += [
        f"## {sec_num}. Kết quả kiểm chứng ngược file MIDI & Audio",
        f"- **File MIDI:** `{mv['file']}` | **Định dạng:** SMF Type `{mv['format']}` | **TPB:** `{mv['tpb']}` | **Nốt treo (Stuck notes):** `{mv['total_stuck_notes']}`",
    ]
    if audio_info:
        lines.append(
            f"- **File MP3 Backing Track:** `{Path(audio_info['mp3_path']).name}` | **Dung lượng:** `{audio_info['size_bytes'] // 1024} KB` | "
            f"**Thời lượng:** `{audio_info['duration_s']}s` | **RMS:** `{audio_info['rms_db']} dB` | **Peak:** `{audio_info['peak_db']} dB`"
        )
    lines += [
        "",
        "| Track | Số nốt | Âm vực thấp nhất | Âm vực cao nhất | Nốt treo |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ]
    for tr in mv["tracks_detail"]:
        lines.append(
            f"| `{tr['name']}` | {tr['note_count']} | `{tr['min_note'] or '—'}` | `{tr['max_note'] or '—'}` | `{tr['stuck_notes']}` |"
        )

    lines += [
        "",
        f"## {sec_num + 1}. Lưu ý trước khi thu âm & xuất bản",
        "- Nền MIDI / MP3 Backing Track chỉ bao gồm **hòa âm, bass, pad và bộ gõ** để hát đè lên, tập đàn hoặc nhập vào DAW (FL Studio, Ableton, Logic, Cubase, BandLab); không chứa giọng hát ca sĩ.",
        "- Luôn kiểm tra lại bằng tai: vị trí phách 1, màu hợp âm mở rộng (7/9/sus) có xung đột nửa cung với giai điệu hát chính hay không.",
        "- **Bản quyền:** Khi đăng tải bản cover công khai lên YouTube/TikTok/Spotify, cần tuân thủ chính sách bản quyền âm nhạc của nền tảng và tác giả gốc.",
    ]
    return unicodedata.normalize("NFC", "\n".join(lines) + "\n")


SUNO_STYLE_PROMPTS = {
    "acoustic_piano_unplugged": (
        "Vietnamese Acoustic Piano Unplugged Ballad, warm expressive {gender} vocal, intimate close-mic breathy verse, "
        "emotional chest-voice chorus, soft falsetto fade-out ending, fingerpicked acoustic steel guitar, grand piano, "
        "warm cello strings pad, subtle cajon and shaker, {key}, {bpm} BPM, clean studio live feel",
        "heavy rock drums, distorted electric guitar, EDM, heavy autotune, screaming, metal",
    ),
    "acoustic_ballad": (
        "Vietnamese Acoustic Ballad, warm {gender} vocal, acoustic steel guitar fingerpicking and gentle strumming, "
        "light bass, soft cajon, subtle strings, {key}, {bpm} BPM, intimate unplugged studio mix",
        "heavy rock drums, distorted guitar, EDM synth, autotune",
    ),
    "piano_ballad": (
        "Vietnamese Piano Ballad, expressive {gender} vocal, solo grand piano arpeggios, emotional cinematic strings, "
        "delicate rubato phrasing, {key}, {bpm} BPM, clean warm reverb",
        "heavy drums, distorted guitar, EDM, fast rap",
    ),
    "lofi_chill": (
        "Vietnamese Lo-fi Chill R&B Ballad, soft breathy {gender} vocal, laid-back phrasing, warm Rhodes electric piano, "
        "jazz m9 chords, boom-bap vinyl drums, gentle rain ambience, {key}, {bpm} BPM, late night chill",
        "loud rock drums, screaming, distorted guitar, bright EDM",
    ),
    "bossa_nova": (
        "Vietnamese Bossa Nova Acoustic, relaxed smooth {gender} vocal, nylon guitar clave rhythm, warm upright bass, "
        "soft flute pad, brush rim percussion, {key}, {bpm} BPM, breezy cafe acoustic",
        "heavy rock drums, metal, EDM drop, screaming",
    ),
    "bolero": (
        "Vietnamese Bolero Trữ Tình, sweet emotional {gender} vocal with gentle vibrato, nylon guitar bolero rhythm, "
        "acoustic bass, warm strings, soft bongo and clave, {key}, {bpm} BPM, classic nostalgic studio mix",
        "rock drums, EDM, rap, heavy distortion",
    ),
    "jazz_ballad": (
        "Vietnamese Jazz Ballad Neo-Soul, soulful warm {gender} vocal, Rhodes piano extended chords, walking upright bass, "
        "soft ride brush drums, late-night lounge atmosphere, {key}, {bpm} BPM",
        "rock distortion, EDM, heavy kick, autotune",
    ),
    "pop_rock": (
        "Vietnamese Pop Rock Power Ballad, powerful {gender} vocal, overdrive electric guitars, punchy rock drums, "
        "energetic bass, soaring chorus, {key}, {bpm} BPM",
        "lo-fi vinyl, acoustic solo, ambient sleep",
    ),
    "edm_pop": (
        "Vietnamese Melodic EDM Pop, clear emotional {gender} vocal, sidechain synth chords, four-on-the-floor kick, "
        "clean vocal mix, emotional drop, {key}, {bpm} BPM",
        "heavy metal, acoustic folk, slow rubato",
    ),
    "orchestral": (
        "Vietnamese Cinematic Orchestral Ballad, soaring {gender} vocal, lush legato string orchestra, cello, grand piano, "
        "emotional crescendo, {key}, {bpm} BPM, film soundtrack quality",
        "EDM, trap hi-hats, lo-fi vinyl, rock distortion",
    ),
}


def build_suno_cover_prompt(
    meta: Dict[str, Any],
    bp: Dict[str, Any],
    lyrics_lines: Optional[List[Dict[str, Any]]] = None,
    vocal_gender: str = "male baritone-tenor",
) -> str:
    """Sinh gói Prompt + Exclude Styles + Cấu hình Cover + Lyrics gắn Meta-Tags sẵn sàng dán vào Suno AI / Udio."""
    st_name = meta["style"]
    tmpl_pos, neg_prompt = SUNO_STYLE_PROMPTS.get(st_name, SUNO_STYLE_PROMPTS["acoustic_piano_unplugged"])
    bpm_int = int(round(meta["bpm"]))
    pos_prompt = tmpl_pos.format(gender=vocal_gender, key=meta["new_key"], bpm=bpm_int)
    title = bp.get("title", "Bài hát")

    lines = [
        f"# Gói Prompt Cover Giọng Nam (Suno AI / Udio): {title}",
        "",
        "## 1. Thiết lập chế độ Cover trên Suno AI (v4 / v4.5)",
        "- **Chế độ:** `Cover` (Upload file âm thanh gốc để giữ nguyên 100% giai điệu gốc, hoặc upload file MP3 nền Acoustic nếu muốn phối theo hợp âm mới).",
        "- **Vocal Gender:** `Male`",
        "- **Audio Influence:** `65%` *(giữ chắc giai điệu gốc nhưng vẫn đổi toàn bộ nhạc cụ sang Acoustic/Piano)*",
        "- **Style Influence:** `75%` *(ép chặt chất Acoustic / Piano Unplugged & giọng nam trầm ấm)*",
        "- **Weirdness:** `20%` *(giữ chuẩn cao độ và dấu thanh tiếng Việt, tránh lạc nhịp)*",
        "",
        "## 2. Style of Music (Copy dán vào ô Style Prompt)",
        "```text",
        pos_prompt,
        "```",
        "",
        "## 3. Exclude Styles (Copy dán vào ô loại trừ để không bị kéo về bản Rock gốc)",
        "```text",
        neg_prompt,
        "```",
        "",
        "## 4. Lyrics kèm Meta-Tags điều khiển biểu diễn (Copy dán vào ô Lyrics)",
        "```text",
    ]

    if lyrics_lines:
        time_scale = 1.0 / max(0.1, meta["tempo_ratio"])
        used_indices = set()
        for idx_s, s in enumerate(meta["sections"]):
            s_start = s["start_s"]
            s_end = meta["sections"][idx_s + 1]["start_s"] if idx_s + 1 < len(meta["sections"]) else (meta["duration_s"] + 10.0)
            tag_name = s["name"]
            inten = s["intensity"]
            cue = (
                "Instrumental, Soft Acoustic Guitar & Grand Piano"
                if inten == 0
                else ("Soft, Intimate, Breathy Male Vocal" if inten == 1 else ("Warm Build-up, Strings Swell" if inten == 2 else ("Emotional Warm Male Vocal, Acoustic Strumming & Light Cajon" if inten == 3 else "Climax, Full Acoustic Unplugged, Passionate Vocal")))
            )
            lines.append(f"[{tag_name} - {cue}]")
            sec_found = False
            for li, ln in enumerate(lyrics_lines):
                if li in used_indices:
                    continue
                if ln.get("start_s") is not None:
                    t_cov = ln["start_s"] * time_scale
                    if s_start - 1.5 <= t_cov < s_end - 0.3:
                        lines.append(ln["text"])
                        used_indices.add(li)
                        sec_found = True
            if not sec_found and inten > 0:
                lines.append("(Instrumental transition)")
            lines.append("")
        # Thêm các dòng còn sót cuối bài (nếu có)
        rem = [ln["text"] for li, ln in enumerate(lyrics_lines) if li not in used_indices]
        if rem:
            lines.append("[Outro - Soft Falsetto Fade Out]")
            lines.extend(rem)
            lines.append("")
    else:
        lines.append("(Dán lời bài hát chuẩn kèm thẻ [Intro], [Verse], [Chorus], [Bridge], [Outro] vào đây)")

    lines.append("```")
    return unicodedata.normalize("NFC", "\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description="Sinh nền MIDI cover và hướng dẫn chi tiết cho 9 phong cách.")
    ap.add_argument("blueprint", nargs="?", help="Đường dẫn file blueprint JSON")
    ap.add_argument("--out", default="cover.mid", help="File MIDI đầu ra (khi chạy 1 phong cách)")
    ap.add_argument("--out-dir", help="Thư mục đầu ra (khi dùng --all-styles hoặc --styles)")
    ap.add_argument("--style", help="Tên 1 phong cách cover")
    ap.add_argument("--styles", help="Danh sách nhiều phong cách cách nhau dấu phẩy (vd: lofi_chill,bossa_nova,pop_rock)")
    ap.add_argument("--all-styles", action="store_true", help="Sinh toàn bộ 9 phong cách để so sánh")
    ap.add_argument("--transpose", type=int, default=0, help="Dịch giọng theo số bán cung (vd: -2, +2)")
    ap.add_argument("--tempo", type=float, help="Ghi đè tempo (BPM) cụ thể")
    ap.add_argument("--guide", action="store_true", help="Xuất kèm file hướng dẫn Cover Markdown (.md)")
    ap.add_argument("--report", help="Đường dẫn bao_cao.json (từ phan_tich_nhac.py) để tích hợp kiểm tra tốc độ lời hát")
    ap.add_argument("--list-styles", action="store_true", help="Liệt kê 9 phong cách hỗ trợ")
    ap.add_argument("--verify", help="Đọc ngược và kiểm chứng 1 file MIDI bất kỳ")
    a = ap.parse_args()

    if a.list_styles:
        for k, v in STYLES.items():
            print(f"{k:16s} | {v['label']} (tempo x{v['tempo_mult']})")
        return

    if a.verify:
        res = verify_midi_file(Path(a.verify).resolve())
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return

    if not a.blueprint:
        ap.error("Cần truyền file blueprint.json (hoặc dùng --list-styles / --verify)")

    bp = json.loads(Path(a.blueprint).read_text(encoding="utf-8"))
    report = json.loads(Path(a.report).read_text(encoding="utf-8")) if a.report and Path(a.report).is_file() else None

    target_styles: List[str]
    if a.all_styles:
        target_styles = list(STYLES.keys())
    elif a.styles:
        target_styles = [s.strip() for s in a.styles.split(",") if s.strip()]
    else:
        target_styles = [a.style or bp.get("style", "acoustic_ballad")]

    multi = len(target_styles) > 1 or bool(a.out_dir)
    out_dir = Path(a.out_dir).resolve() if a.out_dir else Path(a.out).resolve().parent
    out_dir.mkdir(parents=True, exist_ok=True)

    summary_rows = []
    for st_name in target_styles:
        midi_out = (out_dir / f"{st_name}.mid") if multi else Path(a.out).resolve()
        meta = generate_cover_midi(bp, midi_out, style=st_name, transpose=a.transpose, tempo_override=a.tempo)
        mv = meta["midi_verified"]
        print(
            f"✓ {midi_out.name:24s} | style={st_name:15s} | key={meta['new_key']:4s} | "
            f"tempo={meta['bpm']:5.1f} BPM | dur~{meta['duration_s']:5.1f}s | stuck={mv['total_stuck_notes']}"
        )
        if a.guide or multi:
            guide_path = out_dir / f"cover_guide_{st_name}.md"
            guide_path.write_text(build_cover_guide_markdown(meta, bp, report=report), encoding="utf-8")
        summary_rows.append(meta)

    if multi and len(summary_rows) > 1:
        comp_lines = [
            f"# So sánh các phong cách Cover: {bp.get('title', 'Bài hát')}",
            "",
            "| Phong cách | Giọng | Tempo | Thời lượng | Capo Guitar | File MIDI | Hướng dẫn |",
            "| :--- | :---: | :---: | :---: | :--- | :--- | :--- |",
        ]
        for m in summary_rows:
            comp_lines.append(
                f"| **{m['style_label']}** (`{m['style']}`) | `{m['new_key']}` | `{m['bpm']} BPM` | "
                f"`~{m['duration_s']}s` | {m['capo_suggestion']} | `{Path(m['midi_path']).name}` | `cover_guide_{m['style']}.md` |"
            )
        (out_dir / "so_sanh_phong_cach.md").write_text(
            unicodedata.normalize("NFC", "\n".join(comp_lines) + "\n"),
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
