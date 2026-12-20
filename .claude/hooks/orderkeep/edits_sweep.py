"""대화 기록에서 뒤 명령이 끝났다는 알림을 줍는 길(`bg_sweep`). `edits_bash.py` 가 500줄을 넘지 않게 나눈 쪽이다.

일꾼(서브에이전트)이 돌린 뒤 명령의 끝 알림은 프롬프트(UserPromptSubmit)로 오지 않아 `bg_settle` 이
불리지 않는다. 그래서 `bash_pre` 가 부를 때마다 대화 기록을 이어 읽어 알림을 줍는다.
알림 하나를 앞 기록과 맞추는 본문(`settle_notified`)도 여기 둔다 — 프롬프트 길의 `bg_settle` 도 이것을 탄다.
"""

from __future__ import annotations

import inspect
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Callable

from . import edits as core
from . import edits_bash

ol = core.ol


# ---------------------------------------------------------------- 대화 기록에서 끝난 알림 줍기

#: 훅 한 번에 대화 기록을 읽는 최대 바이트. 넘는 나머지는 다음 번에 이어 읽는다.
SWEEP_MAX_BYTES = 2 * 1024 * 1024
#: 한 줄이 한 번 읽을 양보다 길 때, 그 줄 머리에서 알림을 찾아볼 길이.
_HEAD_BYTES = 8192
#: 쥔 훅이 맞추다 죽으면 `.claim` 만 남는다. 이보다 오래된 `.claim` 은 제 이름으로 되돌려 다시 맞춘다.
STALE_CLAIM_SECONDS = 5 * 60
_HEADER_ID_RE = re.compile(r"<tool-use-id>\s*([^<\s]+)\s*</tool-use-id>")
#: 너무 긴 줄의 머리(JSON 글 그대로)에서 알림 첫머리를 찾는 꼴. 따옴표가 한 겹이라 결과 글 속에 인용된 것은 안 걸린다.
_RAW_HEAD_RE = re.compile(r'"(?:content|prompt|text)":\s*"<task-notification>(?:\\n)?(?:<task-id>[^<"]*</task-id>(?:\\n)?)?'
                          r'<tool-use-id>([^<"\\]+)</tool-use-id>')


def _header_ids(text: Any) -> list[str]:
    """`<task-notification>` 으로 시작하는 글의 머리(`<result>` 앞)에서만 `<tool-use-id>` 를 꺼낸다.

    결과 글 안에 다른 알림이 인용돼 있어도 엉뚱한 명령을 끝난 것으로 치지 않으려고 머리만 본다.
    """
    if not isinstance(text, str) or not text.lstrip().startswith("<task-notification"):
        return []
    return _HEADER_ID_RE.findall(text.split("<result>", 1)[0])


def _line_ids(row: Any) -> list[str]:
    """대화 기록 한 줄에서 끝난 알림의 `tool_use_id` 들. 세 모양만 본다.

    - `queue-operation` 의 `enqueue`(본 창이 일하는 중에 들어온 알림) — `content`
    - `type: user` 글 — `message.content` 가 글이거나 `text` 조각 목록
    - `attachment.type: queued_command`(일꾼에게 간 알림) — `prompt`
    """
    if not isinstance(row, dict):
        return []
    kind = row.get("type")
    if kind == "queue-operation":
        return _header_ids(row.get("content")) if row.get("operation") == "enqueue" else []
    if kind == "user":
        content = (row.get("message") or {}).get("content") if isinstance(row.get("message"), dict) else None
        if isinstance(content, list):
            return [t for part in content if isinstance(part, dict) and part.get("type") == "text"
                    for t in _header_ids(part.get("text"))]
        return _header_ids(content)
    att = row.get("attachment")
    if isinstance(att, dict) and att.get("type") == "queued_command":
        return _header_ids(att.get("prompt"))
    return []


def _read_new(transcript: Path, state: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
    """지난번 읽은 곳부터 줄 단위로 읽어 알림 `tool_use_id` 를 모은다. 새 읽은 곳을 함께 낸다."""
    size = transcript.stat().st_size
    pos = state.get("pos") if isinstance(state.get("pos"), int) else 0
    skip = bool(state.get("skip"))
    if pos > size or state.get("path") != str(transcript):  # 파일이 줄었거나 다른 기록이면 처음부터
        pos, skip = 0, False
    ids: list[str] = []
    with transcript.open("rb") as fh:
        fh.seek(pos)
        chunk = fh.read(SWEEP_MAX_BYTES)
    end = chunk.rfind(b"\n")
    if end < 0:
        if len(chunk) < SWEEP_MAX_BYTES:
            return ids, {"path": str(transcript), "pos": pos, "skip": skip}  # 아직 다 안 적힌 줄 — 다음에
        # 한 번 읽을 양보다 긴 줄: 머리에서만 알림을 찾고 줄 끝까지 건너뛴다
        if not skip:
            ids += _RAW_HEAD_RE.findall(chunk[:_HEAD_BYTES].decode("utf-8", "replace"))
        return ids, {"path": str(transcript), "pos": pos + len(chunk), "skip": True}
    lines = chunk[:end].split(b"\n")
    if skip:  # 지난번에 건너뛰던 긴 줄의 꼬리
        lines = lines[1:]
    for raw in lines:
        if b"task-notification" not in raw:
            continue
        try:
            ids += _line_ids(json.loads(raw.decode("utf-8", "replace")))
        except ValueError:
            continue
    return ids, {"path": str(transcript), "pos": pos + end + 1, "skip": False}


# ---------------------------------------------------------------- 알림 하나 맞추기

def _settle_payload(sid: str, tid: str, rec: dict[str, Any]) -> dict[str, Any]:
    """알림 글에는 없는 명령 글 · cwd 를 앞 기록에서 꺼내 `bash_post` 입력처럼 꾸민다."""
    payload: dict[str, Any] = {"session_id": sid, "tool_use_id": tid, "hook_event_name": "PostToolUse",
                               "tool_name": "Bash", "tool_input": {"command": str(rec.get("command") or "")}}
    if isinstance(rec.get("cwd"), str):
        payload["cwd"] = rec["cwd"]
    return payload


def _run_commits(commits: Callable[..., list[dict] | None] | None,
                 payload: dict[str, Any] | None) -> list[dict] | None:
    """`commits` 가 입력을 받는 꼴이면 꾸민 입력을 넘기고, 아니면 옛 방식대로 그냥 부른다."""
    if commits is None:
        return None
    if payload is not None:
        try:
            inspect.signature(commits).bind(payload)
        except TypeError:
            pass
        else:
            return commits(payload)
    return commits()


def settle_notified(tool_use_id: str, session: str | None = None,
                    commits: Callable[..., list[dict] | None] | None = None,
                    status_cache: dict[tuple, list[str]] | None = None,
                    need_record: bool = False) -> list[dict[str, Any]] | None:
    """끝난 알림 하나: 앞 기록을 쥐고(`claim_pre`) 적어 둔 명령 글 · cwd 로 `commits` 를 부른 뒤 견주고 지운다.

    앞 기록이 없으면(큰 일 카드 창이 아니었거나 이미 정리됐으면) `commits` 만 부르고 장부는 건드리지 않는다.
    `need_record` 면 앞 기록을 못 쥐었을 때 `commits` 도 부르지 않는다(줍기 길 — 남이 쥔 알림은 남 몫이다).
    쥔 기록을 맞추는 중에 깨지면 기록을 제 이름으로 되돌려 다음 줍기가 다시 맞추게 하고 예외를 올린다.
    돌려주는 값: 맞춘 줄 목록, 못 쥐었으면 None.
    """
    sid = session or ol.session_id()
    if not sid or not tool_use_id or not core.active():
        return None
    src = edits_bash.pre_path(sid, tool_use_id)
    claimed = edits_bash.claim_pre(sid, tool_use_id)
    if claimed is None and need_record:
        return None
    rec = edits_bash._load_json(claimed) if claimed else None
    try:
        synced = _run_commits(commits, _settle_payload(sid, tool_use_id, rec) if isinstance(rec, dict) else None)
        if synced and not core.current_card(sid):
            root = synced[0].get("root")
            core.ensure_card(sid, Path(root) if root else None)
        rows = edits_bash.settle(sid, tool_use_id, rec, final=True, status_cache=status_cache) \
            if isinstance(rec, dict) else []
    except BaseException:
        if claimed is not None:
            try:
                if isinstance(rec, dict):  # 이미 적은 shell 줄을 기록에 남겨, 다시 맞출 때 겹쳐 적지 않게
                    core.dump_json(claimed, rec)
                os.replace(claimed, src)
            except OSError:
                pass  # 못 되돌리면 하루 치우기가 `.claim` 을 지운다
        raise
    if claimed is None:
        return None
    try:
        claimed.unlink()
    except OSError:
        pass
    return rows


def _waiting_claim(sid: str, tid: str) -> bool:
    """앞 기록이 `.claim` 으로만 있나. 오래된 `.claim` 은 쥔 훅이 죽은 것으로 보고 제 이름으로 되돌린다.

    `True` 면 아직 누가 쥐고 맞추는 중이니 이번엔 건너뛰고 `pending` 에 남긴다.
    """
    src = edits_bash.pre_path(sid, tid)
    claim = src.with_suffix(".claim")
    try:
        age = time.time() - claim.stat().st_mtime
    except OSError:
        return False
    if age < STALE_CLAIM_SECONDS:
        return True
    try:
        os.replace(claim, src)
    except OSError:
        return claim.exists()
    return False


def _touches_git(sid: str, tid: str) -> bool:
    """앞 기록의 명령 글에 `git` 이 들었나. 커밋 옮기기(`order_hook._sync`)가 붙는 조건과 같다."""
    rec = edits_bash._load_json(edits_bash.pre_path(sid, tid))
    return isinstance(rec, dict) and "git" in str(rec.get("command") or "").lower()


# ---------------------------------------------------------------- 줍기

def bg_sweep(sid: str, transcript_path: str,
             commits: Callable[..., list[dict] | None] | None = None, *,
             defer_git: bool = False, status_cache: dict[tuple, list[str]] | None = None) -> list[str]:
    """대화 기록에서 끝난 알림을 주워 남겨 둔 앞 기록을 마저 맞춘다. 맞춘 `tool_use_id` 를 낸다.

    일꾼이 돌린 뒤 명령(`run_in_background` 이거나 오래 돌아 저절로 뒤로 넘어간 것)이 끝났다는 알림은
    프롬프트(UserPromptSubmit)로 오지 않고 대화 기록에 `queue-operation` · `queued_command` 줄로만 남는다.
    읽은 곳은 창 폴더 `sweep.json` 에 두고 다음 번에 이어 읽는다. 앞 기록이 없는 알림은 건드리지 않는다.

    - `defer_git`(Bash 앞 훅): 커밋 옮기기 없이 맞추면 그 명령이 만든 커밋이 창 커밋 원장에서 빠진다.
      그래서 명령 글에 git 이 든 기록은 맞추지 않고 `pending` 에 남겨 턴 끝 · 판정 끝 줍기(커밋 옮기기를
      넘긴다)에 맡긴다. 그 줄은 이미 읽은 곳 앞이라 `pending` 이 없으면 다시 못 줍는다.
    - 알림마다 따로 잡는다. 하나가 깨져도(잠금 시간 초과 등) 나머지는 맞추고, 깨진 것은 앞 기록이
      되돌려져 있으니 `pending` 에 남겨 다음 줍기가 다시 맞춘다. 읽은 곳은 다 맞춘 뒤에 저장한다.
    실패는 삼키고 고장 기록에 남긴다.
    """
    done: list[str] = []
    if status_cache is None:  # 턴 끝 · 판정 끝 줍기도 한 번 줍는 안에서는 같은 저장소 git status 를 한 번만
        status_cache = {}
    try:
        if not sid or not transcript_path or not core.active():
            return done
        transcript = Path(transcript_path)
        if not transcript.is_file():
            return done
        state_path = core.session_dir(sid) / "sweep.json"
        state = edits_bash._load_json(state_path)
        state = state if isinstance(state, dict) else {}
        ids, new_state = _read_new(transcript, state)
        pending = [x for x in (state.get("pending") or []) if isinstance(x, str)]
        keep: list[str] = []
        for tid in dict.fromkeys([*pending, *ids]):
            if _waiting_claim(sid, tid):
                keep.append(tid)
                continue
            if not edits_bash.pre_path(sid, tid).is_file():
                continue
            if defer_git and _touches_git(sid, tid):
                keep.append(tid)
                continue
            try:
                if settle_notified(tid, sid, commits, status_cache, need_record=True) is not None:
                    done.append(tid)
            except Exception as exc:  # noqa: BLE001 — 한 건이 깨져도 나머지는 맞춘다
                _log(sid, exc)
            src = edits_bash.pre_path(sid, tid)
            if src.is_file() or src.with_suffix(".claim").is_file():
                keep.append(tid)
        new_state["pending"] = keep
        if new_state != state:  # 바뀐 게 없으면 Bash 마다 다시 쓰지 않는다
            core.dump_json(state_path, new_state)
    except Exception as exc:  # noqa: BLE001 — 줍기가 깨져도 Bash 는 그대로 돈다
        _log(sid, exc)
    return done


def _log(sid: str, exc: BaseException) -> None:
    try:
        ol.log_error(core.DEVICE, f"bg_sweep {type(exc).__name__}: {exc}"[:300], sid)
    except Exception:  # noqa: BLE001
        pass
