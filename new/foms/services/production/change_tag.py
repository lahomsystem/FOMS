"""도면 칸 손님 이름 아래 빨간 표 — 무엇이 바뀌었는지(사장님 2026-11-26 "무엇이 바뀌었는지 붙이기").

'바뀐 것' 줄(``production_change_alerts`` 의 ``home_alerts`` — ``kind`` 가 든 dict 목록)을 받아 짧은 글 하나로 줄인다.
순수 계산 · 쿼리 0. 표 자리는 시공일 줄(``home_parts.html`` ``.pp-duerow``) — 이름 줄에 두면 긴 표가 손님 이름을 밀어낸다.
영업 수정 요청 줄만 온 주문은 "도면 수정 중"(UI 평가 G12, 2026-11-29 — 도면은 아직 안 바뀌었는데 "도면 바뀜"이면 새 도면이 온 줄 안다.
카드 막힌 칸 '도면 수정 중'과 같은 말). '바뀐 것' 탭 줄 글은 단추와 같은 '도면 수정 요청'(D6 ④, 2026-11-29).
도면팀이 [수정 시작]만 누른 장도 같은 규칙(사장님 2026-12-02 답 194 "'도면 수정 중'으로") — 새 도면이 오기 전까지는 "도면 수정 중",
새 도면(재전달 줄)이 오면 "도면 바뀜". [수정 취소]만 누른 장 · 공장 요청을 반려한 장은 원래 도면으로 돌아간 장이라 표가 없다(답 207 ①).
여럿이 바뀌면 "도면 외 1건 바뀜" 대신 바뀐 것 이름을 다 적는다 — "도면 · 시공일 바뀜"(D6 ②, 같은 이름은 한 번).

표는 바뀐 장에만(사장님 2026-11-29 답 66): 어느 장인지 아는 줄(영업 수정 요청 · 장 공장 옮김 — 줄의 ``targets`` = 장 열쇠
:func:`~foms.services.orders.drawing_fix.fix_ident`)은 그 장 카드에만 붙고(:func:`card_alerts`), 어느 장인지 모르는 줄(시공일 · 앞 목록이
없는 옛 재전달 줄 · 대상을 안 고른 요청 · 지금 장에 없는 옛 열쇠)은 지금처럼 그 주문 모든 장에 붙는다.
도면 재전달 · 도면팀 [수정 시작] · [수정 취소] · 공장 요청 반려 줄도 장을 싣는다(사장님 2026-12-01 답 99 "바뀐 장에만 붙이기" — 한 장만
고쳐 보내도 모든 장이 빨갛던 것): 재전달은 이번에 새로 들어온 파일(:func:`transfer_targets`), 도면팀 줄은 이벤트에 적힌 장 열쇠.
직접 올린 파일이 고른 도면을 바꾸면 장 열쇠가 바뀌므로 옛 열쇠를 지금 열쇠로 이어 준다(:func:`successor_idents`) — 영업 수정 요청 줄도
같다(사장님 2026-12-01 답 124 "요청한 장에만").
"""
from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.services.orders.confirm_drawing_gate import revision_request_target_keys
from foms.services.orders.drawing_fix import file_successor, fix_ident, idents_for_keys

#: 바뀐 것 줄의 ``kind`` → 표에 붙이는 낱말.
CHANGE_TAG_NOUNS: dict[str, str] = {"construction_date": "시공일", "drawing": "도면", "factory": "공장"}
#: 영업 수정 요청 줄(전달 이력 ``REQUEST_REVISION``)의 '바뀐 것' 글 — ``production_change_alerts`` 가 이 값으로 줄을 짓는다.
REVISION_REQUEST_LABEL = "도면 수정 요청"
#: 영업 수정 요청 줄만 온 주문의 표(G12).
REVISION_TAG = "도면 수정 중"
#: 도면팀 [수정 시작] 줄의 '바뀐 것' 글 — ``production_change_alerts.DRAWING_FIX_LINE_LABELS`` 의 [수정 시작] 값과 같은 글(그 모듈이 이
#: 모듈을 읽어 거꾸로 가져오면 돌고 돈다 — 둘이 같은지는 시험이 본다).
FIX_STARTED_LABEL = "도면 수정 중"
#: 아직 새 도면이 안 온 줄(영업 수정 요청 · 도면팀 [수정 시작]) — 이 줄만 온 장은 :data:`REVISION_TAG`(G12 · 답 194).
WAITING_LABELS: tuple[str, ...] = (REVISION_REQUEST_LABEL, FIX_STARTED_LABEL)
#: 도면팀 [수정 취소] · 공장 요청 [요청 반려] 줄의 '바뀐 것' 글 — ``DRAWING_FIX_LINE_LABELS`` 의 두 값과 같은 글(위와 같은 까닭 · 시험이 본다).
FIX_STOPPED_LABEL = "도면 수정 취소"
FIX_REJECTED_LABEL = "도면 수정 요청 반려"
#: 새 도면 없이 원래 도면으로 돌아간 줄 — 카드 표를 짓지 않는다(사장님 2026-12-02 답 207 ① "취소 · 반려한 장은 표 빼기",
#: '바뀐 것' 탭 줄은 그대로). [수정 취소]는 그보다 먼저 온 [수정 시작] 줄도 같이 지운다(그 수정이 취소됐다).
BACK_LABELS: tuple[str, ...] = (FIX_STOPPED_LABEL, FIX_REJECTED_LABEL)


def tag_items(alerts: Any) -> list[dict[str, Any]]:
    """카드 표를 짓는 줄 — :data:`BACK_LABELS` 줄과 [수정 취소]보다 먼저 온(목록에서 뒤) [수정 시작] 줄을 뺀다(답 207 ①).

    목록은 가장 새 줄이 앞이다(``home_alerts`` 차례 · :func:`card_alerts` 가 그대로 둔다). 다시 [수정 시작]을 누른 줄 · 영업 수정 요청 ·
    재전달 · 시공일 · 공장 줄은 그대로 남는다.
    """
    out: list[dict[str, Any]] = []
    stopped = False
    for item in alerts or []:
        if not isinstance(item, dict):
            continue
        label = item.get("label") if item.get("kind") == "drawing" else None
        stopped = stopped or label == FIX_STOPPED_LABEL
        if label in BACK_LABELS or (stopped and label == FIX_STARTED_LABEL):
            continue
        out.append(item)
    return out


def change_tag(alerts: Any) -> str:
    """ "시공일 바뀜" · "도면 바뀜", 여럿이면 "도면 · 시공일 바뀜"(가장 새 줄 차례 · 같은 이름은 한 번). 새 도면이 아직 안 온 줄
    (영업 수정 요청 · 도면팀 [수정 시작] — :data:`WAITING_LABELS`)만이면 "도면 수정 중". 원래 도면으로 돌아간 줄은 셈하지 않는다
    (:func:`tag_items` — 그 줄만 온 장은 "").

    이름을 모르는 줄만 있으면 지금 글 "바뀜", 줄이 없으면 "".
    """
    items = tag_items(alerts)
    if not items:
        return ""
    if all(a.get("kind") == "drawing" and a.get("label") in WAITING_LABELS for a in items):
        return REVISION_TAG
    nouns = list(dict.fromkeys(CHANGE_TAG_NOUNS[a.get("kind")] for a in items if a.get("kind") in CHANGE_TAG_NOUNS))
    return f"{' · '.join(nouns)} 바뀜" if nouns else "바뀜"


def restart_tag(alerts: Any) -> str:
    """'내 공정' 다시 시작 카드의 표 — :func:`change_tag` 에서 도면 줄만 뺀 글("시공일 바뀜" · "공장 · 시공일 바뀜", 도면 줄만이면 "").

    단추 글 "도면이 바뀌었어요 — 다시 시작"이 도면을 이미 말하니 '도면'만 빼고 남은 바뀐 것은 남긴다(사장님 2026-12-02 답 219
    "[다시 시작] 카드에 '시공일 바뀜'은 남기기" — 답 197 은 표를 통째로 뺐다). 원래 도면으로 돌아간 줄 규칙은 그대로(:func:`tag_items`).
    """
    return change_tag([a for a in tag_items(alerts) if a.get("kind") != "drawing"])


def revision_targets(entry: dict[str, Any], sd: Any, moved: Optional[dict[str, str]] = None) -> list[str]:
    """영업 수정 요청 줄이 가리킨 장 열쇠 — 새 줄은 ``target_idents``, 옛 줄은 ``target_drawing_keys`` 를 지금 도면으로 푼다(못 풀면 빈 목록).

    도면팀이 그 장을 직접 올린 파일로 바꿔 보내면 장 열쇠가 바뀐다 — 그 장을 이어받은 열쇠(``moved`` = :func:`successor_idents`)까지 이어
    요청한 장 카드에만 붙인다(사장님 2026-12-01 답 124 "요청한 장에만" — 전에는 옛 열쇠라 지금 장 어느 것에도 안 맞아 모든 장에 붙었다).
    """
    stored = entry.get("target_idents")
    idents = [x.strip() for x in stored if isinstance(x, str) and x.strip()] if isinstance(stored, list) else []
    return follow_idents(idents or idents_for_keys(sd, revision_request_target_keys(entry)), moved)


def factory_targets(rows: Iterable[Any]) -> list[str]:
    """장 공장 옮김 줄(``changes`` — ``sheet_id`` · ``key``)의 장 열쇠."""
    return [ident for ident in (fix_ident(r) for r in rows) if ident]


def _key(entry: Any) -> str:
    return str(entry.get("key") or "").strip() if isinstance(entry, dict) else ""


def successor_idents(sd: Any) -> dict[str, str]:
    """직접 올린 파일이 고른 도면을 바꾼 짝(``drawing_fix.file_successor`` — 새 key → 옛 key)의 옛 장 열쇠 → 새 장 열쇠(답 99).

    옛 key 의 시트 신원은 전달 이력(``previous_current_files`` · ``files``) · 지금 도면에서 읽는다(쿼리 0). 짝이 없으면 빈 사전.
    """
    pairs = file_successor(sd)
    if not pairs:
        return {}
    ident_of: dict[str, str] = {}
    history = sd.get("drawing_transfer_history") if isinstance(sd, dict) else None
    for entry in history if isinstance(history, list) else []:
        if isinstance(entry, dict):
            for f in [*(entry.get("previous_current_files") or []), *(entry.get("files") or [])]:
                if _key(f) and fix_ident(f):
                    ident_of.setdefault(_key(f), fix_ident(f))
    for f in sd.get("drawing_current_files") or []:
        if _key(f) and fix_ident(f):
            ident_of[_key(f)] = fix_ident(f)
    moved: dict[str, str] = {}
    for new, old in pairs.items():
        to = ident_of.get(new) or fix_ident({"key": new})
        for src in (ident_of.get(old), fix_ident({"key": old})):
            if src and src != to:
                moved[src] = to
    return moved


def follow_idents(idents: Iterable[str], moved: Optional[dict[str, str]] = None) -> list[str]:
    """장 열쇠 + 그 장을 이어받은 열쇠들(:func:`successor_idents` 사슬, 같은 열쇠는 한 번)."""
    out: list[str] = []
    for ident in idents:
        seen = {ident}
        out.append(ident)
        while moved and ident in moved and moved[ident] not in seen:
            ident = moved[ident]
            seen.add(ident)
            out.append(ident)
    return list(dict.fromkeys(out))


def fix_line_targets(payload: Any, moved: Optional[dict[str, str]] = None) -> list[str]:
    """도면팀 [수정 시작] · [수정 취소] · 공장 요청 반려 줄(이벤트 payload ``idents``)의 장 열쇠 + 이어받은 열쇠(답 99). 없으면 빈 목록."""
    raw = payload.get("idents") if isinstance(payload, dict) else None
    idents = [x.strip() for x in raw if isinstance(x, str) and x.strip()] if isinstance(raw, list) else []
    return follow_idents(idents, moved)


def transfer_targets(entry: dict[str, Any], moved: Optional[dict[str, str]] = None) -> list[str]:
    """도면 전달 줄이 새로 들인 장 열쇠 — 이번에 보낸 파일(``files``) 가운데 앞 확정 도면(``previous_current_files``)에 없던 key(답 99).

    같은 시트 새 판은 그 시트 열쇠, 직접 올린 파일은 그 파일 열쇠다(지금 카드 열쇠와 같다). 앞 목록이 없는 옛 줄이나 새 key 가 없으면
    빈 목록(= 주문 전체 — 지금처럼 모든 장).
    """
    before = entry.get("previous_current_files")
    if not isinstance(before, list):
        return []
    old = {_key(f) for f in before}
    sent = [f for f in entry.get("files") or [] if _key(f) and _key(f) not in old]
    return follow_idents(dict.fromkeys(i for i in (fix_ident(f) for f in sent) if i), moved)


def card_alerts(alerts: Any, entry: dict[str, Any], entries: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """카드 한 장(``entry``)에 붙는 바뀜 줄 — ``targets`` 가 있고 그 장이 그 주문 지금 카드(``entries``) 가운데 있으면 그 장 카드에만(답 66).

    ``targets`` 가 없거나 지금 카드 어느 장에도 안 맞으면(옛 열쇠) 주문 전체 — 모든 장에 그대로.
    """
    ident = fix_ident(entry)
    known = {fix_ident(e) for e in entries}
    out = []
    for item in alerts or []:
        if not isinstance(item, dict):
            continue
        targets = set(item.get("targets") or ())
        if targets & known and ident not in targets:
            continue
        out.append(item)
    return out


__all__ = ["BACK_LABELS", "CHANGE_TAG_NOUNS", "FIX_REJECTED_LABEL", "FIX_STARTED_LABEL", "FIX_STOPPED_LABEL", "REVISION_REQUEST_LABEL",
           "REVISION_TAG", "WAITING_LABELS", "card_alerts", "change_tag", "factory_targets", "fix_line_targets", "follow_idents",
           "restart_tag", "revision_targets", "successor_idents", "tag_items", "transfer_targets"]
