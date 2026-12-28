"""'지시 지키기' 훅이 함께 쓰는 것 — 켬 · 끔, 창 폴더, 기록 적기와 읽기, 예외 삼키기.

말씀은 장부(`_sessions/<창>/owner.jsonl`)에, 판정은 같은 폴더의 `judge.jsonl` 에, 훅이 한 일과 고장은 `_log/keep.log` 에
적는다. 모두 git 밖이다. 훅은 무엇이 잘못돼도 조용히 끝난다. 훅이 죽으면 하던 일이 멈추기 때문이다. 그래서 밖으로 내는
함수는 모두 `quiet` 안에서 일하고, 예외는 `keep.log` 에 한 줄로 남긴다.

켬 · 끔은 환경 변수 `FOMS_ORDER_GATE` 를 먼저 본다. `off` 는 모두 끔, `on` 은 모두 켬(옛 값 `log` · `enforce` 도 켬),
`words,judge` 처럼 적으면 적은 것만 켬. 변수가 없거나 모르는 값이면 `order_gate.json` 을 본다. `mode` 가 `off` 면 모두 끄고,
아니면 `devices` 에 `off` 로 적힌 장치만 끈다. 끄더라도 말씀은 계속 적는다. 그때 안 적은 말씀은 나중에 되살릴 수 없다.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

_HARNESS = Path(__file__).resolve().parents[3] / "tools" / "harness"
if str(_HARNESS) not in sys.path:
    sys.path.insert(0, str(_HARNESS))

import order_ledger as ol  # noqa: E402

DEVICES = ("words", "judge", "merge")  # 말씀 넣기 · 판정 일꾼 · 병합 뒤 글
LOG_NAME = "keep.log"
_SID = re.compile(r"[A-Za-z0-9_-]{1,80}")


def sid_of(payload: Any) -> str:
    """훅 입력의 창 번호. 없거나 폴더 이름으로 쓸 수 없는 글자면 빈 글."""
    sid = payload.get("session_id") if isinstance(payload, dict) else None
    return sid if isinstance(sid, str) and _SID.fullmatch(sid) else ""


def on(device: str) -> bool:
    """그 장치(`DEVICES`)가 켜져 있는가. 방식 파일이 깨졌으면 켠 것으로 본다."""
    env = (os.environ.get("FOMS_ORDER_GATE") or "").strip().lower()
    if env == "off":
        return False
    if env in ("on", *ol.MODES):
        return True
    picked = {name.strip() for name in env.split(",") if name.strip()}
    if picked and picked <= set(DEVICES):
        return device in picked
    try:
        gate = ol.load_gate()
    except Exception:  # noqa: BLE001 - 깨진 방식 파일 때문에 장치가 꺼지지 않게
        return True
    devices = gate.get("devices")
    return gate.get("mode") != "off" and not (isinstance(devices, dict) and devices.get(device) == "off")


def session_dir(sid: str) -> Path:
    """그 창의 폴더(`_sessions/<창>`)."""
    return ol.tasks_root() / "_sessions" / sid


def log_file() -> Path:
    """훅이 한 일과 고장을 적는 파일. 모든 창이 함께 쓴다."""
    return ol.tasks_root() / "_log" / LOG_NAME


def clean(value: Any) -> str:
    """글이 아니면 빈 글. 파일에 적을 수 없는 반쪽 글자는 물음표로 바꾼다."""
    return value.encode("utf-8", "replace").decode("utf-8") if isinstance(value, str) else ""


def short(value: Any, limit: int) -> str:
    """빈칸과 줄바꿈을 빈칸 하나로 줄인 한 줄 글. `limit` 자를 넘으면 뒤를 자르고 … 를 붙인다."""
    text = " ".join(clean(value).split())
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def moment(stamp: Any) -> datetime | None:
    """기록에 적힌 시각을 한국 시간으로. 시간대가 없으면 한국 시간으로 보고, 읽을 수 없으면 None."""
    try:
        at = datetime.fromisoformat(stamp)
        return at.astimezone(ol.KST) if at.tzinfo else at.replace(tzinfo=ol.KST)
    except (TypeError, ValueError, OverflowError):
        return None


def append_line(path: Path, row: dict[str, Any]) -> None:
    """지문 사슬이 없는 기록(`judge.jsonl` · `keep.log`)에 한 줄을 덧붙인다. 앞줄이 쓰다 말았으면 새 줄에서 시작한다."""
    text = json.dumps({"t": ol.now_kst(), **row}, ensure_ascii=False, separators=(",", ":"))
    text = text.encode("utf-8", "replace").decode("utf-8")
    with ol._Lock(path):
        ol._append_lines(path, ["", text] if ol._torn_tail(path) else [text])


def read_lines(path: Path) -> list[dict[str, Any]]:
    """줄마다 JSON 인 파일을 잠그지 않고 읽는다. 깨진 줄은 건너뛰고, 파일이 없으면 빈 목록."""
    data = b""
    for left in range(4, -1, -1):
        try:
            data = path.read_bytes()
            break
        except FileNotFoundError:
            return []
        except PermissionError:  # Windows 에서 다른 훅이 막 바꿔 넣는 틈
            if not left:
                raise
            time.sleep(0.05)
    rows = []
    for raw in data.split(b"\n"):
        try:
            row = json.loads(raw) if raw.strip() else None
        except (ValueError, RecursionError):
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def log(sid: str, event: str, **fields: Any) -> None:
    """`_log/keep.log` 에 한 줄. 못 적어도 예외를 내지 않는다."""
    try:
        with ol.session_scope(sid):
            append_line(log_file(), {"e": event, "s": sid, **fields})
    except Exception:  # noqa: BLE001 - 기록을 못 남긴 것 때문에 훅이 죽지 않게
        pass


@contextmanager
def quiet(sid: str, where: str) -> Iterator[None]:
    """이 안에서 난 예외는 `keep.log` 에 적고 삼킨다. 장부 뿌리도 그 창의 것으로 잡는다."""
    try:
        with ol.session_scope(sid):
            yield
    except Exception as exc:  # noqa: BLE001 - 훅은 조용히 끝난다
        log(sid, "error", where=where, why=f"{type(exc).__name__}: {exc}"[:300])
