"""태블릿 펜 점 단위 녹화(앱 0.4.2) 읽기 도구 — 내려받기 · 시간 줄 · 끊긴 순간 · 차례별 획 수.

설계서 ``docs/specs/2026-12-20-tablet-pen-raw-recording_SPEC.md`` 5번. 줄 모양의 정본은 앱의
``android/foms-tablet/app/src/main/kotlin/kr/foms/tablet/rec/RecFormat.kt`` 맨 위 주석이다(H · E · P · M 칸).

하위 명령
* ``fetch --date YYYY-MM-DD [--sid X] --out DIR`` : R2 ``diag/pen-rec/<날짜>/<계정>-<sid>/<번호>.csv.gz`` 를 내려받는다.
  환경변수 ``R2_*`` 를 서버와 같은 이름으로 읽는다(값은 어디에도 찍지 않는다).
* ``load DIR`` : 조각을 번호 순으로 이어 풀고 줄 수 · 길이 · 판단 줄 수를 요약한다.
* ``timeline DIR [--from ms --to ms]`` : 표본 한 줄씩(상대 ms · 동작 · 포인터 · 좌표 · 필압 · 거리 · 기울기) + 판단 줄을 끼워 찍는다.
* ``gaps DIR [--win 200]`` : 펜 UP 뒤 150ms 안에 펜 DOWN 이 온 틈과 앱이 펜을 댄 채 끊은 자리(M cut)의 ±win ms 를 찍는다.
* ``steps DIR [--truth 10,10]`` : 띠의 [다음] 표시(M step)로 나눠 차례마다 펜 획 수를 센다.

읽는 일(:func:`parse_recording` 등)은 순수 함수라 R2 없이 시험한다. 출력은 UTF-8.
"""

from __future__ import annotations

import argparse
import gzip
import os
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

# ── 줄 칸 이름(RecFormat.kt 와 같은 순서) ──
E_NAMES = ("seq", "layer", "recv", "et", "dt", "action", "aidx", "pc", "hist", "flags", "source", "dev", "btn", "cls")
P_NAMES = (
    "seq", "hi", "t", "pid", "tool", "x", "y", "p", "size", "tmaj", "tmin", "wmaj", "wmin", "ori", "dist", "tilt", "rawx", "rawy",
)
M_NAMES = ("t", "evseq", "code", "a", "b")
RAW_NONE = -(2**31)  # Int.MIN_VALUE

ACTION_NAMES = {
    0: "DOWN", 1: "UP", 2: "MOVE", 3: "CANCEL", 5: "POINTER_DOWN", 6: "POINTER_UP",
    7: "HOVER_MOVE", 9: "HOVER_ENTER", 10: "HOVER_EXIT",
}
TOOL_NAMES = {0: "UNKNOWN", 1: "FINGER", 2: "STYLUS", 3: "MOUSE", 4: "ERASER"}
PEN_TOOLS = (2, 4)
A_DOWN, A_UP, A_CANCEL, A_POINTER_DOWN, A_POINTER_UP = 0, 1, 3, 5, 6
A_HOVER_MOVE, A_HOVER_ENTER, A_HOVER_EXIT = 7, 9, 10
HOVER_ACTIONS = (A_HOVER_MOVE, A_HOVER_ENTER, A_HOVER_EXIT)

# M 코드(RecFormat.MK_*)
MARK_NAMES = {
    1: "route", 2: "seg_start", 3: "join", 4: "alive", 5: "cut", 6: "save", 7: "drop", 8: "cancel",
    9: "send", 10: "ack", 11: "pen_lost", 12: "open_cleared", 20: "step",
}
MK_CUT, MK_SAVE, MK_DROP, MK_CANCEL, MK_STEP = 5, 6, 7, 8, 20

_LINE_RE = re.compile(r"^[A-Z](,-?[0-9]{1,12}){0,40}$")
DEFAULT_GAP_MS = 150
DEFAULT_WIN_MS = 200


class RecError(ValueError):
    """녹화 글이 약속한 모양이 아닐 때."""


# ── 자료 모양 ──────────────────────────────────────────────────────────────


@dataclass
class Sample:
    """P 줄 하나(포인터 표본). 좌표 · 필압은 되돌린 실수, 나머지는 읽은 정수(거리 · 기울기는 1000 으로 나눈 실수)."""

    seq: int
    hi: int
    t: int
    pid: int
    tool: int
    x: float
    y: float
    p: float
    size: float
    dist: float
    tilt: float
    raw: tuple[int, int] | None


@dataclass
class Event:
    """E 줄 하나와 그 아래 P 줄들."""

    seq: int
    layer: int
    recv: int
    et: int
    dt: int
    action: int
    aidx: int
    pc: int
    hist: int
    flags: int
    source: int
    dev: int
    btn: int
    cls: int
    samples: list[Sample] = field(default_factory=list)
    order: int = 0  # 줄 목록 안 자리(차례 나누기 · 끼워 찍기에 쓴다)

    @property
    def action_name(self) -> str:
        return ACTION_NAMES.get(self.action, f"ACTION_{self.action}")

    def current(self) -> list[Sample]:
        """이 사건의 현재 표본(hi == hist) — 포인터 순서."""
        return [s for s in self.samples if s.hi == self.hist]

    def pointer_at(self, index: int) -> Sample | None:
        cur = self.current()
        return cur[index] if 0 <= index < len(cur) else None

    def pen_sample(self) -> Sample | None:
        """DOWN · UP 계열이면 aidx 가 가리키는 포인터, 아니면 펜 포인터 가운데 첫 것. 펜이 없으면 None."""
        if self.action in (A_DOWN, A_UP, A_POINTER_DOWN, A_POINTER_UP, A_CANCEL):
            s = self.pointer_at(self.aidx)
            if s is not None and s.tool in PEN_TOOLS:
                return s
            return None
        for s in self.current():
            if s.tool in PEN_TOOLS:
                return s
        return None


@dataclass
class Mark:
    t: int
    evseq: int
    code: int
    a: int
    b: int
    order: int = 0

    @property
    def name(self) -> str:
        return MARK_NAMES.get(self.code, f"code{self.code}")


@dataclass
class Recording:
    header: dict[str, int]
    events: list[Event]
    marks: list[Mark]
    items: list[Event | Mark]  # 파일에 적힌 순서 그대로(사건 · 판단 섞임)
    line_count: int = 0

    @property
    def start_epoch_s(self) -> int:
        return self.header.get("start_epoch_s", 0)


# ── 풀기(순수 함수) ────────────────────────────────────────────────────────


def float_from_bits(bits: int) -> float:
    """Kotlin ``Float.floatToRawIntBits`` 로 담은 정수를 실수로 되돌린다(부호 있는 · 없는 32비트 모두)."""
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


def _ints(cols: list[str], line_no: int, line: str) -> list[int]:
    try:
        return [int(c) for c in cols]
    except ValueError as exc:
        raise RecError(f"{line_no}째 줄 숫자 아님: {line[:80]}") from exc


def parse_recording(text: str, strict: bool = True) -> Recording:
    """녹화 글(조각을 이은 것) 전체를 읽는다.

    strict 이면 줄 모양(``^[A-Z](,-?[0-9]{1,12}){0,40}$``)과 칸 수를 어기면 :class:`RecError`.
    strict 가 아니면 어긋난 줄을 건너뛴다.
    """
    header: dict[str, int] = {}
    events: list[Event] = []
    marks: list[Mark] = []
    items: list[Event | Mark] = []
    by_seq: dict[int, Event] = {}
    n = 0
    for line_no, line in enumerate(text.split("\n"), start=1):
        if not line:
            continue
        n += 1
        try:
            if not _LINE_RE.match(line):
                raise RecError(f"{line_no}째 줄 모양이 약속과 다름: {line[:80]}")
            kind, *cols = line.split(",")
            vals = _ints(cols, line_no, line)
            if kind == "H":
                if len(vals) != 6:
                    raise RecError(f"{line_no}째 H 줄 칸 수 {len(vals)} (6 이어야 함)")
                header = dict(zip(("version", "app_version", "start_epoch_s", "screen_w", "screen_h", "density_milli"), vals))
            elif kind == "E":
                if len(vals) != len(E_NAMES):
                    raise RecError(f"{line_no}째 E 줄 칸 수 {len(vals)} ({len(E_NAMES)} 이어야 함)")
                ev = Event(*vals, order=len(items))
                events.append(ev)
                items.append(ev)
                by_seq[ev.seq] = ev
            elif kind == "P":
                if len(vals) != len(P_NAMES):
                    raise RecError(f"{line_no}째 P 줄 칸 수 {len(vals)} ({len(P_NAMES)} 이어야 함)")
                v = dict(zip(P_NAMES, vals))
                owner = by_seq.get(v["seq"])
                if owner is None:
                    raise RecError(f"{line_no}째 P 줄의 사건 번호 {v['seq']} 가 앞에 없음")
                raw = None if v["rawx"] == RAW_NONE or v["rawy"] == RAW_NONE else (v["rawx"], v["rawy"])
                owner.samples.append(
                    Sample(
                        seq=v["seq"], hi=v["hi"], t=v["t"], pid=v["pid"], tool=v["tool"],
                        x=float_from_bits(v["x"]), y=float_from_bits(v["y"]), p=float_from_bits(v["p"]),
                        size=v["size"] / 1000.0, dist=v["dist"] / 1000.0, tilt=v["tilt"] / 1000.0, raw=raw,
                    )
                )
            elif kind == "M":
                if len(vals) != len(M_NAMES):
                    raise RecError(f"{line_no}째 M 줄 칸 수 {len(vals)} ({len(M_NAMES)} 이어야 함)")
                mk = Mark(*vals, order=len(items))
                marks.append(mk)
                items.append(mk)
            else:
                raise RecError(f"{line_no}째 줄 종류 {kind!r} 를 모름")
        except RecError:
            if strict:
                raise
    return Recording(header=header, events=events, marks=marks, items=items, line_count=n)


_SEQ_RE = re.compile(r"^(\d+)\.csv\.gz$")


def chunk_files(folder: Path) -> list[Path]:
    """폴더 안 ``<번호>.csv.gz`` 를 번호 순으로. 번호가 0 부터 빠짐없이 이어지지 않으면 :class:`RecError`."""
    found: list[tuple[int, Path]] = []
    for path in folder.iterdir():
        m = _SEQ_RE.match(path.name)
        if m:
            found.append((int(m.group(1)), path))
    found.sort()
    if not found:
        raise RecError(f"{folder} 에 조각(<번호>.csv.gz)이 없음")
    seqs = [s for s, _ in found]
    if seqs != list(range(len(seqs))):
        raise RecError(f"{folder} 조각 번호가 0 부터 이어지지 않음: {seqs}")
    return [p for _, p in found]


def concat_chunks(blobs: list[bytes]) -> str:
    """조각(gzip 바이트)을 번호 순으로 받아 풀어 이은 글."""
    return "".join(gzip.decompress(b).decode("ascii") for b in blobs)


def find_sessions(root: Path) -> dict[str, Path]:
    """root 가 조각 폴더이면 {root.name: root}, 아니면 조각이 든 하위 폴더 전부(이름 = ``<계정>-<sid>``)."""
    if not root.is_dir():
        raise RecError(f"{root} 폴더가 없음")
    if any(_SEQ_RE.match(p.name) for p in root.iterdir() if p.is_file()):
        return {root.name: root}
    out: dict[str, Path] = {}
    for p in sorted(root.rglob("*.csv.gz")):
        if _SEQ_RE.match(p.name):
            out.setdefault(str(p.parent.relative_to(root)).replace("\\", "/"), p.parent)
    return out


def load_session(root: Path, sid: str | None = None) -> Recording:
    sessions = find_sessions(root)
    if sid:
        sessions = {k: v for k, v in sessions.items() if sid in k}
    if not sessions:
        raise RecError(f"{root} 에서 녹화를 못 찾음" + (f" (sid={sid})" if sid else ""))
    if len(sessions) > 1:
        raise RecError("녹화가 여럿이다. --sid 로 하나를 고르라: " + ", ".join(sessions))
    folder = next(iter(sessions.values()))
    blobs = [p.read_bytes() for p in chunk_files(folder)]
    return parse_recording(concat_chunks(blobs))


# ── 시간 줄 ────────────────────────────────────────────────────────────────


def _fmt_sample(ev: Event, s: Sample) -> str:
    tag = "T" if ev.layer == 0 else "G"
    hist = "h" if s.hi < ev.hist else " "
    tool = TOOL_NAMES.get(s.tool, str(s.tool))
    return (
        f"{s.t:>8}  {tag}{hist} {ev.action_name:<12} id={s.pid} {tool:<6}"
        f" x={s.x:9.2f} y={s.y:9.2f} p={s.p:6.4f} dist={s.dist:6.3f} tilt={s.tilt:6.3f}"
        f"  ev={ev.seq}" + (f" flags=0x{ev.flags:x}" if ev.flags else "")
    )


def _fmt_mark(m: Mark) -> str:
    return f"{m.t:>8}  M  {m.name:<12} a={m.a} b={m.b}  (evseq={m.evseq})"


def timeline_lines(rec: Recording, t_from: int | None = None, t_to: int | None = None) -> list[str]:
    """파일에 적힌 차례대로 표본 · 판단을 한 줄씩. t_from · t_to(ms, 상대)는 양 끝 포함."""
    out: list[str] = []

    def keep(t: int) -> bool:
        return (t_from is None or t >= t_from) and (t_to is None or t <= t_to)

    for item in rec.items:
        if isinstance(item, Mark):
            if keep(item.t):
                out.append(_fmt_mark(item))
        else:
            for s in item.samples:
                if keep(s.t):
                    out.append(_fmt_sample(item, s))
    return out


# ── 끊긴 순간 ──────────────────────────────────────────────────────────────


@dataclass
class Gap:
    """펜 UP 과 그 뒤 펜 DOWN 사이."""

    up: Event
    down: Event
    up_sample: Sample
    down_sample: Sample
    gap_ms: int
    jump_px: float
    hover: list[Sample]  # UP 과 DOWN 사이의 뜬 표본(시간 순)


def _pen_events(rec: Recording, actions: tuple[int, ...]) -> list[Event]:
    return [e for e in rec.events if e.layer == 0 and e.action in actions and e.pen_sample() is not None]


def find_gaps(rec: Recording, max_gap_ms: int = DEFAULT_GAP_MS) -> list[Gap]:
    """펜 UP 바로 다음 펜 DOWN 이 max_gap_ms 안에 온 쌍을 전부 찾는다(사이에 다른 펜 UP 이 끼면 안 쌈)."""
    ups = _pen_events(rec, (A_UP, A_POINTER_UP))
    downs = _pen_events(rec, (A_DOWN, A_POINTER_DOWN))
    hovers = [
        (s, e) for e in rec.events if e.layer == 1 and e.action in HOVER_ACTIONS for s in e.samples
        if s.tool in PEN_TOOLS
    ]
    gaps: list[Gap] = []
    for up in ups:
        us = up.pen_sample()
        nxt = [d for d in downs if d.order > up.order]
        if not nxt or us is None:
            continue
        down = nxt[0]
        ds = down.pen_sample()
        assert ds is not None
        gap = down.et - up.et
        if gap < 0 or gap > max_gap_ms:
            continue
        between = sorted((s for s, _e in hovers if up.et <= s.t <= down.et), key=lambda s: s.t)
        gaps.append(
            Gap(up=up, down=down, up_sample=us, down_sample=ds, gap_ms=gap,
                jump_px=_dist(us, ds), hover=between)
        )
    return gaps


def _dist(a: Sample, b: Sample) -> float:
    return ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5


def describe_gap(g: Gap) -> list[str]:
    """한 틈의 요약: 틈 길이 · UP 에서 DOWN 까지 거리 · 뜬 표본이 획을 이어 가는지 · 거리 축 범위."""
    lines = [
        f"UP ev={g.up.seq} t={g.up.et} ({g.up_sample.x:.1f},{g.up_sample.y:.1f}) p={g.up_sample.p:.4f}  ->  "
        f"DOWN ev={g.down.seq} t={g.down.et} ({g.down_sample.x:.1f},{g.down_sample.y:.1f}) p={g.down_sample.p:.4f}",
        f"틈 {g.gap_ms}ms · UP→DOWN 직선 {g.jump_px:.1f}px · 사이 뜬 표본 {len(g.hover)}개",
    ]
    if g.hover:
        first, last = g.hover[0], g.hover[-1]
        dists = [s.dist for s in g.hover]
        steps = [_dist(a, b) for a, b in zip(g.hover, g.hover[1:])]
        lines.append(
            f"뜬 표본: UP→첫 표본 {_dist(g.up_sample, first):.1f}px({first.t - g.up.et}ms 뒤) · "
            f"마지막 표본→DOWN {_dist(last, g.down_sample):.1f}px({g.down.et - last.t}ms 전) · "
            f"표본 사이 최대 걸음 {max(steps) if steps else 0.0:.1f}px · 거리 축 {min(dists):.3f}~{max(dists):.3f}"
        )
    else:
        lines.append("뜬 표본 없음(UP~DOWN 사이 HOVER 가 안 옴)")
    return lines


def gap_report(rec: Recording, win_ms: int = DEFAULT_WIN_MS, max_gap_ms: int = DEFAULT_GAP_MS) -> list[str]:
    out: list[str] = []
    gaps = find_gaps(rec, max_gap_ms)
    out.append(f"## 펜 UP → DOWN {max_gap_ms}ms 이내: {len(gaps)}번")
    for i, g in enumerate(gaps, 1):
        out.append(f"\n### 틈 {i}/{len(gaps)}")
        out += describe_gap(g)
        out.append(f"-- 창 {g.up.et - win_ms} ~ {g.down.et + win_ms} --")
        out += timeline_lines(rec, g.up.et - win_ms, g.down.et + win_ms)
    cuts = [m for m in rec.marks if m.code == MK_CUT]
    out.append(f"\n## 앱이 펜을 댄 채 끊은 자리(M cut): {len(cuts)}번")
    for i, m in enumerate(cuts, 1):
        out.append(f"\n### 끊김 {i}/{len(cuts)}  t={m.t} 앞 조각 표본 {m.a} · 새 표본 필압 {m.b / 1000:.3f}")
        out.append(f"-- 창 {m.t - win_ms} ~ {m.t + win_ms} --")
        out += timeline_lines(rec, m.t - win_ms, m.t + win_ms)
    return out


# ── 차례별 획 수 ───────────────────────────────────────────────────────────


@dataclass
class StepCount:
    step: int  # 0 = 첫 [다음] 표시 전
    pen_down: int = 0
    pen_up: int = 0
    cancel: int = 0
    save: int = 0
    drop: int = 0
    cut: int = 0


def count_steps(rec: Recording) -> list[StepCount]:
    """M step 표시(n = 그 차례가 시작됨)로 파일 순서를 나눠 차례마다 센다.

    pen_down · pen_up · cancel 은 기기가 보낸 펜 사건(층 0), save · drop · cut 은 앱이 낸 판단(M).
    사람이 센 획 수와 pen_down 이 같으면 기기 쪽 끊김이 없는 것이고, 다르면 틈이 있다.
    """
    steps: dict[int, StepCount] = {}
    cur = 0
    for item in rec.items:
        if isinstance(item, Mark):
            if item.code == MK_STEP:
                cur = item.a
            c = steps.setdefault(cur, StepCount(cur))
            if item.code == MK_SAVE:
                c.save += 1
            elif item.code == MK_DROP:
                c.drop += 1
            elif item.code == MK_CUT:
                c.cut += 1
            continue
        c = steps.setdefault(cur, StepCount(cur))
        if item.layer != 0 or item.pen_sample() is None:
            continue
        if item.action in (A_DOWN, A_POINTER_DOWN):
            c.pen_down += 1
        elif item.action in (A_UP, A_POINTER_UP):
            c.pen_up += 1
        elif item.action == A_CANCEL:
            c.cancel += 1
    return [steps[k] for k in sorted(steps)]


def steps_report(rec: Recording, truth: list[int] | None = None) -> list[str]:
    counts = count_steps(rec)
    out = ["차례  펜내림  펜뗌  취소  저장  버림  끊음  정답  판정"]
    for c in counts:
        want = truth[c.step - 1] if truth and 1 <= c.step <= len(truth) else None
        verdict = "" if want is None else ("맞음" if c.pen_down == want and c.save == want else "다름")
        out.append(
            f"{c.step:>4}  {c.pen_down:>6}  {c.pen_up:>4}  {c.cancel:>4}  {c.save:>4}  {c.drop:>4}  {c.cut:>4}"
            f"  {'' if want is None else want:>4}  {verdict}"
        )
    return out


# ── 요약 ───────────────────────────────────────────────────────────────────


def summary_lines(rec: Recording) -> list[str]:
    h = rec.header
    times = [s.t for e in rec.events for s in e.samples]
    span = f"{min(times)} ~ {max(times)}ms" if times else "표본 없음"
    kinds: dict[str, int] = {}
    for m in rec.marks:
        kinds[m.name] = kinds.get(m.name, 0) + 1
    return [
        f"줄 {rec.line_count} · 사건 {len(rec.events)} · 표본 {sum(len(e.samples) for e in rec.events)} · 판단 {len(rec.marks)}",
        f"앱 versionCode {h.get('app_version')} · 화면 {h.get('screen_w')}x{h.get('screen_h')} · 시작 epoch {h.get('start_epoch_s')}s",
        f"시간 범위 {span}",
        "판단 줄: " + (", ".join(f"{k} {v}" for k, v in sorted(kinds.items())) or "없음"),
    ]


# ── R2 내려받기 ────────────────────────────────────────────────────────────


def r2_client_from_env(env: dict[str, str] | None = None):
    """서버(foms/services/storage.py)와 같은 이름의 환경변수로 R2 클라이언트와 버킷 이름을 만든다."""
    env = os.environ if env is None else env
    endpoint = env.get("R2_ENDPOINT")
    account = env.get("R2_ACCOUNT_ID")
    if not endpoint and account:
        endpoint = f"https://{account}.r2.cloudflarestorage.com"
    key, secret, bucket = env.get("R2_ACCESS_KEY_ID"), env.get("R2_SECRET_ACCESS_KEY"), env.get("R2_BUCKET_NAME")
    missing = [
        name for name, v in (
            ("R2_ENDPOINT 또는 R2_ACCOUNT_ID", endpoint), ("R2_ACCESS_KEY_ID", key),
            ("R2_SECRET_ACCESS_KEY", secret), ("R2_BUCKET_NAME", bucket),
        ) if not v
    ]
    if missing:
        raise RecError("R2 환경변수가 비었다: " + ", ".join(missing))
    import boto3  # 늦게 불러온다(읽기 명령은 boto3 가 없어도 돈다)

    client = boto3.client(
        "s3", endpoint_url=endpoint, aws_access_key_id=key, aws_secret_access_key=secret, region_name="auto"
    )
    return client, bucket


def plan_downloads(keys: list[str], date: str, sid: str | None) -> list[tuple[str, str]]:
    """R2 키 목록에서 받을 것만 골라 (키, 내려받을 상대 경로 ``<계정>-<sid>/<번호>.csv.gz``) 로."""
    pat = re.compile(rf"^diag/pen-rec/{re.escape(date)}/([0-9]+-[a-z0-9]{{12}})/([0-9]{{3}}\.csv\.gz)$")
    out: list[tuple[str, str]] = []
    for key in keys:
        m = pat.match(key)
        if not m:
            continue
        if sid and not m.group(1).endswith("-" + sid):
            continue
        out.append((key, f"{m.group(1)}/{m.group(2)}"))
    return sorted(out, key=lambda kv: kv[1])


def cmd_fetch(args: argparse.Namespace) -> int:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.date):
        print("--date 는 YYYY-MM-DD", file=sys.stderr)
        return 2
    client, bucket = r2_client_from_env()
    prefix = f"diag/pen-rec/{args.date}/"
    keys: list[str] = []
    for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix):
        keys += [o["Key"] for o in page.get("Contents", [])]
    plan = plan_downloads(keys, args.date, args.sid)
    if not plan:
        print(f"{prefix} 아래에 받을 조각이 없다" + (f" (sid={args.sid})" if args.sid else ""))
        return 1
    out = Path(args.out)
    for key, rel in plan:
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(client.get_object(Bucket=bucket, Key=key)["Body"].read())
        print(f"받음 {rel}")
    print(f"조각 {len(plan)}개를 {out} 에 저장")
    return 0


# ── 명령줄 ─────────────────────────────────────────────────────────────────


def _load(args: argparse.Namespace) -> Recording:
    return load_session(Path(args.dir), getattr(args, "sid", None))


def cmd_load(args: argparse.Namespace) -> int:
    print("\n".join(summary_lines(_load(args))))
    return 0


def cmd_timeline(args: argparse.Namespace) -> int:
    print("\n".join(timeline_lines(_load(args), args.t_from, args.t_to)))
    return 0


def cmd_gaps(args: argparse.Namespace) -> int:
    print("\n".join(gap_report(_load(args), args.win, args.max_gap)))
    return 0


def cmd_steps(args: argparse.Namespace) -> int:
    truth = [int(x) for x in args.truth.split(",")] if args.truth else None
    print("\n".join(steps_report(_load(args), truth)))
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="펜 녹화 읽기 도구(설계서 2026-12-20-tablet-pen-raw-recording)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("fetch", help="R2 에서 그날 조각을 내려받는다")
    f.add_argument("--date", required=True, help="KST 날짜 YYYY-MM-DD")
    f.add_argument("--sid", help="녹화 번호 12자(없으면 그날 전부)")
    f.add_argument("--out", required=True)
    f.set_defaults(func=cmd_fetch)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("dir", help="조각 폴더(또는 그 위 폴더)")
        p.add_argument("--sid", help="폴더 안에 녹화가 여럿일 때 고르는 글자")

    ld = sub.add_parser("load", help="조각을 이어 풀고 요약")
    common(ld)
    ld.set_defaults(func=cmd_load)

    tl = sub.add_parser("timeline", help="표본 · 판단을 시간 줄로")
    common(tl)
    tl.add_argument("--from", dest="t_from", type=int, help="상대 ms 부터")
    tl.add_argument("--to", dest="t_to", type=int, help="상대 ms 까지")
    tl.set_defaults(func=cmd_timeline)

    gp = sub.add_parser("gaps", help="펜 UP→DOWN 짧은 틈과 앱 끊김 주변")
    common(gp)
    gp.add_argument("--win", type=int, default=DEFAULT_WIN_MS, help="앞뒤로 보는 ms(기본 200)")
    gp.add_argument("--max-gap", type=int, default=DEFAULT_GAP_MS, help="UP 뒤 DOWN 까지 ms 상한(기본 150)")
    gp.set_defaults(func=cmd_gaps)

    st = sub.add_parser("steps", help="[다음] 표시로 나눠 차례마다 획 수")
    common(st)
    st.add_argument("--truth", help="정답 획 수를 차례 순으로(예 10,10)")
    st.set_defaults(func=cmd_steps)
    return ap


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except RecError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
