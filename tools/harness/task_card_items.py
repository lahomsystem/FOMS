"""작업 카드 명령 — 시안 칸 · 목표 · 항목 · 승인을 적는 쪽(설계서 [A] 명령 표 · [H8], §7 U2b).

cover · uncover · no-mockup · small · goal · add-check · research add · wording add · already · allow · short.
부르는 쪽은 `task_card.py` 다. 바탕 도구는 `task_card_base` 에 있다.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import order_ledger as ol
import task_card_base as b
import task_card_state_load as tcsl
from task_card_state_items import build_items
from task_card_state_reasons import mockup_by_file

VIEWPORTS = ("pc", "tablet", "tablet-portrait", "phone")
KINDS = ("화면", "동작", "돈", "글", "목표", "기타")


def _find_mockup(path: str) -> tuple[str, Path]:
    p = Path(path)
    cands = [p] if p.is_absolute() else [b._repo_root() / p, b._work_root() / p]
    for c in cands:
        if c.is_file():
            rel = b._rel(str(c))
            stored = rel if not Path(rel).is_absolute() and (b._repo_root() / rel).is_file() \
                else c.resolve().as_posix()
            return stored, c
    raise b.CmdError(f"시안 파일을 찾지 못했습니다: {path}")


def cmd_cover(a: argparse.Namespace) -> int:
    """시안 칸을 적는다. 시안 파일의 sha256 을 함께 적는다."""
    data = b._need_card(b._need_session())
    m = re.fullmatch(r"(.+):(\d+)(?:-(\d+))?", a.target.strip())
    if not m:
        raise b.CmdError("`<시안>:<줄-줄>` 모양이어야 합니다(예 docs/design/mockups/x.html:398-430)")
    stored, abs_path = _find_mockup(m[1])
    start, end = int(m[2]), int(m[3] or m[2])
    total = len(abs_path.read_text(encoding="utf-8", errors="replace").splitlines())
    if not 1 <= start <= end <= total:
        raise b.CmdError(f"줄 범위가 시안 파일({total}줄) 밖입니다: {start}-{end}")
    row = b._ev(data.name, "cover", "cover", mockup=stored, lines=f"{start}-{end}", state=a.state,
              viewport=a.viewport, data=a.data, sha=tcsl.sha256_file(abs_path), anchor=a.anchor)
    no = next(it["no"] for it in build_items(b._load(data.name)) if it["row"].get("n") == row["n"])
    print(f"시안 칸 #{no} 을 적었습니다({stored} 줄 {row['lines']})")
    return 0


def cmd_uncover(a: argparse.Namespace) -> int:
    """시안 칸을 뺀다. 표지 든 질문 창 답이 있어야 한다."""
    data = b._need_card(b._need_session())
    if b._items_of(data).get(a.item, {}).get("kind") != "cover":
        raise b.CmdError(f"시안 칸 #{a.item} 이 없습니다")
    b._approved(data.name, [a.item], a.pick)
    b._ev(data.name, "uncover", "uncover", item=a.item, pick=a.pick.strip())
    print(f"시안 칸 #{a.item} 을 뺐습니다")
    return 0


def cmd_no_mockup(a: argparse.Namespace) -> int:
    """'시안' 말은 나왔지만 시안 없는 일이라는 총괄의 주장. 시안 파일을 고친 카드는 받지 않는다."""
    data = b._need_card(b._need_session())
    if not a.reason.strip():
        raise b.CmdError("까닭을 적으세요")
    if mockup_by_file(data):
        raise b.CmdError("이 카드에서 시안 파일을 만들거나 고쳤으므로 `no-mockup` 은 받지 않습니다. "
                       "`cover` 로 시안 칸을 적으세요")
    b._ev(data.name, "no-mockup", "no-mockup", reason=a.reason.strip())
    print("시안 없는 일이라고 적었습니다(판정 일꾼이 봅니다)")
    return 0


def cmd_small(a: argparse.Namespace) -> int:
    """시안 없이 만드는 작은 새 화면 파일을 적는다."""
    data = b._need_card(b._need_session())
    rel = b._rel(a.file)
    if not tcsl.is_new_screen_path(rel):
        raise b.CmdError("`templates/` 아래의 조각이 아닌 `.html` 파일만 적을 수 있습니다")
    if not a.reason.strip():
        raise b.CmdError("까닭을 적으세요")
    b._ev(data.name, "small", "small", file=rel, reason=a.reason.strip())
    print(f"작은 새 화면으로 적었습니다: {rel}(판정 일꾼이 봅니다)")
    return 0


def cmd_goal(a: argparse.Namespace) -> int:
    """목표 기준 — 재는 명령과 재려는 원문 조각, 기대는 시험 · 잣대 파일."""
    data = b._need_card(b._need_session())
    for_ = b._clauses(data, b._nums(a.for_))
    if not a.criterion.strip() or not a.cmd.strip():
        raise b.CmdError("기준과 재는 명령을 모두 적으세요")
    watch = [b._rel(w) for w in (a.watch or [])]
    b._ev(data.name, "goal", "goal", criterion=a.criterion.strip(), cmd=a.cmd.strip(), **{"for": for_},
        watch=watch)
    print("목표 기준을 적었습니다")
    return 0


def cmd_add_check(a: argparse.Namespace) -> int:
    """그 밖에 끝내야 할 일 한 줄."""
    data = b._need_card(b._need_session())
    if not a.item.strip():
        raise b.CmdError("항목 글이 비었습니다")
    b._ev(data.name, "check", "add-check", item=a.item.strip(), kind=a.kind, auto=None)
    print("완료 항목을 더했습니다")
    return 0


def cmd_research(a: argparse.Namespace) -> int:
    """조사 결과가 있는 곳을 적는다."""
    data = b._need_card(b._need_session())
    b._ev(data.name, "research", "research", path=b._rel(a.path), note=a.note.strip())
    print("조사 목록에 적었습니다")
    return 0


def cmd_wording(a: argparse.Namespace) -> int:
    """화면 글 표 한 줄([H8]) — 글 · 뜻 · 직원이 쓰는 말이라는 근거."""
    data = b._need_card(b._need_session())
    if not (a.text.strip() and a.meaning.strip() and a.basis.strip()):
        raise b.CmdError("화면 글 · 뜻 · 근거를 모두 적으세요")
    b._ev(data.name, "wording", "wording", text=a.text.strip(), meaning=a.meaning.strip(),
        basis=a.basis.strip())
    print("화면 글 표에 적었습니다")
    return 0


def cmd_already(a: argparse.Namespace) -> int:
    """'이미 있다'류 주장과 증거, 그 주장이 기대는 원문 조각."""
    data = b._need_card(b._need_session())
    if not re.fullmatch(r".+:\d+", a.evidence.strip()):
        raise b.CmdError("증거는 `파일:줄` 꼴로 쓰세요")
    for_ = b._clauses(data, b._nums(a.for_))
    b._ev(data.name, "already", "already", claim=a.claim.strip(), evidence=a.evidence.strip(), **{"for": for_})
    print("이미 있다는 주장을 적었습니다(판정 일꾼이 봅니다)")
    return 0


def _cmd_approve(kind: str, a: argparse.Namespace) -> int:
    data = b._need_card(b._need_session())
    if a.item not in b._items_of(data):
        raise b.CmdError(f"항목 #{a.item} 이 없습니다")
    b._approved(data.name, [a.item], a.pick)
    b._ev(data.name, kind, kind, item=a.item, pick=a.pick.strip())
    print(f"항목 #{a.item} 을 승인으로 적었습니다({kind})")
    return 0


def cmd_allow(a: argparse.Namespace) -> int:
    """시안과 일부러 다르게 하기로 한 항목."""
    return _cmd_approve("allow", a)


def cmd_short(a: argparse.Namespace) -> int:
    """줄여서 하기로 한 항목."""
    return _cmd_approve("short", a)
