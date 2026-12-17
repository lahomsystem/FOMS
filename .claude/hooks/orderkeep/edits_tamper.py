"""셸 되감기 구멍 둘 막기(설계서 [A3] 장부 감시, 12-14 Fable 최종 검토 · 사장님 「둘 다 막기」).

`edits_bash.py` 가 500줄을 넘지 않게 나눈 쪽이다.

1. 못 적은 `tamper` 를 남겨 둔다. 한 명령으로 카드 장부와 `_log/gate_log.jsonl` 을 함께 자르면 두 곳 모두 깨져
   `tamper` 를 적을 데가 없다. 그러면 창 폴더의 `tamper_pending.json` 에 남기고, 다음 훅이 장부를 견주기 전에
   먼저 다시 적는다(`flush`). 카드를 읽는 쪽(`task_card_state_load.pending_tampers`)도 남은 대기분을 gate 쪽
   `tamper` 줄처럼 센다 — 다음 명령에서 셸이 끝 표시(`_heads/`)를 맞춰 장부가 온전해 보여도, 대기분이 적히거나
   남아 있는 한 "셸이 장부를 건드림" 항목은 열린 채다. 다 적어도 파일은 지우지 않고 빈 목록(`[]`)으로 둔다 —
   그래야 명령 앞에 있던 파일이 뒤에 없으면 셸이 지운 것이다(`edits_bash._findings`).
2. 창의 `card` 파일이 비면 카드를 잃은 것으로 본다. 앞 기록의 카드가 아직 열려 있고 이 창이 붙어 있는데 `card`
   파일이 그 카드를 가리키지 않으면(비었든, 다른 카드든) `tamper` 를 적고 `card` 파일을 그 카드로 되돌려 감시를
   잇는다. 정상으로 닫거나(`closed`) 다른 카드로 옮기면(`moved`) 카드 상태가 바뀌므로 걸리지 않는다. 다른 창이
   명령 도중에 닫았다가 다시 열었으면(닫을 때 이 창 `card` 파일도 비운다) 그 `closed` 줄로 알아보고 걸지 않는다.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from typing import Any

from . import edits as core
from .edits import sha256

ol = core.ol
tcsl = core.tcsl

_ERRORS = (ol.LedgerError, OSError, TimeoutError)


def pending_path(sid: str):
    return core.session_dir(sid) / tcsl.PENDING_NAME


def _load(sid: str, card: str | None = None) -> list[dict[str, Any]]:
    """대기분. 파일이 깨졌으면 그 일 자체를 tamper 한 줄로 낸다 — 이 창의 열린 카드, 없으면 앞 기록의 카드(`card`) 몫.

    둘 다 없으면 어느 카드에도 세어지지 않으므로 고장 줄로 남기고 파일을 빈 목록으로 되돌린다(훅마다 같은 말을 되풀이하지 않게).
    """
    try:
        rows = json.loads(pending_path(sid).read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            raise ValueError("목록이 아님")
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        owner = core.current_card(sid) or card
        if owner:
            return [{"card": owner, "file": f"_sessions/{sid}/{tcsl.PENDING_NAME}",
                     "why": "아직 장부에 못 옮긴 tamper 기록이 깨졌습니다", "t": ol.now_kst()}]
        _say(sid, "아직 장부에 못 옮긴 tamper 기록이 깨졌는데, 이 창에 묶인 카드가 없어 어느 카드에도 적지 못했습니다")
        try:
            core.dump_json(pending_path(sid), [])
        except OSError as err:
            _say(sid, f"깨진 tamper 기록을 비우지 못함: {err}")
        return []
    return [r for r in rows if isinstance(r, dict)]


def _save(sid: str, rows: list[dict[str, Any]]) -> None:
    """대기분을 적는다. 비어도 지우지 않고 `[]` 로 둔다 — 없어진 파일은 셸이 지운 것으로 본다."""
    core.dump_json(pending_path(sid), rows)


def _say(sid: str, msg: str) -> None:
    try:
        ol.log_error(core.DEVICE, msg[:300], sid)
    except _ERRORS as err:  # 고장 줄도 못 적으면 오류 출력에라도 알린다
        print(f"orderkeep.edits_tamper: {msg} / {err}", file=sys.stderr)


def _write(sid: str, row: dict[str, Any]) -> dict[str, Any]:
    """카드 장부에, 안 되면 `gate_log` 에 `tamper` 한 줄. 둘 다 안 되면 예외."""
    card, file, why = row.get("card"), str(row.get("file") or ""), str(row.get("why") or "")
    try:
        if not card:
            raise ol.LedgerError("카드 없음")
        return ol.append(ol.tasks_root() / str(card) / "events.jsonl", "tamper", core.BY, file=file, why=why)
    except _ERRORS:
        return ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "tamper", core.BY,
                         session=sid, card=card, file=file, why=why)


def record(sid: str, card: str | None, file: str, why: str) -> dict[str, Any] | None:
    """`tamper` 한 줄을 적는다. 어디에도 못 적으면 창 폴더에 "아직 장부에 못 옮긴 기록"으로 남기고 None."""
    row = {"card": card, "file": file, "why": why}
    try:
        return _write(sid, row)
    except _ERRORS as exc:
        try:
            _save(sid, _load(sid, card) + [{**row, "t": ol.now_kst(), "err": f"{type(exc).__name__}: {exc}"[:200]}])
        except OSError as err:
            _say(sid, f"tamper 를 적지도 남기지도 못함({file}): {err}")
        return None


def pending_count(sid: str) -> int:
    """대기 파일의 줄 수(앞 기록 `pending_n`). 파일이 없으면 -1, 못 읽으면 -2 — 둘 다 견주지 않는다."""
    try:
        rows = json.loads(pending_path(sid).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return -1
    except (OSError, ValueError):
        return -2
    return len(rows) if isinstance(rows, list) else -2


def pending_sig(sid: str) -> str:
    """대기 파일 내용의 지문(앞 기록 `pending_sig`). 없거나 못 읽으면 빈 글자 — 견주지 않는다."""
    try:
        return sha256(pending_path(sid).read_bytes()).hexdigest()
    except OSError:
        return ""


def _shrunk(sid: str, card: str | None, rec: Any) -> list[dict[str, Any]]:
    """앞 기록 뒤 대기 파일의 줄이 줄었거나(셸이 `[]` 로 덮는 등) 줄 수는 그대로인데 내용이 바뀌었으면(`card` 칸만
    바꿔 줄을 버리게 하는 등) `tamper` 한 줄. 이 창의 훅만 그 파일을 고치고, 훅은 고칠 때마다 앞 기록의 줄 수 · 지문을
    새로 적으므로(`flush`) 그 사이엔 안 바뀐다. 없어진 파일은 `edits_bash._findings`, 깨진 파일은 `_load` 몫이고,
    뒤로 보낸 명령(`bg`)은 그 사이 다른 훅이 고치므로 보지 않는다."""
    if not isinstance(rec, dict) or rec.get("bg"):
        return []
    before, now = rec.get("pending_n"), pending_count(sid)
    if now < 0:
        return []
    if isinstance(before, int) and now < before:
        why = "아직 장부에 못 옮긴 tamper 기록이 줄었습니다"
    elif rec.get("pending_sig") and pending_sig(sid) not in ("", rec["pending_sig"]):
        why = "아직 장부에 못 옮긴 tamper 기록이 바뀌었습니다"
    else:
        return []
    row = record(sid, card, f"_sessions/{sid}/{tcsl.PENDING_NAME}", why)
    return [row] if row else []


def flush(sid: str, card: str | None = None, rec: Any = None) -> list[dict[str, Any]]:
    """남은 대기분을 장부를 견주기 전에 먼저 다시 적는다. 적은 것만 빼고 나머지는 남긴다. `card` 는 앞 기록의 카드.

    앞 기록(`rec`)을 주면 먼저 대기 줄이 줄거나 바뀌었는지 보고(`_shrunk`), 끝에 지금 줄 수 · 지문으로 고쳐 둔다 — 같은 앞 기록으로
    다시 불러도(`watch_ledgers`) 방금 덜어 낸 줄을 셸 탓으로 보지 않게.
    """
    done = _shrunk(sid, card, rec)
    rows = _load(sid, card)
    left: list[dict[str, Any]] = []
    for row in rows:
        try:
            done.append(_write(sid, row))
        except _ERRORS:
            left.append(row)
    if done:
        try:
            _save(sid, left)
        except OSError as err:  # 다음 훅이 같은 줄을 또 적을 수 있다 — 겹쳐 적히는 쪽이 지우는 쪽보다 낫다
            _say(sid, f"장부에 옮긴 tamper 기록을 창 폴더에서 덜어 내지 못함: {err}")
    if isinstance(rec, dict):
        rec["pending_n"], rec["pending_sig"] = pending_count(sid), pending_sig(sid)
    return done


def _card_rows(events: Any) -> list[dict[str, Any]]:
    return ol.read(events)


def _closed_since(rows: list[dict[str, Any]], rec: dict[str, Any], sid: str) -> bool:
    """앞 기록을 남긴 뒤(같은 초 포함) 이 카드에 `closed` 줄이 적혔나 — 다른 창이 닫았다가 다시 연 경우.

    그 뒤 이 창이 다시 열었으면(`reopened` 의 `session`, `edits.ensure_card`) 봐주지 않는다 — 한 명령 안에서 닫고,
    다음 고치기가 다시 연 카드를 셸이 놓게 하는 길이다.
    """
    start = rec.get("t")
    if not isinstance(start, (int, float)):
        return False
    closed = False
    for r in rows:
        if r.get("k") == "reopened" and r.get("session") == sid:
            closed = False
        elif r.get("k") == "closed":
            try:
                closed = closed or datetime.fromisoformat(str(r.get("t"))).timestamp() >= int(start)
            except ValueError:
                continue
    return closed


def card_dropped(sid: str, rec: Any) -> str | None:
    """앞 기록의 카드가 아직 열려 있고 이 창이 붙어 있는데 `card` 파일이 그 카드를 가리키지 않으면 그 카드 이름."""
    card = rec.get("card") if isinstance(rec, dict) else None
    if not card:
        return None
    try:
        named = core.card_file(sid).read_text(encoding="utf-8").strip()
    except OSError:
        named = ""
    events = ol.tasks_root() / str(card) / "events.jsonl"
    if named == card or not events.is_file():  # 장부째 없어진 것은 `_card_lost` · `_findings` 몫이다
        return None
    try:
        rows = _card_rows(events)
    except (ol.LedgerError, ValueError):
        return str(card)  # 깨진 카드는 닫거나 옮길 수 없다 — card 파일만 바뀐 것이다
    except (OSError, TimeoutError) as exc:  # 잠금 시간 넘김 등은 셸 탓이 아니다 — 고장 줄만 남긴다
        _say(sid, f"card 파일을 견주려다 카드 장부를 읽지 못함({card}): {type(exc).__name__}: {exc}")
        return None
    status, ranges = tcsl.ranges_from_events(rows)
    if status != "open" or sid not in ranges or _closed_since(rows, rec, sid):
        return None
    return str(card)


def watch_card_file(sid: str, rec: Any) -> list[dict[str, Any]]:
    """`card` 파일이 열린 카드를 놓쳤으면 `tamper` 를 적고 그 카드로 되돌린다(다른 열린 카드를 가리켜도 되돌린다, [A3])."""
    card = card_dropped(sid, rec)
    if not card:
        return []
    row = record(sid, card, f"_sessions/{sid}/card", "카드가 열려 있는데 창의 card 파일이 그 카드를 가리키지 않습니다")
    try:
        core._write_card_file(sid, card)
    except OSError as err:
        _say(sid, f"card 파일을 되돌리지 못함({card}): {err}")
    return [row] if row else []
