# -*- coding: utf-8 -*-
"""
Harness Engineering Framework (2026)
Hệ thống Nhận thức & Điều phối Tự trị Khép kín:
  GATHER -> CURATE -> ACT -> VERIFY -> RETRY

Phục vụ xử lý biên bản họp, chuẩn hoá danh xưng & bảo toàn sự thật (Zero Hallucination)
cho Công ty TNHH Kiên Thành Tín (KTT).
"""

__version__ = "2026.1.0"
__author__ = "Senior AI Cognitive System Architect"

try:
    from .orchestrator import AutonomousMeetingHarness
except ImportError:
    AutonomousMeetingHarness = None  # type: ignore

from .schemas import MeetingAST, VerificationReport, ActionItem, Attendee
from .music_cover import MusicCoverHarnessRunner, HarnessBudget

__all__ = [
    "AutonomousMeetingHarness",
    "MusicCoverHarnessRunner",
    "HarnessBudget",
    "MeetingAST",
    "VerificationReport",
    "ActionItem",
    "Attendee",
]
