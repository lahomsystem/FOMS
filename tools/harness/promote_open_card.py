"""운영 올리기 앞에서 열린 큰 카드의 남은 항목을 따진다(설계서 [E3] 운영 올리기 · [A3] sync_commits, §7 U13).

`promote_own_to_production.py` 가 500줄을 넘지 않게 나눈 쪽이다. 공개 함수는 `check()` 하나.

  1. 올릴 커밋을 만든 창마다 `sync_commits` 를 먼저 불러 커밋을 고친 파일 장부로 옮긴다.
  2. 올릴 커밋이 `shell-commit` 줄로 든 열린 카드를 찾는다(이미 닫은 카드의 범위 안 커밋은 걸리지 않는다).
  3. 그 카드에 불합격 판정이 난 항목이 있고 사장님 허락이 없으면 enforce 는 끝 코드 4, log 는 경고와 `would` 한 줄 뒤 0.
     안 봄 · 자동 항목만 남았으면 막지 않고 경고 한 줄만 낸다(12-15 막음 가르기에서 헛막음 8/8 — 사장님 결정).
     총괄이 풀어 준 줄이 있으면 경고 한 줄과 PR 본문 덧붙임만 한다.
  4. 사장님 허락은 셋 가운데 하나다. (가) 이 창에서 마지막 운영 승격(`promoted`) 뒤에 사장님이 직접 쓰시거나
     질문 창에서 고르신 글에 "운영에 올리라" 는 뜻이 있다(`owner_consent`). (나) `--card-force <카드> --pick <번호>` 가
     올리기 표지가 붙은 질문 창의 답이다. (다) `--pick` 이 그 카드에 붙은 창의 "핫픽스" 로 시작하는 사장님 글이고
     올릴 커밋이 모두 그 글보다 뒤에 만들어졌다.
  5. 다른 창의 큰 카드가 같은 파일을 고치는 중이면 경고 한 줄만 낸다(막지 않는다).
  6. 올릴 커밋을 만든 창의 고친 파일 장부가 깨졌으면 "장부가 깨짐" — 그 창 커밋이 카드에 든 것인지 알 수 없다.
     enforce 는 끝 코드 4, log 는 경고와 `would` 한 줄 뒤 0.
  7. 점검 장치가 스스로 고장 나면(예외) 경고 한 줄과 `hook_errors.jsonl` 한 줄을 남기고 올리기는 막지 않는다.
     log 방식은 승인(`--pick`)이 틀려도 막지 않는다. `--shas` 는 점검 전에 전체 해시로 푼다.
"""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Sequence

import order_commits as oc
import order_ledger as ol
import order_ledger_checks as chk
import session_commit_ledger as scl
import task_card_read_summary as summ
import task_card_state as tcs
import task_card_words as words
from task_card_state_items import FAIL
from task_card_state_load import CardData, counted_edits

GATE_DEVICE = "E3"
GATE_RULE = "promote-remaining"
BROKEN_RULE = "promote-ledger-broken"
SYNC_RULE = "promote-sync-failed"
EXIT_CARD_STOP = 4


@dataclass
class Result:
    code: int = 0
    notes: list[str] = field(default_factory=list)  # PR 본문에 덧붙일 줄


def _owner_windows(project_root: str, shas: Sequence[str]) -> set[str]:
    """올릴 커밋을 만든 창 번호들(들여온 것은 뺀다)."""
    out: set[str] = set()
    for root in scl.ledger_roots(project_root):
        ledger = scl.load_ledger(root)
        for sha in shas:
            hit = scl.owner_of(ledger, sha)
            if hit and hit[1] == "shas":
                out.add(hit[0])
    return out


def _sync(project_root: str, windows: set[str]) -> list[tuple[str, str]]:
    """창마다 커밋을 장부로 옮긴다. 올릴 커밋을 만든 창 가운데 옮기지 못한 것을 (창, 까닭) 으로 돌려준다."""
    failed: list[tuple[str, str]] = []
    for sid in sorted(windows | ({ol.session_id()} - {None})):
        try:
            oc.sync_commits(project_root, sid)
        except Exception as exc:  # noqa: BLE001 — 판정은 아래 `_check` 가 방식에 따라 한다
            print(f"경고: 커밋을 장부로 옮기지 못했습니다: {exc}", file=sys.stderr)
            if sid in windows:
                failed.append((sid, f"{type(exc).__name__}: {exc}"[:200]))
    return failed


def _sync_text(failed: list[tuple[str, str]]) -> str:
    return ("커밋을 장부로 옮기지 못함: " + " · ".join(f"창 {sid} ({why})" for sid, why in failed)
            + " — 올릴 커밋이 카드에 든 것인지 알 수 없습니다")


def _on_sync_failed(failed: list[tuple[str, str]], way: str) -> int:
    """옮기지 못한 커밋은 카드 점검을 빠져나간다(틈 G). enforce 면 깨진 장부처럼 멈추고, log 면 기록만 한다."""
    sessions = [sid for sid, _ in failed]
    if way == "enforce":
        _log_gate(rule=SYNC_RULE, did="deny", sessions=sessions)
        print(f"{_sync_text(failed)}. 운영에 올릴 수 없습니다.")
        return EXIT_CARD_STOP
    _warn(f"경고: {_sync_text(failed)}(지금은 기록만 하는 방식이라 막지 않습니다)")
    fresh = []
    for sid in sessions:  # would 줄은 창마다 한 번만(§3.1-4)
        mark = ol.tasks_root() / "_log" / "would" / f"{GATE_DEVICE}-{SYNC_RULE}-{sid}"
        if not mark.exists():
            mark.parent.mkdir(parents=True, exist_ok=True)
            mark.write_text("", encoding="utf-8")
            fresh.append(sid)
    if fresh:
        _log_gate(rule=SYNC_RULE, would="deny", sessions=fresh)
    return 0


def _cards(project_root: str) -> list[CardData]:
    root = ol.tasks_root()
    out: list[CardData] = []
    for d in sorted(root.iterdir()) if root.is_dir() else []:
        if d.name.startswith("_") or not (d / "events.jsonl").is_file():
            continue
        try:
            data = tcs.load_card(d.name, Path(project_root))
        except ol.LedgerError:
            continue
        except Exception as exc:  # noqa: BLE001 — 카드 하나가 못 읽혀도 나머지는 따진다
            _warn(f"경고: 카드 {d.name} 를 읽지 못해 건너뜁니다: {type(exc).__name__}: {exc}")
            continue
        if data.status == "open":
            out.append(data)
    return out


def _holds(data: CardData, shas: Sequence[str]) -> bool:
    return any(r.get("k") == "shell-commit" and scl.sha_in_list(str(r.get("commit", "")), list(shas))
               for r in data.edits)


def _state(data: CardData) -> dict[str, Any]:
    return tcs.card_state(data, data.repo_root, summ.subagents_dirs(data))


def _commit_time(project_root: str, sha: str) -> datetime | None:
    try:
        r = subprocess.run(["git", "log", "-1", "--format=%cI", sha], cwd=project_root, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=30)
        return datetime.fromisoformat(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def _hotfix_ok(project_root: str, data: CardData, shas: Sequence[str], pick: str) -> bool:
    """`--pick` 이 이 카드에 붙은 창의 "핫픽스" 글이고 올릴 커밋이 모두 그 글보다 뒤인가."""
    try:
        row = chk.resolve_pick(pick)
    except ol.LedgerError:
        return False
    if row.get("k") != "prompt" or not str(row.get("text", "")).lstrip().startswith("핫픽스"):
        return False
    if not any(sid.startswith(pick.split(":", 1)[0]) for sid in data.sessions):
        return False
    return _commits_after(project_root, shas, row)


def _commits_after(project_root: str, shas: Sequence[str], row: dict[str, Any]) -> bool:
    """올릴 커밋이 모두 사장님 글 `row` 보다 뒤에 만들어졌나."""
    try:
        said = datetime.fromisoformat(str(row.get("t")))
    except ValueError:
        return False
    times = [_commit_time(project_root, s) for s in shas]
    return all(t is not None and t > said for t in times)


# ---------------------------------------------------------------- 사장님 평소 말을 허락으로 읽기

_URL = re.compile(r"https?://\S+|\S*[/\\]\S*[/\\]\S*|\S*\w\.(?:app|com|net|io|kr|org|dev)\b\S*|\w*_\w+", re.I)
_PIECES = re.compile(r"\.(?!\d)|,(?!\d)|[!?\n;·]|(?<=[가-힣])고\s")
_PROD = re.compile(r"운영|production|프로덕션", re.I)
_ACT = re.compile(r"올리|올려|올림|올린|올릴|승격|반영|배포|푸시|푸쉬|push|머지|merge|promote", re.I)
_TAIL = re.compile(r"운영(?:\s*서버)?\s*(?:에|까지|으로)(?:도|만|는)?\s*(?:\([^)]*\))?\s*$")
_NEG = re.compile(r"지\s*(?:마(?!무)|말)|않|금지|(?:^|\s)안(?=\s|$|올|해|하|돼|되|반영|배포|끝)|빼|보류|나중|멈|취소|말고"
                  r"|했으면|됐으면|했다면|됐다면|했는지|됐는지|했나|됐나|상태|확인|알려|어디까지"  # 상태를 묻는 말은 허락이 아니다
                  r"|\bdon'?t\b|\bnot\b|\bnever\b", re.I)
_STOP = re.compile(r"지\s*(?:마(?!무)|말)|금지|보류|취소|멈")
HOTFIX_WORD = "핫픽스"


def means_promote(text: str) -> bool:
    """사장님 글 하나에 "운영에 올리라" 는 뜻이 있나. 주소 · 파일 경로는 빼고, 쉼표 · 마침표 · "~고" 로 나눈 조각마다
    운영 낱말과 올리기 낱말이 함께 있고 부정(안 · 말 · 금지 · 빼 · 나중 …)이나 이미 한 일을 묻는 꼴이 없어야 한다.
    "이 수정만 지금 운영에 (추천)" 처럼 "운영에" 로 끝나는 답도 허락이다. "핫픽스" 글은 `owner_consent` 가 따로 본다."""
    for piece in _PIECES.split(_URL.sub(" ", str(text or ""))):
        piece = piece.strip()
        if not _PROD.search(piece) or _NEG.search(piece):
            continue
        if _ACT.search(piece) or _TAIL.search(piece):
            return True
    return False


def _says_stop(text: str) -> bool:
    """올리지 말라는 말이 있나. 준비 서버(deploy · 스테이징)만 두고 하신 말은 빼고 본다."""
    return any(_ACT.search(p) and _STOP.search(p) and not re.search(r"deploy|스테이징|개발", p, re.I)
               for p in _PIECES.split(_URL.sub(" ", str(text or ""))))


def owner_consent(sid: str | None,
                  hotfix_ok: Callable[[dict[str, Any]], bool] | None = None) -> dict[str, Any] | None:
    """창 `sid` 에서 마지막 운영 승격(`promoted`) 뒤에 나온 사장님 글 가운데 운영 올리기를 허락한 마지막 줄.

    직접 쓰신 글(`prompt`, 기계 글 제외)과 질문 창에서 고르신 글(`answer` 의 `picked`)만 본다 — 질문 글(`q`)은 총괄이 쓴
    글이라 보지 않는다. "핫픽스" 로 시작하는 글도 허락이다(`hotfix_ok` 를 주면 그것도 맞아야 한다 — 운영 올리기 도구는
    올릴 커밋이 모두 그 글보다 뒤인지 본다). 사장님 장부나 창 장부가 깨졌으면 허락이 없는 것으로 친다.
    """
    if not sid or not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
        return None
    home = ol.tasks_root() / "_sessions" / sid
    if not (home / "owner.jsonl").is_file():
        return None
    rows, problems = ol.read_checked(home / "owner.jsonl")
    if problems:
        return None
    since = ""
    if (home / "state.jsonl").is_file():
        done, broken = ol.read_checked(home / "state.jsonl")
        if broken:
            return None
        since = max((str(r.get("t", "")) for r in done if r.get("k") == "promoted"), default="")
    hit = None
    for row in rows:
        if str(row.get("t", "")) <= since:
            continue
        if row.get("k") == "prompt":
            said = str(row.get("text") or "")
            if ol.is_machine_text(said):
                continue
            if said.lstrip().startswith(HOTFIX_WORD) and (hotfix_ok is None or hotfix_ok(row)):
                hit = row
                continue
        elif row.get("k") == "answer":
            said = str(row.get("picked") or "")
        else:
            continue
        if _says_stop(said):
            hit = None  # 허락 뒤에 "올리지 마세요" 라고 하셨으면 앞의 허락은 못 쓴다
        if means_promote(said):
            hit = row
    return hit


def _consent_pick(sid: str, row: dict[str, Any]) -> str:
    return f"{sid[:8]}:{row.get('n')}"


def _same_row(pick: str, sid: str, row: dict[str, Any]) -> bool:
    head, _, line = pick.strip().partition(":")
    return bool(head) and sid.startswith(head) and line == str(row.get("n"))


def blocking(state: dict[str, Any]) -> dict[str, Any]:
    """막을 까닭이 되는 항목만 남긴 상태 — 불합격 판정이 난 항목. 안 봄 · 다시 확인 · 자동 칸은 막지 않는다."""
    return {**state, "remaining": [it["no"] for it in state["items"] if it.get("status") == FAIL]}


def stop_lines(name: str, state: dict[str, Any]) -> list[str]:
    """막을 때 보여 줄 글(운영 직접 push 붙잡기 훅도 쓴다). `state` 는 `blocking()` 을 거친 것."""
    lines = [f"카드 {name} 에 불합격 판정이 난 항목이 {len(state['remaining'])}개 있어 운영에 올릴 수 없습니다:"]
    lines += summ.remaining_text(state) + summ.released_text(state)
    lines.append("불합격 항목을 고쳐 판정을 다시 받으세요. 그대로 올려야 하면 사장님께 여쭤 보세요 — 사장님이 이 창에서 "
                 "운영에 올리라고 직접 쓰시거나 질문 창에서 고르시면 허락으로 칩니다.")
    return lines


def _warn(text: str) -> None:
    print(text, file=sys.stderr)


def _log_gate(**fields: Any) -> None:
    """`gate_log.jsonl` 에 적는다. 적지 못해도(장부 깨짐 등) 점검 결과는 바뀌지 않는다."""
    rule = fields.pop("rule", GATE_RULE)
    try:
        ol.log_gate(GATE_DEVICE, rule, **fields)
    except Exception as exc:  # noqa: BLE001
        _warn(f"경고: 막은 기록(gate_log)을 적지 못했습니다: {type(exc).__name__}: {exc}")


def _stop(data: CardData, state: dict[str, Any], why: str = "") -> int:
    _log_gate(card=data.name, did="deny", reasons=list(state["reasons"]), remaining=list(state["remaining"]))
    lines = stop_lines(data.name, state)
    if why:
        lines.insert(-1, f"준 승인(`--pick`)으로는 올릴 수 없습니다: {why}")
    print("\n".join(lines))
    return EXIT_CARD_STOP


def _would_once(data: CardData, rule: str = GATE_RULE, **fields: Any) -> None:
    """`would: deny` 한 줄을 카드마다 규칙마다 한 번만 적는다."""
    mark = data.card_dir / "would" / f"{GATE_DEVICE}-{rule}"
    if mark.exists():
        return
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text("", encoding="utf-8")
    _log_gate(rule=rule, card=data.name, would="deny", **fields)


def _broken_ledgers(cards: list[CardData], windows: set[str]) -> list[tuple[CardData, str, list[str]]]:
    """올릴 커밋을 만든 창 가운데 고친 파일 장부(`edits.jsonl`)가 깨진 것 — (카드, 파일 경로, 깨진 곳)."""
    out = []
    for data in cards:
        for sid in sorted(set(data.sessions) & windows):
            rel = f"_sessions/{sid}/edits.jsonl"
            if rel in data.problems:
                out.append((data, str(ol.tasks_root() / rel), data.problems[rel]))
    return out


def _broken_text(path: str, problems: list[str]) -> str:
    return f"장부가 깨짐: {path} ({' · '.join(problems)}) — 이 창이 만든 커밋이 카드에 든 것인지 알 수 없습니다"


def _stop_broken(broken: list[tuple[CardData, str, list[str]]]) -> int:
    for data, path, _ in broken:
        _log_gate(rule=BROKEN_RULE, card=data.name, did="deny", broken=path)
    print("\n".join(f"카드 {d.name}: {_broken_text(p, pr)}. 운영에 올릴 수 없습니다." for d, p, pr in broken))
    return EXIT_CARD_STOP


def _warn_broken(broken: list[tuple[CardData, str, list[str]]]) -> None:
    for data, path, problems in broken:
        _warn(f"경고: 카드 {data.name}: {_broken_text(path, problems)}(지금은 기록만 하는 방식이라 막지 않습니다)")
        _would_once(data, BROKEN_RULE, broken=path)


def _released_note(data: CardData, state: dict[str, Any], res: Result) -> None:
    """남은 항목은 없고 풀어 준 줄만 있을 때: 경고 한 줄 + PR 본문 덧붙임."""
    lines = summ.released_text(state)
    print(f"경고: 카드 {data.name} 에 총괄이 풀어 준 줄 {len(state['released'])}개가 있습니다"
          "(판정 일꾼의 합격이 아직 없음)", file=sys.stderr)
    res.notes += [f"카드 {data.name}"] + lines


def _overlaps(project_root: str, shas: Sequence[str], skip: set[str], windows: set[str]) -> None:
    others = [d for d in _cards(project_root) if d.name not in skip and not (set(d.sessions) & windows)]
    others = [d for d in others if _state(d)["big"]]
    if not others:
        return
    files: set[str] = set()
    for sha in shas:
        shown = oc.git_show(project_root, sha)
        if shown:
            files |= {p for _, p in shown[1]}
    for d in others:
        mine = sorted({rel for _, rel in counted_edits(d)} & files)
        for rel in mine:
            print(f"경고: 카드 {d.name} 이 같은 파일 {rel} 를 고치는 중입니다", file=sys.stderr)


def _approval(project_root: str, data: CardData, state: dict[str, Any], shas: Sequence[str],
              pick: str) -> tuple[bool, str]:
    """`--pick` 이 이 카드를 올려도 된다는 승인인가. 읽다가 깨지면 승인이 아니다."""
    try:
        if _hotfix_ok(project_root, data, shas, pick):
            return True, ""
        ok, why = chk.check_approval(pick, data.name, set(state["remaining"]), "올리기")
        late = words.stale_approval(data, state["remaining"], pick) if ok else ""
        return (False, late) if late else (ok, why)
    except Exception as exc:  # noqa: BLE001
        return False, f"승인을 확인하지 못했습니다: {type(exc).__name__}: {exc}"


def _on_remaining(project_root: str, data: CardData, state: dict[str, Any], shas: Sequence[str], way: str,
                  card_force: str, pick: str) -> int:
    """불합격 항목이 있는 카드 하나를 따진다(`state` 는 `blocking()` 을 거친 것).
    올리지 말아야 하면 4, 아니면 0(log 방식은 늘 0)."""
    why = late = ""
    if card_force == data.name:
        ok, why = _approval(project_root, data, state, shas, pick)
        if ok:
            ol.append(data.card_dir / "events.jsonl", "force", "promote_own_to_production",
                      items=sorted(state["remaining"]), pick=pick)
            return 0
        late = why if why.startswith(words.LATE) else ""
    sid = ol.session_id()
    said = owner_consent(sid, lambda row: _commits_after(project_root, shas, row))
    if said is not None and not (late and _same_row(pick, str(sid), said)):  # 늦었다고 거절한 답을 다시 허락으로 읽지 않는다
        ol.append(data.card_dir / "events.jsonl", "force", "promote_own_to_production",
                  items=sorted(state["remaining"]), pick=_consent_pick(str(sid), said))
        return 0
    if way == "enforce":
        return _stop(data, state, why)
    if why:
        _warn(f"경고: 카드 {data.name} 의 승인이 맞지 않습니다: {why}")
    _warn(f"경고: 카드 {data.name} 에 불합격 항목 {len(state['remaining'])}개인 채 올립니다"
          "(지금은 기록만 하는 방식이라 막지 않습니다)")
    for line in summ.remaining_text(state) + summ.released_text(state):
        _warn(line)
    _would_once(data, reasons=list(state["reasons"]), remaining=list(state["remaining"]))
    return 0


def _full_shas(project_root: str, shas: Sequence[str]) -> list[str]:
    """짧은 해시 · `HEAD` 같은 이름을 전체 해시로 푼다. 못 풀면 준 그대로 둔다."""
    out: list[str] = []
    for s in shas:
        full = ""
        if s and not s.startswith("-"):
            try:
                r = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{s}^{{commit}}"], cwd=project_root,
                                   capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
                full = r.stdout.strip().lower() if r.returncode == 0 else ""
            except (OSError, subprocess.TimeoutExpired):
                full = ""
        out.append(full or s)
    return out


def _check(project_root: str, shas: Sequence[str], card_force: str, pick: str) -> Result:
    res = Result()
    way = ol.mode(GATE_DEVICE)
    if way == "off":
        return res
    windows = _owner_windows(project_root, shas)
    if failed := _sync(project_root, windows):
        res.code = _on_sync_failed(failed, way)
        if res.code:
            return res
    cards = _cards(project_root)
    if broken := _broken_ledgers(cards, windows):
        if way == "enforce":
            res.code = _stop_broken(broken)
            return res
        _warn_broken(broken)
    caught: set[str] = set()
    for data in cards:
        if not _holds(data, shas):
            continue
        caught.add(data.name)
        state = _state(data)
        failed = blocking(state)
        if failed["remaining"]:
            res.code = _on_remaining(project_root, data, failed, shas, way, card_force, pick)
            if res.code:
                return res
            continue
        if state["remaining"]:
            _warn(f"경고: 카드 {data.name} 에 아직 판정을 안 받은 항목 {len(state['remaining'])}개가 있습니다"
                  "(불합격은 없어 막지 않습니다)")
        if state["released"]:
            _released_note(data, state, res)
    _overlaps(project_root, shas, caught, windows)
    return res


def _tool_failed(exc: Exception) -> None:
    """점검 장치가 스스로 고장 났다 — 경고와 고장 기록만 남기고 올리기는 막지 않는다."""
    text = f"{type(exc).__name__}: {exc}"[:300]
    _warn(f"경고: 운영 올리기 앞 카드 점검이 고장 나 건너뜁니다: {text}")
    try:
        ol.log_error(GATE_DEVICE, text)
    except Exception as inner:  # noqa: BLE001
        _warn(f"경고: 점검 고장을 장부에 적지 못했습니다: {type(inner).__name__}: {inner}")


def check(project_root: str, shas: Sequence[str], card_force: str = "", pick: str = "") -> Result:
    """운영 올리기 앞 점검. `code` 가 0 이 아니면 올리지 않는다.

    남은 항목 · 깨진 장부는 판정이라 enforce 에서 멈추지만, 점검 장치 자신의 예외는 어느 방식에서도 멈추지 않는다.
    """
    with ol.root_from(project_root):
        try:
            return _check(project_root, _full_shas(project_root, shas), card_force, pick)
        except Exception as exc:  # noqa: BLE001
            _tool_failed(exc)
            return Result()
