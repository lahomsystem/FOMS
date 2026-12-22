"""판정 중 작업 폴더 지문이 바뀌었는지 따져 버릴 까닭 글을 만든다(설계서 [E1], `tree_print.py`).

`judge.py` 가 500줄 래칫에 닿아 나눴다. 지문 견주기는 `tree_wait.compare`(12-20 부터 — 옛 `tree` 칸은
`tree_print.compare`)가 하고, 이 파일은 그 결과로
버릴지(`TreeSkip`) · 적은 뒤 남길 까닭 글(메인이 바뀌었지만 안 겹침 · 겹침을 못 따짐)만 가른다.
`judge.py` 가 이 이름들을 그대로 다시 내보낸다.
"""

from __future__ import annotations

import os
from typing import Any

from . import tree_print, tree_wait
from .judge_plan import Skip

# {where} 는 버린 폴더 이름(메인 폴더 · 작업 폴더 · 메인 폴더와 작업 폴더 — `check_tree` 가 고른다). {roots} 는
# `_roots_text` 가 만든 "바뀐 폴더: …" 또는 "메인 폴더: … · 작업 폴더: …".
MSG_TREE = "판정하는 동안 {where}의 파일이 바뀌었습니다({roots}).{paths} 판정 일꾼을 다시 불러 주세요"
MSG_TREE_PATHS = " 바뀐 파일: {paths}."
# 메인에서 일하던 창(`tree_main_mode="solo"`)의 메인이 바뀌어 버릴 때 — 이 창이 아니라 다른 창이 고쳤을 수도 있다.
# {who} 는 메인만 바뀌었으면 빈 글, 작업 폴더도 함께 바뀌었으면 "메인 폴더는 ".
MSG_TREE_MAIN = ("판정하는 동안 {where}의 파일이 바뀌었습니다({roots}).{paths} {who}다른 창에서 고쳤을 "
                 "수도 있으니, 그 창의 일이 끝난 뒤에 판정 일꾼을 다시 불러 주세요")
# 겹침의 실제 잣대는 이 카드가 메인에서 고친 파일과 잣대 · 시안 파일이다(`tree_print.mine_paths`).
MSG_MAIN_MOVED = ("판정하는 동안 메인 폴더({roots})의 파일이 바뀌었지만 이 카드에서 고친 파일이나 잣대 · 시안 파일과 "
                  "겹치지 않아, 판정은 그대로 카드에 적었습니다")
MSG_MAIN_UNSURE = ("판정하는 동안 메인 폴더({roots})의 파일이 바뀌었는데 이 카드에서 고친 파일이나 잣대 · 시안 파일과 "
                   "겹치는지 따져 보지 못했지만, 판정은 그대로 카드에 적었습니다")
# 부를 때 기준이 덜 떴거나 뜨다 실패했거나, 적을 때 견주지 못했을 때(`tree_wait.compare` 의 넷째 값) — 통과로 치지 않는다.
MSG_TREE_UNSURE = ("판정하는 동안 파일이 바뀌었는지 확인하지 못해({roots}) 판정이 확실치 않습니다. 카드에 적지 않았으니 "
                   "판정 일꾼을 다시 불러 주세요")
PATHS_SHOWN = 3  # 폴더 묶음마다 보여 줄 바뀐 파일 수(넘치면 "외 N개")


class TreeSkip(Skip):
    """작업 폴더 지문이 바뀌어 버림 — 까닭 글이 다시 부르라는 말로 끝나 표지 · judge-json 꼬리를 붙이지 않는다."""


def shown_roots(roots: Any) -> str:
    """알림 글에 보일 폴더들 — 한 글 안에서 / 와 \\ 가 섞이지 않게 이 기계의 모양으로 맞춘다."""
    return ", ".join(os.path.normpath(str(r)) for r in roots)


def _listed(paths: list[str]) -> str:
    more = f" 외 {len(paths) - PATHS_SHOWN}개" if len(paths) > PATHS_SHOWN else ""
    return ", ".join(paths[:PATHS_SHOWN]) + more


def _roots_text(drop: dict[str, list[str]], main: str | None) -> str:
    """괄호 안 폴더 글. 메인과 작업 폴더가 함께 바뀌면 글머리 차례(메인 → 작업 폴더)대로 이름을 붙인다."""
    mains = [root for root in drop if tree_print._key(root) == main]
    works = [root for root in drop if tree_print._key(root) != main]
    if mains and works:
        return f"메인 폴더: {shown_roots(mains)} · 작업 폴더: {shown_roots(works)}"
    return f"바뀐 폴더: {shown_roots(drop)}"


def _paths_text(drop: dict[str, list[str]], main: str | None) -> str:
    """바뀐 파일 글. 메인과 작업 폴더가 함께 바뀌면 폴더별로 갈라 메인 파일이 '외 N개'에 묻히지 않게 한다."""
    mains = [p for root, found in drop.items() if tree_print._key(root) == main for p in found]
    works = [p for root, found in drop.items() if tree_print._key(root) != main for p in found]
    if mains and works:
        return MSG_TREE_PATHS.format(paths=f"메인 폴더에서 {_listed(mains)} · 작업 폴더에서 {_listed(works)}")
    return MSG_TREE_PATHS.format(paths=_listed(mains or works)) if mains or works else ""


def check_tree(call: dict[str, Any], rows: list[dict[str, Any]], sid: str | None, device: str) -> list[str]:
    """판정을 부를 때 적어 둔 작업 폴더 지문(`judge_call.tree`)이 지금과 다르면 `TreeSkip`.

    셸로 고친 `.py` · `.md` 처럼 고친 파일 장부가 못 잡는 고침을 잡는다(`tree_print.py`). 이 창이 혼자 쓰는
    작업 폴더는 지문이 다르면 버린다. 메인은 바뀐 경로가 이 카드에서 고친 파일이나 잣대 · 시안 파일과 겹칠 때만
    버린다(부를 때 메인에서 일하던 창 `tree_main_mode="solo"` 은 그 파일을 모르거나 겹침을 못 따질 때도 버린다).
    안 겹치거나, 따로 만든 작업 폴더에서 부른 창이 겹침을 못 따지면 버리지 않고, 판정을 실제로 적은 뒤 `gate_log`
    에 남길 까닭 글을 갈라 돌려준다(`judge._note_tree`). 메인 창의 메인을 버릴 때는 다른 창이 고쳤을 수도
    있다고 덧붙인다(`MSG_TREE_MAIN`). 일하는 곳은 부를 때 적어 둔 값만 쓰고 지금 cwd 는 보지 않는다. git 을
    부르므로 카드 장부 잠금 밖에서 잰다. 지금 못 뜬 저장소는 버리는 까닭이 아니라 `hook_errors.jsonl` 에 남는다.
    """
    missing: list[str] = []
    if call.get("tree_wait"):  # 12-20 부터 — 기준은 떨어진 프로세스가 떴다(`tree_wait.py`)
        drop, quiet, unsure, missing = tree_wait.compare(call, rows, device, sid)
    else:  # 그 앞에 적힌 `tree` 칸
        drop, quiet, unsure = tree_print.compare(call.get("tree"), call.get("tree_main"), rows, device, sid,
                                                 call.get("tree_main_mode"))
    if drop:
        main = tree_print._key(str(call.get("tree_main"))) if call.get("tree_main") else None
        hit = sum(tree_print._key(root) == main for root in drop)
        where = ("메인 폴더" if hit == len(drop) else "메인 폴더와 작업 폴더") if hit else "작업 폴더"
        msg = MSG_TREE_MAIN if hit and call.get("tree_main_mode") == "solo" else MSG_TREE
        raise TreeSkip(msg.format(where=where, roots=_roots_text(drop, main), paths=_paths_text(drop, main),
                                  who="" if hit == len(drop) else "메인 폴더는 "))
    if missing:
        raise TreeSkip(MSG_TREE_UNSURE.format(roots="지문을 다 뜨지 못한 폴더: " + shown_roots(missing)))
    return [msg.format(roots=shown_roots(roots)) for msg, roots in ((MSG_MAIN_MOVED, quiet), (MSG_MAIN_UNSURE, unsure))
            if roots]
