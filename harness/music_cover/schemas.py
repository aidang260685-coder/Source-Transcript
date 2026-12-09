# -*- coding: utf-8 -*-
"""Hợp đồng dữ liệu (Schemas) chuẩn Harness Engineering cho pipeline Phân tích & Cover Nhạc."""
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class HarnessBudget:
    """Trần cứng (Hard Caps) ngăn vòng lặp chạy lạc hoặc vượt tài nguyên."""
    max_retries: int = 2
    max_total_seconds: float = 180.0
    tool_timeout_seconds: float = 90.0
    max_lyric_lines_in_context: int = 120


@dataclass
class EvidenceItem:
    """Mỗi mẩu bằng chứng thu thập ở pha GATHER đều có source_id, uri, timestamp."""
    source_id: str
    kind: str  # "audio" | "lyrics" | "blueprint"
    uri: str
    collected_at: str
    ok: bool
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DroppedRecord:
    """Sổ cái các mục bị loại bỏ ở pha CURATE kèm lý do minh bạch."""
    item: str
    reason: str


@dataclass
class CuratedMusicContext:
    """Ngữ cảnh đã sàng lọc sạch sau pha CURATE để giao cho pha ACT."""
    title: str
    audio_path: Path
    lyrics_path: Optional[Path]
    custom_blueprint_path: Optional[Path]
    evidence: List[EvidenceItem]
    dropped: List[DroppedRecord]
    lyric_lines: List[Dict[str, Any]]
    vocal_onset_s: Optional[float]
    analysis_report: Dict[str, Any]
    blueprint: Dict[str, Any]
    token_estimate: int


@dataclass
class GateResult:
    """Kết quả từng Cổng kiểm chứng tất định (Deterministic Gate) ở pha VERIFY."""
    gate_id: str
    name: str
    passed: bool
    severity: str  # "blocker" | "warning"
    detail: str
    remediation: Optional[str] = None


@dataclass
class PhaseTrace:
    """Bản ghi vết JSONL cho từng pha, lưu tại runs/music_cover_<run_id>.jsonl."""
    run_id: str
    attempt: int
    phase: str  # GATHER | CURATE | ACT | VERIFY | RETRY | PUBLISH
    status: str
    elapsed_ms: int
    summary: Dict[str, Any] = field(default_factory=dict)

    def to_json_line(self) -> str:
        import json
        return json.dumps(asdict(self), ensure_ascii=False, default=str)


@dataclass
class RunResult:
    """Kết quả cuối cùng của Harness — chỉ publishable=True mới được promote ra output/."""
    run_id: str
    status: str  # "verified" | "escalated" | "failed"
    publishable: bool
    attempts: int
    output_dir: Path
    trace_path: Path
    gates: List[GateResult]
    artifacts: Dict[str, Any] = field(default_factory=dict)
    escalation_reason: Optional[str] = None
