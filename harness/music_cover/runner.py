# -*- coding: utf-8 -*-
"""
Pha 5: RETRY + Nhật ký truy vết JSONL (runs/) + Cổng Xuất Bản (Publishable Gate -> output/).
Điều phối khép kín 5 pha GATHER -> CURATE -> ACT -> VERIFY -> RETRY với trần cứng và phát hiện dậm chân.
"""
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .act import execute_cover_generation, run_dsp_analysis_tool
from .curate import curate_music_context
from .gather import gather_music_sources
from .schemas import GateResult, HarnessBudget, PhaseTrace, RunResult
from .verify import verify_music_cover_outputs

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class MusicCoverHarnessRunner:
    """Bộ điều phối Harness Engineering 5 pha cho hệ thống Phân tích & Cover Nhạc."""

    def __init__(self, budget: Optional[HarnessBudget] = None):
        self.budget = budget or HarnessBudget()
        self.runs_dir = BASE_DIR / "runs"
        self.runs_dir.mkdir(parents=True, exist_ok=True)

    def _log_trace(self, trace_path: Path, trace: PhaseTrace) -> None:
        with trace_path.open("a", encoding="utf-8") as f:
            f.write(trace.to_json_line() + "\n")

    def run(
        self,
        audio_path: Path,
        styles: List[str],
        title: Optional[str] = None,
        lyrics_path: Optional[Path] = None,
        blueprint_path: Optional[Path] = None,
        tonic: Optional[str] = None,
        sections: int = 9,
        transpose: int = 0,
        tempo_override: Optional[float] = None,
        render_mp3: bool = False,
        with_vocal: bool = False,
        vocal_stem_path: Optional[Path] = None,
        transcribe: bool = False,
        no_vocal: bool = False,
        publish_dir: Optional[Path] = None,
    ) -> RunResult:
        run_id = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        trace_path = self.runs_dir / f"music_cover_{run_id}.jsonl"
        t_run_start = time.perf_counter()

        audio_path = audio_path.resolve()
        song_title = title or audio_path.stem.replace("_", " ")
        target_publish_dir = (
            publish_dir.resolve() if publish_dir
            else (BASE_DIR / "output" / "music" / audio_path.stem / "cover")
        )
        staging_dir = target_publish_dir.parent / f"_staging_cover_{run_id}"
        analysis_staging = staging_dir / "analysis"

        # ── PHA 1: GATHER ───────────────────────────────────────────────────
        t0 = time.perf_counter()
        evidence, raw_lyrics = gather_music_sources(audio_path, lyrics_path=lyrics_path, blueprint_path=blueprint_path)
        resolved_lyr = None
        for ev in evidence:
            if ev.kind == "lyrics" and ev.ok and ev.uri:
                cand = BASE_DIR / ev.uri if not Path(ev.uri).is_absolute() else Path(ev.uri)
                if cand.is_file():
                    resolved_lyr = cand

        audio_ok = any(e.kind == "audio" and e.ok for e in evidence)
        self._log_trace(trace_path, PhaseTrace(
            run_id=run_id, attempt=0, phase="GATHER",
            status="ok" if audio_ok else "failed",
            elapsed_ms=int((time.perf_counter() - t0) * 1000),
            summary={"sources": [e.source_id for e in evidence], "lyric_lines": len(raw_lyrics)},
        ))
        if not audio_ok:
            return RunResult(
                run_id=run_id, status="failed", publishable=False, attempts=0,
                output_dir=staging_dir, trace_path=trace_path, gates=[],
                escalation_reason="Thiếu nguồn âm thanh hợp lệ ở pha GATHER.",
            )

        # Chạy phân tích DSP 1 lần vào vùng staging/analysis
        t0 = time.perf_counter()
        analysis_report = run_dsp_analysis_tool(
            audio_path=audio_path,
            out_dir=analysis_staging,
            title=song_title,
            lyrics_path=resolved_lyr,
            tonic=tonic,
            sections=sections,
            transcribe=transcribe,
            no_vocal=no_vocal,
            budget=self.budget,
        )
        self._log_trace(trace_path, PhaseTrace(
            run_id=run_id, attempt=0, phase="ACT_DSP",
            status="ok",
            elapsed_ms=int((time.perf_counter() - t0) * 1000),
            summary={"tempo_bpm": analysis_report.get("tempo_bpm"), "key_top": analysis_report.get("key_top", [])[:2]},
        ))

        # ── VÒNG LẶP CURATE -> ACT -> VERIFY -> RETRY ──────────────────────
        strict_repair = False
        prev_failed_signature: Optional[str] = None
        last_gates: List[GateResult] = []
        last_artifacts: Dict[str, Any] = {}
        attempt = 0

        for attempt in range(1, self.budget.max_retries + 2):
            if (time.perf_counter() - t_run_start) > self.budget.max_total_seconds:
                self._log_trace(trace_path, PhaseTrace(
                    run_id=run_id, attempt=attempt, phase="RETRY",
                    status="timeout_escalated", elapsed_ms=0,
                    summary={"reason": "Vượt trần thời gian tổng"},
                ))
                break

            # PHA 2: CURATE
            t0 = time.perf_counter()
            ctx = curate_music_context(
                title=song_title,
                audio_path=audio_path,
                lyrics_path=resolved_lyr,
                custom_blueprint_path=blueprint_path,
                evidence=evidence,
                raw_lyric_lines=raw_lyrics,
                analysis_report=analysis_report,
                budget=self.budget,
                strict_repair=strict_repair,
            )
            self._log_trace(trace_path, PhaseTrace(
                run_id=run_id, attempt=attempt, phase="CURATE",
                status="ok",
                elapsed_ms=int((time.perf_counter() - t0) * 1000),
                summary={
                    "strict_repair": strict_repair,
                    "dropped_count": len(ctx.dropped),
                    "vocal_onset_s": ctx.vocal_onset_s,
                    "token_estimate": ctx.token_estimate,
                },
            ))

            # PHA 3: ACT
            t0 = time.perf_counter()
            last_artifacts = execute_cover_generation(
                ctx=ctx,
                staging_dir=staging_dir,
                styles=styles,
                transpose=transpose,
                tempo_override=tempo_override,
                render_mp3=render_mp3,
                with_vocal=with_vocal,
                vocal_stem_path=vocal_stem_path,
            )
            self._log_trace(trace_path, PhaseTrace(
                run_id=run_id, attempt=attempt, phase="ACT",
                status="ok",
                elapsed_ms=int((time.perf_counter() - t0) * 1000),
                summary={"styles": styles, "render_mp3": render_mp3, "with_vocal": bool(with_vocal or vocal_stem_path)},
            ))

            # PHA 4: VERIFY
            t0 = time.perf_counter()
            last_gates = verify_music_cover_outputs(ctx, last_artifacts, render_mp3=bool(render_mp3 or with_vocal or vocal_stem_path))
            blockers_failed = [g for g in last_gates if not g.passed and g.severity == "blocker"]
            self._log_trace(trace_path, PhaseTrace(
                run_id=run_id, attempt=attempt, phase="VERIFY",
                status="passed" if not blockers_failed else "failed",
                elapsed_ms=int((time.perf_counter() - t0) * 1000),
                summary={
                    "passed": sum(1 for g in last_gates if g.passed),
                    "total": len(last_gates),
                    "blockers_failed": [g.gate_id for g in blockers_failed],
                },
            ))

            if not blockers_failed:
                # ── CỔNG XUẤT BẢN (PUBLISHABLE GATE -> output/) ─────────────
                t0 = time.perf_counter()
                if target_publish_dir.exists():
                    shutil.rmtree(target_publish_dir)
                shutil.move(str(staging_dir), str(target_publish_dir))

                # Cập nhật lại đường dẫn sau khi promote từ staging sang output/
                def _repath(p_str: Optional[str]) -> Optional[str]:
                    if not p_str:
                        return None
                    p_obj = Path(p_str)
                    if not p_obj.is_relative_to(staging_dir):
                        return p_str
                    return str(target_publish_dir / p_obj.relative_to(staging_dir))

                last_artifacts["blueprint_path"] = _repath(last_artifacts["blueprint_path"])
                last_artifacts["comparison_path"] = _repath(last_artifacts.get("comparison_path"))
                for item in last_artifacts["generated"]:
                    item["midi_path"] = _repath(item["midi_path"])
                    item["guide_path"] = _repath(item["guide_path"])
                    item["suno_prompt_path"] = _repath(item.get("suno_prompt_path"))
                    item["scaled_lrc_path"] = _repath(item.get("scaled_lrc_path"))
                    if item.get("mp3_info"):
                        item["mp3_info"]["mp3_path"] = _repath(item["mp3_info"]["mp3_path"])
                    if item.get("vocal_mix_info"):
                        item["vocal_mix_info"]["mp3_path"] = _repath(item["vocal_mix_info"]["mp3_path"])

                rel_pub = (
                    str(target_publish_dir.relative_to(BASE_DIR))
                    if target_publish_dir.is_relative_to(BASE_DIR)
                    else target_publish_dir.name
                )
                self._log_trace(trace_path, PhaseTrace(
                    run_id=run_id, attempt=attempt, phase="PUBLISH",
                    status="verified",
                    elapsed_ms=int((time.perf_counter() - t0) * 1000),
                    summary={"published_dir": rel_pub},
                ))
                return RunResult(
                    run_id=run_id,
                    status="verified",
                    publishable=True,
                    attempts=attempt,
                    output_dir=target_publish_dir,
                    trace_path=trace_path,
                    gates=last_gates,
                    artifacts=last_artifacts,
                )

            # PHA 5: RETRY có chẩn đoán + phát hiện dậm chân
            sig = "|".join(sorted(g.gate_id for g in blockers_failed))
            if sig == prev_failed_signature or attempt > self.budget.max_retries:
                self._log_trace(trace_path, PhaseTrace(
                    run_id=run_id, attempt=attempt, phase="RETRY",
                    status="escalated",
                    elapsed_ms=0,
                    summary={"reason": "Lỗi lặp lại/dậm chân hoặc vượt trần max_retries", "failed_gates": sig},
                ))
                break

            prev_failed_signature = sig
            strict_repair = True
            self._log_trace(trace_path, PhaseTrace(
                run_id=run_id, attempt=attempt, phase="RETRY",
                status="retrying",
                elapsed_ms=0,
                summary={"remediation": [g.remediation for g in blockers_failed if g.remediation]},
            ))

        # Không đạt Publishable Gate -> chuyển sang thư mục _draft/ và escalate
        draft_dir = target_publish_dir.parent / f"_draft_cover_{run_id}"
        if staging_dir.exists():
            shutil.move(str(staging_dir), str(draft_dir))
        failed_ids = [g.gate_id for g in last_gates if not g.passed and g.severity == "blocker"]
        return RunResult(
            run_id=run_id,
            status="escalated",
            publishable=False,
            attempts=attempt,
            output_dir=draft_dir,
            trace_path=trace_path,
            gates=last_gates,
            artifacts=last_artifacts,
            escalation_reason=f"Không vượt qua cổng kiểm chứng: {', '.join(failed_ids)}. Giữ tại {draft_dir.name} để con người rà soát.",
        )
