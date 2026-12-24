"""카드가 기대는 장부를 읽어 범위 안의 줄만 모은다(설계서 §3.2 범위 · §3.3 장부 지키기).

`task_card_state.py` 가 500줄을 넘지 않게 나눈 쪽이다. 공개 함수는 `task_card_state` 에서 부른다.
장부 파일만 읽는다 — git 도 다른 장치도 부르지 않는다.

`events.jsonl` 의 범위 칸 모양(U2b 가 이 모양으로 적는다):
- `attached.starts` = {"owner": n, "edits": n, "state": n} — 그 창 장부 셋의 시작 줄 번호(그 줄부터 센다).
- `closed.ends` = {"<창 번호>": {"owner": n, "edits": n, "state": n}, ...} — 끝 줄 번호(그 줄까지 센다).
  창이 하나뿐이면 {"owner": n, "edits": n, "state": n} 로 바로 적어도 붙은 창 모두에 쓴다.
- `reopened` 는 닫음을 지우고 범위를 그대로 잇는다. `moved` 가 있으면 그 카드의 줄은 옮겨 간 카드가 센다.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import order_ledger as ol
from sha_builtin import sha256

FILES = ("owner", "edits", "state")
COUNTED_EDITS = ("edit", "shell-commit")  # 센 줄. `shell` 은 약한 줄(§3.2)
SCREEN_PREFIXES = ("templates/", "static/")


class CardData:
    """카드 하나를 읽은 결과. 범위 밖 줄은 이미 빠져 있다.

    `dataclass` 를 쓰지 않는다 — `dataclasses` 가 `inspect` · `ast` · `dis` 를 끌고 와 훅마다 약 10ms 가 들었다
    (2026-12-17 훅 빠르게). 칸 · 기본값 · 같음 비교 · 출력 모양은 예전 `@dataclass` 와 같다.
    """

    _FIELDS = ("name", "repo_root", "window", "status", "events", "sessions", "owner", "edits", "state",
                 "problems", "gate_tampers")

    def __init__(self, name: str, repo_root: Path, window: int, status: str = "open",  # open · closed · moved · missing
                 events: list[dict[str, Any]] | None = None, sessions: list[str] | None = None,
                 owner: list[dict[str, Any]] | None = None, edits: list[dict[str, Any]] | None = None,
                 state: list[dict[str, Any]] | None = None, problems: dict[str, list[str]] | None = None,
                 gate_tampers: list[dict[str, Any]] | None = None) -> None:
        self.name, self.repo_root, self.window, self.status = name, repo_root, window, status
        self.events = [] if events is None else events
        self.sessions = [] if sessions is None else sessions
        self.owner = [] if owner is None else owner
        self.edits = [] if edits is None else edits
        self.state = [] if state is None else state
        self.problems = {} if problems is None else problems
        self.gate_tampers = [] if gate_tampers is None else gate_tampers  # `_log/gate_log.jsonl` 로 간 · 창 폴더에 남은 이 카드의 tamper 줄

    def _fields(self) -> tuple[Any, ...]:
        return tuple(getattr(self, k) for k in self._FIELDS)

    def __eq__(self, other: object) -> bool:
        if other.__class__ is not self.__class__:
            return NotImplemented  # dataclass 와 같이 — mock.ANY 같은 상대 쪽 비교에 맡긴다
        return self._fields() == other._fields()  # type: ignore[attr-defined]

    __hash__ = None  # type: ignore[assignment]  # @dataclass(eq=True) 와 같이 해시하지 않는다

    def __repr__(self) -> str:
        return "CardData(" + ", ".join(f"{k}={getattr(self, k)!r}" for k in self._FIELDS) + ")"

    def replace(self, **changes: Any) -> CardData:
        """칸 몇 개만 바꾼 새 값(`dataclasses.replace` 와 같다 — 없는 칸 이름은 TypeError)."""
        unknown = set(changes) - set(self._FIELDS)
        if unknown:
            raise TypeError(f"CardData 에 없는 칸: {sorted(unknown)}")
        return CardData(**{k: changes.get(k, getattr(self, k)) for k in self._FIELDS})

    @property
    def card_dir(self) -> Path:
        return ol.tasks_root() / self.name


def sha256_file(path: Path) -> str | None:
    """파일 바이트의 sha256(없으면 None)."""
    try:
        return sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def same_text_sha(path: Path, sha: Any) -> bool:
    """파일이 그 지문과 같은가 — 그대로, LF 로 맞춘 것, CRLF 로 맞춘 것 가운데 하나면 같다고 본다.

    git 이 줄바꿈만 바꿔 놓은 작업 폴더에서 시안이 "바뀜" 으로 잘못 나오던 것을 막는다(2026-12-22 승인 ②).
    """
    try:
        raw = path.read_bytes()
    except OSError:
        return False
    lf = raw.replace(b"\r\n", b"\n")
    return any(sha256(b).hexdigest() == sha for b in (raw, lf, lf.replace(b"\n", b"\r\n")))


def _safe_read(path: Path, problems: dict[str, list[str]]) -> list[dict[str, Any]]:
    """장부 파일을 읽고 깨진 곳은 `problems` 에 모은다. 없는 파일은 잠금 폴더도 만들지 않는다."""
    if not path.is_file() and not ol.head_path(path).is_file():
        return []
    rows, probs = ol.read_checked(path)
    if probs:
        rel = Path(path).relative_to(ol.tasks_root()).as_posix()
        problems[rel] = probs
    return rows


GATE_UNREAD = "9999"  # 파일 시각도 못 잴 때 자리 줄의 시각 — 어느 판정 · 승인 줄보다 늦어 항목을 연 채로 둔다
_GATE_CACHE: dict[str, tuple[tuple[int, int], tuple[list[dict[str, Any]], bool, bytes | None]]] = {}  # 경로 → (크기 · 고친 시각, (tamper 줄, 깨짐, 깨졌을 때 날 바이트))
_ROW_T = re.compile(rb'"t":"([^"]{1,40})"')
_ISO_T = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+09:00")  # `ol.now_kst()` 가 적는 꼴


def _intact_fast(path: Path, raw: bytes) -> bool:
    """잠금 없이 싸게 본 온전함 — 줄마다 머리(`{"n":i,"p":"앞 줄 지문",`)를 잇고, 끝 표시(`.head`)가 끝 줄과 맞는가.

    `tamper` 글자가 없는 기록도 이걸로 본다 — 그 글자 한 바이트만 바꾸고 고친 시각을 그대로 두면 지름길이 흔적을
    놓친다. 거짓이면 잠금을 잡고 제대로 읽는다(`ol.read_checked`, 뒤처진 끝 표시는 거기서 따라잡는다)."""
    try:
        raw.decode("utf-8")  # 깨진 글자면 제대로 읽는 쪽이 고장으로 다룬다
        lines = [x for x in raw.split(b"\n") if x]
        hp = ol.head_path(path)
        # 줄이 없어도 끝 표시가 남았으면 읽어 견준다 — 기록을 비우고 끝 표시만 두면 '끝이 어긋남'이다(12-14 검토).
        head = json.loads(hp.read_text(encoding="utf-8")) if lines or hp.is_file() else {"n": 0, "h": "0"}
    except (OSError, ValueError):
        return False
    prev, sha = b"0", sha256  # `ol.fingerprint` 와 같은 값(줄 글자의 sha256 앞 16자)을 바이트로 바로 잰다
    for i, line in enumerate(lines, 1):
        if not line.startswith(b'{"n":%d,"p":"%s",' % (i, prev)):
            return False
        prev = sha(line).hexdigest()[:16].encode()
    return isinstance(head, dict) and "to_n" not in head and head.get("n") == len(lines) and head.get("h") == prev.decode()


def _gate_rows_cached(path: Path) -> tuple[list[dict[str, Any]], bool, bytes | None]:
    """(gate_log 의 `tamper` 줄 전부(모든 카드), 그 기록이 깨졌나, 깨졌으면 날 바이트). 파일 크기 · 고친 시각이
    그대로면 다시 읽지 않는다. 파일이 없어도 끝 표시가 남았으면 제대로 읽는다(통째로 지운 것을 깨짐으로 잡는다).

    크기 · 시각은 읽기 전에 재므로, 그 사이 줄이 붙으면 다음 부름에서 값이 달라 다시 읽는다(덜 읽는 쪽으로는 틀리지 않는다).
    """
    if not path.is_file():
        rows, probs = ol.read_checked(path) if ol.head_path(path).is_file() else ([], [])
        return [r for r in rows if r.get("k") == "tamper"], bool(probs), b""
    st = path.stat()
    key = (st.st_size, st.st_mtime_ns)
    hit = _GATE_CACHE.get(str(path))
    if hit and hit[0] == key:
        return hit[1]
    raw = path.read_bytes()
    got: tuple[list[dict[str, Any]], bool, bytes | None] = ([], False, None)
    if b'"tamper"' in raw or not _intact_fast(path, raw):
        rows, probs = ol.read_checked(path)
        got = ([r for r in rows if r.get("k") == "tamper"], bool(probs), raw if probs else None)
    _GATE_CACHE[str(path)] = (key, got)
    return got


def _mtime_kst(path: Path) -> str:
    """파일을 마지막으로 고친 시각(KST, 초 단위). 못 재면 `GATE_UNREAD`.

    자리 줄의 시각으로 쓴다 — 사람이 확인한 뒤 받은 답(`seen`)이 이보다 늦으면 승인으로 닫히고, 그 뒤 파일이 또
    바뀌면 시각이 늦어져 다시 열린다. 늘 `GATE_UNREAD` 를 쓰면 한 번 깨진 기록 때문에 영영 닫을 수 없다.
    """
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, ol.KST).isoformat(timespec="seconds")
    except (OSError, ValueError, OverflowError):
        return GATE_UNREAD


def _time_ok(t: str, now: str) -> bool:
    """훅이 적는 꼴(`ol.now_kst()`)이고 지금보다 앞인 시각인가."""
    return bool(_ISO_T.fullmatch(t)) and t <= now


def _latest(path: Path, marks: list[str]) -> tuple[str, bool]:
    """(기록 파일 · 끝 표시를 고친 때와 줄 시각 가운데 쓸 수 있는 것의 가장 늦은 값, 쓸 수 없는 줄 시각이 있었나)."""
    now = ol.now_kst()  # 훅이 줄에 적는 시계와 같은 것(시험이 바꿔 끼우는 시계)
    good = [m for m in marks if _time_ok(m, now)]
    times = [_mtime_kst(path), _mtime_kst(ol.head_path(path))] + good
    return max((x for x in times if x != GATE_UNREAD), default=GATE_UNREAD), len(good) < len(marks)


def _gate_spot(name: str, why: str, path: Path, since: str, raw: bytes | None) -> list[dict[str, Any]]:
    """항목을 연 채로 두는 자리 줄. 시각은 기록 파일 · 끝 표시를 고친 때와 줄에 적힌 시각 가운데 가장 늦은 것이다.

    그 시각이 카드를 연 때(`since`)보다 앞이고 날 바이트에 이 카드 이름도 없으면 내지 않는다 — 깨진 기록에는 줄이
    더 붙지 않으니(`append_planned`), 연 뒤에 생긴 줄도 쓴 흔적도 없으면 연 전에 깨진 것이다. 깨진 기록 하나로 새
    카드마다 큰 일이 되지 않게 하면서, 셸이 이 카드 줄을 크기 그대로 바꾸고 파일 시각만 돌려 둔 것은 잡는다.

    줄에 적힌 시각은 날짜 꼴(`_ISO_T`)이고 지금보다 앞일 때만 자리 줄의 시각으로 쓴다 — `"zzzz…"` 나 앞날 시각을 그대로
    쓰면 어떤 승인 답보다 늦어 영영 닫을 수 없다(12-14 검토). 그런 값은 손댄 흔적이니 버리지 않고 '연 뒤에 생긴 줄'로
    쳐서 자리 줄은 낸다 — 버리면 셸이 이 카드 줄의 시각을 같은 길이의 엉터리로 바꾸고 파일 시각을 돌려 숨길 수 있다."""
    t, odd = _latest(path, [m.decode("utf-8", "replace") for m in _ROW_T.findall(raw or b"")])
    if t < since and not odd and f'"{name}"'.encode("utf-8") not in (raw or b""):
        return []
    return [{"k": "tamper", "card": name, "t": t, "file": "_log/gate_log.jsonl", "unread": True, "why": why}]


def gate_tampers(name: str, since: str = "") -> list[dict[str, Any]]:
    """카드 장부가 깨져 `_log/gate_log.jsonl` 로 간 이 카드의 `tamper` 줄(`edits_bash.watch_ledgers`).

    셸이 장부를 두 번에 나눠 되감으면(줄 자르기 → 끝 표시 맞추기) 카드 장부에는 아무것도 남지 않고 이 줄만 남는다.
    카드를 읽을 때마다 부르므로 파일이 그대로면 한 번 읽은 줄을 다시 쓴다(`_gate_rows_cached`). 이 기록이 깨졌으면
    읽힌 줄에 자리 줄 하나(`unread`, 시각은 파일을 고친 때)를 더한다 — 사슬이 앞에서 어긋나면 그 뒤 줄은 안 읽혀
    이 카드 줄이 거기 있었는지 모르기 때문이다(판정 쪽 `judge_tamper` 도 이때 합격을 적지 않는다). 못 읽으면(잠금
    시간 넘김 · 깨진 글자 등) 고장 줄을 남기고 같은 자리 줄을 낸다 — 빈 목록을 내면 닫힌 것처럼 보인다.
    `since` 는 카드를 연 시각이다 — 연 전에 깨진 채인 기록에는 자리 줄을 내지 않는다(`_gate_spot`).
    """
    path = ol.tasks_root() / "_log" / "gate_log.jsonl"
    try:
        rows, broken, raw = _gate_rows_cached(path)
    except (ol.LedgerError, OSError, TimeoutError, ValueError) as exc:  # ValueError — 깨진 UTF-8(`UnicodeDecodeError`)
        try:
            ol.log_error("task_card_state", f"gate_log 의 tamper 줄을 읽지 못함({name}): {type(exc).__name__}: {exc}"[:300])
        except (ol.LedgerError, OSError, TimeoutError) as err:  # 고장 줄도 못 적으면 오류 출력에라도 알린다
            print(f"task_card_state: gate_log 를 못 읽었고 고장 줄도 못 적음({name}): {err}", file=sys.stderr)
        try:
            raw = path.read_bytes() if path.is_file() else b""
        except OSError:
            raw = None
        return _gate_spot(name, "gate_log 를 읽지 못했습니다", path, since, raw)
    mine = [r for r in rows if r.get("card") == name]
    now = ol.now_kst()  # 훅이 줄에 적는 시계와 같은 것(시험이 바꿔 끼우는 시계)
    if any(not _time_ok(str(r.get("t") or ""), now) for r in mine):
        # 읽힌 줄의 시각이 엉터리 · 앞날이어도 자리 줄과 같은 까닭으로 그 값을 쓰지 않는다(승인으로 닫을 수 있게).
        fix = _latest(path, [str(r.get("t") or "") for r in rows])[0]
        mine = [r if _time_ok(str(r.get("t") or ""), now) else {**r, "t": fix, "bad_t": r.get("t")} for r in mine]
    return mine + _gate_spot(name, "gate_log 가 깨져 뒤쪽 줄을 읽지 못했을 수 있습니다", path, since, raw) if broken else mine


def _session_dir(sid: str) -> Path:
    return ol.tasks_root() / "_sessions" / sid


PENDING_NAME = "tamper_pending.json"  # 창 폴더에 남긴, 아직 못 적은 tamper(`.claude/hooks/orderkeep/edits_tamper.py`)


def pending_tampers(name: str, sessions: list[str]) -> list[dict[str, Any]]:
    """붙은 창 폴더에 남은 이 카드의 못 적은 `tamper`(카드 장부와 gate_log 가 함께 깨져 적을 데가 없던 줄).

    다음 훅이 다시 적기 전에 셸이 끝 표시를 맞춰 장부가 온전해 보여도 이 줄로 항목을 연 채 둔다. 아직 장부에 못
    옮긴 기록 파일이 깨졌으면 자리 줄(시각은 그 파일을 고친 때)을 낸다 — 빈 목록이면 닫힌 것처럼 보인다.
    """
    out: list[dict[str, Any]] = []
    for sid in sessions:
        path = _session_dir(sid) / PENDING_NAME
        try:
            rows = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            rows = None
        if not isinstance(rows, list):
            rows = [{"card": name, "t": _mtime_kst(path), "file": f"_sessions/{sid}/{PENDING_NAME}",
                     "why": "아직 장부에 못 옮긴 tamper 기록을 읽지 못했습니다"}]
        out += [{**r, "k": "tamper", "session": sid, "pending": True} for r in rows
                if isinstance(r, dict) and r.get("card") == name]
    return out


def ranges_from_events(events: list[dict[str, Any]]) -> tuple[str, dict[str, dict[str, list]]]:
    """events 줄을 차례로 읽어 (상태, 창마다 {파일: [시작, 끝|None]}) 를 낸다."""
    status = "open"
    ranges: dict[str, dict[str, list]] = {}
    for row in events:
        k = row.get("k")
        if k == "attached":
            sid = str(row.get("session") or "")
            starts = row.get("starts") or {}
            if sid and sid not in ranges:
                ranges[sid] = {f: [int(starts.get(f) or 1), None] for f in FILES}
        elif k == "closed":
            status = "closed"
            ends = row.get("ends") or {}
            flat = set(ends) <= set(FILES)
            for sid, rng in ranges.items():
                end = ends if flat else (ends.get(sid) or {})
                for f in FILES:
                    rng[f][1] = int(end[f]) if f in end else None
        elif k == "reopened":
            status = "open"
            for rng in ranges.values():
                for f in FILES:
                    rng[f][1] = None
        elif k == "moved":
            status = "moved"
    return status, ranges


def _in_range(row: dict[str, Any], rng: list) -> bool:
    start, end = rng
    return row.get("n", 0) >= start and (end is None or row.get("n", 0) <= end)


def load_card(name: str, repo_root: Path | None = None, window: int | None = None) -> CardData:
    """카드와 붙은 창들의 장부를 읽어 범위 안 줄만 담는다. 없는 카드는 `LedgerError`."""
    if window is None:
        window = int(ol.load_gate().get("mockup_window", 3))
    data = CardData(name=name, repo_root=Path(repo_root) if repo_root else ol.main_root(),
                    window=window)
    events_path = data.card_dir / "events.jsonl"
    if not events_path.is_file():
        if ol.head_path(events_path).is_file():
            data.status = "missing"
            data.problems[f"{name}/events.jsonl"] = ["카드 장부가 통째로 없어졌습니다"]
            return data
        raise ol.LedgerError(f"없는 카드입니다: {name}")
    data.events = _safe_read(events_path, data.problems)
    data.status, ranges = ranges_from_events(data.events)
    data.sessions = list(ranges)
    opened = next((str(r.get("t") or "") for r in data.events if r.get("k") == "open"), "")
    data.gate_tampers = gate_tampers(name, opened) + pending_tampers(name, data.sessions)
    for sid, rng in ranges.items():
        for f in FILES:
            rows = _safe_read(_session_dir(sid) / f"{f}.jsonl", data.problems)
            getattr(data, f).extend({**r, "_s": sid} for r in rows if _in_range(r, rng[f]))
    for f in FILES:
        getattr(data, f).sort(key=lambda r: (str(r.get("t", "")), r.get("n", 0)))
    return data


# ---------------------------------------------------------------- 경로 가르기(§3.1-8)

_ABS_RE = re.compile(r"^(?:[A-Za-z]:/|/)")


def rel_path(row: dict[str, Any]) -> str | None:
    """장부 줄의 경로를 저장소 뿌리에서 본 경로로. 저장소 파일이 아니면 None."""
    p = str(row.get("path") or "").replace("\\", "/")
    root = str(row.get("root") or "").replace("\\", "/").rstrip("/")
    if root and p.lower().startswith(root.lower() + "/"):
        p = p[len(root) + 1:]
    elif _ABS_RE.match(p):
        return None
    while p.startswith("./"):
        p = p[2:]
    if not p or p.startswith("../") or p.startswith("docs/harness/runtime/"):
        return None
    return p


def is_screen(rel: str) -> bool:
    """화면 파일 — `templates/` 나 `static/` 아래."""
    return rel.startswith(SCREEN_PREFIXES)


def is_partial(rel: str) -> bool:
    """조각 템플릿 — 경로에 `partials/` 가 들었거나 이름이 `_` 로 시작하는 `.html`."""
    return "partials/" in rel or rel.rsplit("/", 1)[-1].startswith("_")


def is_new_screen_path(rel: str) -> bool:
    """새 화면 파일이 될 수 있는 경로 — 조각이 아닌 `templates/**/*.html`."""
    return rel.startswith("templates/") and rel.endswith(".html") and not is_partial(rel)


def existed(row: dict[str, Any], state: list[dict[str, Any]]) -> bool:
    """고치기 직전에 파일이 있었나. 줄에 없으면 같은 tool_use_id 의 `pre` 줄을 본다."""
    value = row.get("existed")
    if value is None:
        tid = row.get("tool_use_id")
        pre = [s for s in state if s.get("k") == "pre" and tid and s.get("tool_use_id") == tid]
        value = pre[-1].get("existed") if pre else True
    return value is not False


def counted_edits(data: CardData) -> list[tuple[dict[str, Any], str]]:
    """센 줄(Edit · Write · NotebookEdit · shell-commit)과 그 저장소 경로."""
    out = []
    for row in data.edits:
        rel = rel_path(row)
        if row.get("k") in COUNTED_EDITS and rel:
            out.append((row, rel))
    return out


def _root_key(root: str) -> str:
    return root.replace("\\", "/").rstrip("/").lower()


def work_roots(data: Any) -> dict[str, Path]:
    """지문 줄이 있는 경로마다 그 파일을 읽을 작업 폴더(설계서 3-2). `data` 는 `edits` · `repo_root` 만 쓴다.

    커밋 줄(`shell-commit`)의 뿌리는 믿지 않는다 — 훅이 늘 메인 폴더로 적어 왔다. 차례:
    그 경로의 마지막 `edit` 줄 뿌리 → 마지막 `shell` 줄 뿌리 → 카드가 주로 일한 폴더(`edit` · `shell` 줄이
    가장 많은 뿌리) → 그 경로의 커밋 줄 뿌리 → 카드를 읽는 폴더.
    """
    by_kind: dict[str, dict[str, str]] = {}  # 줄 종류 → {경로: 마지막 뿌리}
    seen: dict[str, str] = {}  # 뿌리 열쇠 → 처음 적힌 글자
    busy: dict[str, int] = {}
    for row in data.edits:
        rel, root, kind = rel_path(row), str(row.get("root") or ""), str(row.get("k"))
        if not rel or not root:
            continue
        by_kind.setdefault(kind, {})[rel] = root
        if kind in ("edit", "shell"):
            key = _root_key(root)
            seen.setdefault(key, root)
            busy[key] = busy.get(key, 0) + 1
    main = seen[max(busy, key=busy.__getitem__)] if busy else ""
    out: dict[str, Path] = {}
    for row in data.edits:
        rel = rel_path(row)
        if rel and row.get("sha") and rel not in out:
            pick = by_kind.get("edit", {}).get(rel) or by_kind.get("shell", {}).get(rel) or main \
                or by_kind.get("shell-commit", {}).get(rel) or str(data.repo_root)
            out[rel] = Path(pick)
    return out


def last_shas(data: CardData) -> dict[str, str]:
    """경로마다 고친 파일 장부의 마지막 지문(약한 줄도 본다)."""
    out: dict[str, str] = {}
    for row in data.edits:
        rel = rel_path(row)
        if rel and row.get("sha"):
            out[rel] = str(row["sha"])
    return out
