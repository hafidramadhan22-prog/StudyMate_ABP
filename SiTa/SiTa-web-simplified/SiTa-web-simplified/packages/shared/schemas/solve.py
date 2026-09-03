"""v0 `/solve` request/response contract (ARCHITECTURE §2: contracts are code, not prose).

DRAFT — sign-off by all 3 groups at the M0 joint session (19 Jul 2026); after that,
changes only via PR + the 3-day meeting, exactly like the DB schema.
Owner: J4 (this file), J8 (api payloads). apps/web consumes generated TS types, never hand-written.

One schema, one `slot_model` discriminator (v1.8, review B4):
  - "continuous": structural/meet — window + duration, options are clock-time slots (FR-J4-04)
  - "discrete":   sidang — tanggal x sesi(1-4) x room (v1.4), needs the J3 block

The J3 block is OPTIONAL: absent = plain J4 solve; present = sidang constraints
(FR-J4-03: J3 extends the schema without forking J4 code paths).

Self-check (validates both fixtures, no server needed):
    cd packages/shared/schemas && python solve.py
"""
from __future__ import annotations

import enum
from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, Field, model_validator

try:  # package import (apps) / direct script run (self-check, CI)
    from .errors import ErrorBody, ErrorCode, ErrorInfo  # noqa: F401  (re-exported)
except ImportError:
    from errors import ErrorBody, ErrorCode, ErrorInfo  # noqa: F401


# ---------------------------------------------------------------- shared enums (mirror models.py)
class KK(str, enum.Enum):
    CITI = "CITI"
    DSIS = "DSIS"
    SEAL = "SEAL"


class RequestJenis(str, enum.Enum):
    rapat_struktural = "rapat_struktural"
    meet_spesifik = "meet_spesifik"
    sidang_window = "sidang_window"


class BagianHari(str, enum.Enum):
    pagi = "pagi"
    siang = "siang"
    sore = "sore"


class BalancingMode(str, enum.Enum):  # FR-J3-04 — active default = soft_quota (v1.6)
    soft_quota = "soft_quota"
    hard_quota = "hard_quota"
    equalize = "equalize"


class Rung(str, enum.Enum):  # FR-J4-06 ladder, order locked v1.7
    R1_WIDEN_WINDOW = "R1"
    R2_NON_PREFERRED_HOURS = "R2"
    R3_DROP_OPTIONAL_PARTICIPANTS = "R3"
    R4_SHORTEN_OR_SPLIT = "R4"
    R5_COORDINATOR_OVERRIDE = "R5"


# ---------------------------------------------------------------- request parts
class Interval(BaseModel):
    starts_at: datetime  # tz-aware, Asia/Jakarta (+07:00)
    ends_at: datetime


class DosenAvailability(BaseModel):
    """Aggregated FREE intervals per lecturer — apps/api has already applied
    busy-wins + explicit override (FR-J4-02); the solver never re-aggregates."""
    dosen_id: int
    free: list[Interval] = Field(default_factory=list)


class Preference(BaseModel):
    """Soft preference row (dosen_preferensi) — objective term, never a hard constraint
    (FR-J3-09 time-of-day, FR-J3-06 room; room list may be empty until post-MVP)."""
    dosen_id: int
    tanggal: date | None = None          # None = general
    bagian_hari: BagianHari | None = None
    room_id: int | None = None


class Recurrence(BaseModel):  # FR-J4-08 (Should — first on the cut ladder's C4)
    freq: Literal["weekly"] = "weekly"
    count: int = Field(ge=2, le=26)


class SessionDef(BaseModel):
    """SESI -> clock time, from the `sessions` reference table (v1.8, review B4)."""
    sesi: int = Field(ge=1, le=4)
    starts_at: time
    ends_at: time


class SidangStudent(BaseModel):
    nim: str
    nama: str
    email: str | None = None             # required upload column (v1.9); None only pre-validation
    judul: str | None = None
    skema: str | None = None
    prodi: str | None = None
    kk: list[KK] = Field(min_length=1, max_length=2)  # 2 entries = dual-KK judul (v1.6)
    p1_dosen_id: int
    p2_dosen_id: int | None = None
    topik_proposal_id: int | None = None  # SiPProp traceability (FR-J3-01)


class J3Block(BaseModel):
    """Sidang constraint block — optional; ignored by J4 when absent (FR-J4-03)."""
    sessions: list[SessionDef] = Field(min_length=1)
    room_ids: list[int] = Field(min_length=1)         # FR-J3-06 auto-assign pool
    students: list[SidangStudent] = Field(min_length=1)
    supervisor_neq_examiner: bool = True              # FR-J3-05 (default on, toggleable)
    examiner_same_kk: bool = True                     # FR-J3-01 (cross-KK only for dual-KK judul)
    balancing_mode: BalancingMode = BalancingMode.soft_quota
    quota: int | None = None                          # soft/hard threshold (FR-J3-04)
    min_gap_minutes: int = 30                         # FR-J3-10, default locked v1.7


class SolveRequest(BaseModel):
    request_id: int
    jenis: RequestJenis
    slot_model: Literal["continuous", "discrete"]     # v1.8 discriminator
    window_start: date
    window_end: date
    availability: list[DosenAvailability]
    preferences: list[Preference] = Field(default_factory=list)
    n_options: int = 3                                # FR-J4-04
    seed: int = 0                                     # identical input -> identical output (FR-J4-03)
    round: int = Field(default=1, ge=1, le=3)         # FR-J4-05, bound locked v1.7
    relaxations_applied: list[Rung] = Field(default_factory=list)  # accepted rungs so far
    # continuous only:
    participants: list[int] | None = None             # dosen_ids
    duration_minutes: int | None = None
    recurrence: Recurrence | None = None
    # discrete only:
    j3: J3Block | None = None
    # negotiation extras (FR-J4-05 free-text preference, already extracted upstream);
    # loose in v0 — tighten at the joint session once real payloads exist.
    extra_constraints: dict = Field(default_factory=dict)

    @model_validator(mode="after")
    def _slot_model_requirements(self):
        if self.window_end < self.window_start:
            raise ValueError("window_end < window_start")
        if self.slot_model == "continuous":
            if not self.participants or not self.duration_minutes:
                raise ValueError("continuous solve needs participants + duration_minutes")
        else:
            if self.j3 is None:
                raise ValueError("discrete solve needs the j3 block (sessions/rooms/students)")
        return self


# ---------------------------------------------------------------- response parts
class ScoreBreakdown(BaseModel):  # FR-J4-04 explanation, deterministic
    participants_available: int
    preference_fit: float = 0.0
    load_effect: float = 0.0


class SlotOption(BaseModel):
    """Continuous option (structural/meet)."""
    rank: int
    starts_at: datetime
    ends_at: datetime
    score: float
    explanation: str                     # verbatim-ready, formal Indonesian
    breakdown: ScoreBreakdown


class SidangSlot(BaseModel):
    """Discrete assignment (one per student)."""
    nim: str
    tanggal: date
    sesi: int = Field(ge=1, le=4)
    room_id: int
    penguji1_dosen_id: int
    penguji2_dosen_id: int
    explanation: str


class LoadSummary(BaseModel):  # DEMO §4 proposal view (min/max/median + warnings)
    min: int
    max: int
    median: float
    warnings: list[str] = Field(default_factory=list)  # soft-quota "sudah sekian" lines (FR-J3-04)


class NextRelaxation(BaseModel):
    """ONE rung at a time (FR-J4-06, locked v1.7) — never the whole ladder."""
    rung: Rung
    description: str                     # verbatim-ready copy for the dashboard
    preview: str | None = None           # e.g. "3 slot ditemukan" if cheaply computable


class SolveResponse(BaseModel):
    request_id: int
    status: Literal["feasible", "infeasible"]
    options: list[SlotOption] = Field(default_factory=list)       # continuous + feasible
    assignments: list[SidangSlot] = Field(default_factory=list)   # discrete + feasible
    load: LoadSummary | None = None                               # discrete + feasible
    next_relaxation: NextRelaxation | None = None                 # infeasible only
    solve_ms: int = 0
    seed: int = 0

    @model_validator(mode="after")
    def _status_shape(self):
        if self.status == "infeasible" and self.next_relaxation is None:
            raise ValueError("infeasible response must propose exactly one next_relaxation (FR-J4-06)")
        return self


if __name__ == "__main__":
    # Self-check: both worked fixtures validate against the models (M0 exit gate artifact).
    import json
    from pathlib import Path

    fixtures = Path(__file__).resolve().parent.parent / "fixtures"
    for name in ("structural_example.json", "sidang_example.json"):
        data = json.loads((fixtures / name).read_text(encoding="utf-8"))
        req = SolveRequest.model_validate(data["request"])
        res = SolveResponse.model_validate(data["response"])
        assert req.request_id == res.request_id, name
        print(f"OK — {name}: slot_model={req.slot_model}, status={res.status}")
    print("OK — /solve contract v0 fixtures validate")
