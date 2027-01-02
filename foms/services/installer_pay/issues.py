"""설치 시공비 — 확인 필요를 종류마다 모아 보기(설계서 §5.7.3 · §5.1.9 · §5.6.2 '2-B').

달 계산(:mod:`month_view`)이 내는 확인 필요 한 건 한 건(사전)을 받아 종류마다 묶는다. 종류마다 붙여 주는 것:

- ``code`` — 바뀌지 않는 영문 열쇠(화면 · 줄 입력 ``issue_kind`` 가 쓴다). ``reason`` — 화면 글.
- ``left_out`` — 합계에서 무엇이 빠지는지(§5.7.3 '합계에서 빠지는지'):
  ``LINE`` 그 줄 금액 · ``ITEM`` 품목이 어느 줄에도 들지 않음 · ``FILL`` 그날 5자 채움 · ``FREIGHT`` 그날 운임 ·
  ``OVERRIDE`` 고친 금액 · ``MEASURE`` 실측비 · ``PAY`` 합계는 내지만 받을 돈(세금 뗀 돈)을 못 셈.
- ``dismissable`` — [시공비 없음으로 확정]으로 닫을 수 있는 종류(줄이 없는 확인 필요만, §5.1.9).

시안의 다섯 + 이 설계가 더한 셋(모두 여덟, :data:`CORE_CODES`)은 0 건이어도 늘 싣는다. 그 밖의 종류는 있을 때만 싣는다.
순수 함수만 둔다(DB · Flask 없음).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Optional

from foms.services.installer_pay.days import (
    REASON_FILL_HELD,
    REASON_FREIGHT_HELD,
    REASON_NO_DISTANCE,
    REASON_NO_REGION,
    REASON_NO_TAX_TYPE,
)
from foms.services.installer_pay.line_types import (
    REASON_AS_CHECK,
    REASON_AS_NAME_ON_MAIN,
    REASON_AS_PAY_DECIDE,
    REASON_NAME_SPLIT_FAILED,
    REASON_NO_CATEGORY,
    REASON_NO_DATE,
    REASON_NO_ITEMS,
    REASON_NO_RATE,
    REASON_NO_WORKER,
    REASON_NOT_INSTALL,
    REASON_ORPHAN_OVERRIDE,
    REASON_UNKNOWN_NAME,
    REASON_WORKERS_CHANGED,
    REASON_ZERO_UNITS,
)
from foms.services.installer_pay.sized import REASON_SIZE_CHECK

__all__ = [
    "CORE_CODES",
    "DISMISS_CODES",
    "ISSUE_KINDS",
    "IssueKind",
    "REASON_BRANCH_MOVED",
    "REASON_NO_BRANCH_DISTANCE",
    "REASON_NO_BRANCH_ORIGIN",
    "SOURCE_DAY",
    "SOURCE_ITEM",
    "SOURCE_LINE",
    "SOURCE_PERSON",
    "code_for_reason",
    "collect_issues",
    "reason_for_issue_kind",
]

REASON_NO_BRANCH_ORIGIN = "거점 주소 없음"
REASON_NO_BRANCH_DISTANCE = "실측 거리 못 잼"
REASON_BRANCH_MOVED = "고친 뒤 실측일 바뀜"

#: 확인 필요 한 건이 어디에 걸렸는가 — 제품 · AS 줄, 줄이 없는 품목 · 주문, 기사님 하루, 사람.
SOURCE_LINE = "line"
SOURCE_ITEM = "item"
SOURCE_DAY = "day"
SOURCE_PERSON = "person"


@dataclass(frozen=True)
class IssueKind:
    code: str
    reason: str
    left_out: str
    how: str
    dismissable: bool = False


#: 화면에 늘어놓는 차례 — §5.7.3 여덟 가지가 먼저.
ISSUE_KINDS: tuple[IssueKind, ...] = (
    IssueKind("NO_CATEGORY", REASON_NO_CATEGORY, "LINE",
              "[분류 정하기]로 이 품목 분류를 정하거나, 설정에서 분류 규칙을 더하거나, 이 줄 단가를 직접 넣어 주세요."),
    IssueKind("NO_DISTANCE", REASON_NO_DISTANCE, "FREIGHT",
              "[거리 다시 재기]를 누르거나 km 를 직접 넣어 주세요."),
    IssueKind("NO_REGION", REASON_NO_REGION, "FREIGHT",
              "주문의 현장 주소를 시 · 도와 시 · 군 · 구까지 적거나, [운임 직접 넣기]로 그날 운임을 넣어 주세요."),
    IssueKind("NO_WORKER", REASON_NO_WORKER, "ITEM",
              "[시공자 정하기]로 이 품목 시공자를 정하거나, 출고 화면에서 시공자를 넣거나, "
              "시공비를 드리지 않을 품목이면 [시공비 없음으로 확정]을 눌러 주세요.", True),
    IssueKind("UNKNOWN_NAME", REASON_UNKNOWN_NAME, "LINE",
              "출고 설정 시공자 명단에 이름을 넣거나, 시공비 설정에서 옛 이름으로 이어 주세요."),
    IssueKind("ZERO_UNITS", REASON_ZERO_UNITS, "ITEM",
              "자수를 직접 넣거나, 시공비를 드리지 않을 품목이면 [시공비 없음으로 확정]을 눌러 주세요.", True),
    IssueKind("ORPHAN_OVERRIDE", REASON_ORPHAN_OVERRIDE, "OVERRIDE",
              "고친 뒤에 품목 · 시공자 · 시공일이 바뀌었습니다. 고친 것을 지우거나 맞는 줄에 다시 넣어 주세요."),
    IssueKind("NO_TAX_TYPE", REASON_NO_TAX_TYPE, "PAY",
              "시공비 설정에서 이 기사님 지급 방식(3.3% 공제 지급 · 세금계산서 · 세금 없이 지급)을 골라 주세요."),
    IssueKind("AS_CHECK", REASON_AS_CHECK, "LINE",
              "AS 항목이나 금액을 넣고, 다녀온 기사님이 맞는지 확인해 주세요."),
    IssueKind("AS_PAY_DECIDE", REASON_AS_PAY_DECIDE, "LINE",
              "AS 기사님이 다녀온 유상 AS 입니다. 시공비를 드릴 거면 금액을 넣고, 안 드릴 거면 [0원으로 닫기]를 눌러 주세요."),
    IssueKind("NO_RATE", REASON_NO_RATE, "LINE",
              "그날 단가표에 이 분류 단가를 넣거나, 이 줄 단가를 직접 넣어 주세요."),
    IssueKind("SIZE_CHECK", REASON_SIZE_CHECK, "LINE",
              "규격 가로나 자수를 읽지 못했거나 단가표에 없는 크기입니다(한 줄에 두 제품이 적힌 것 포함). "
              "이 줄 금액을 직접 넣어 주세요."),
    IssueKind("NOT_INSTALL", REASON_NOT_INSTALL, "LINE",
              "철거비 · 운임처럼 품목 칸에 적힌 비용입니다. 드릴 돈이면 금액을 직접 넣어 주세요."),
    IssueKind("NAME_SPLIT_FAILED", REASON_NAME_SPLIT_FAILED, "LINE",
              "출고 화면에서 품목마다 시공자를 나눠 적어 주세요."),
    IssueKind("AS_NAME_ON_MAIN", REASON_AS_NAME_ON_MAIN, "LINE",
              "본 시공을 한 기사님이 맞는지 보고, 아니면 품목별 시공자를 고쳐 주세요."),
    IssueKind("WORKERS_CHANGED", REASON_WORKERS_CHANGED, "LINE",
              "AS 접수 전 시공자와 지금 이름이 달라요. 본 시공을 한 분으로 품목별 시공자를 고쳐 주세요."),
    IssueKind("NO_DATE", REASON_NO_DATE, "ITEM",
              "주문 품목에 시공일을 넣어 주세요."),
    IssueKind("NO_ITEMS", REASON_NO_ITEMS, "ITEM",
              "이 달에 시공일이 있는데 셀 품목이 없습니다. 주문 품목을 확인해 주세요."),
    IssueKind("FILL_HELD", REASON_FILL_HELD, "FILL",
              "그날 다른 줄의 확인 필요를 먼저 풀면 5자 채움이 셈해져요."),
    IssueKind("FREIGHT_HELD", REASON_FREIGHT_HELD, "FREIGHT",
              "그날 누가 다녀왔는지 먼저 확인해 주세요."),
    IssueKind("NO_BRANCH_ORIGIN", REASON_NO_BRANCH_ORIGIN, "MEASURE",
              "시공비 설정에서 거점 주소를 넣어 주세요. 주소를 넣기 전에는 내역 창에서 집마다 금액을 직접 넣을 수 있습니다."),
    IssueKind("NO_BRANCH_DISTANCE", REASON_NO_BRANCH_DISTANCE, "MEASURE",
              "내역 창에서 이 집의 거리나 금액을 직접 넣어 주세요."),
    IssueKind("BRANCH_MOVED", REASON_BRANCH_MOVED, "MEASURE",
              "내역 창에서 이 줄의 금액을 눌러 확인해 주세요. 되돌리면 줄이 없어지고, 바뀐 실측일의 줄만 남습니다."),
)

#: §5.7.3 여덟 가지(시안 다섯 + 이 설계가 더한 셋).
CORE_CODES = ("NO_CATEGORY", "NO_DISTANCE", "NO_WORKER", "UNKNOWN_NAME", "ZERO_UNITS", "ORPHAN_OVERRIDE",
              "NO_TAX_TYPE", "AS_CHECK")
#: [시공비 없음으로 확정]이 닫을 수 있는 종류 — '시공자 없음' · '자수 0' 둘뿐(§5.7.3 · 줄 입력 API 와 같다).
DISMISS_CODES = frozenset(k.code for k in ISSUE_KINDS if k.dismissable)

_BY_REASON = {k.reason: k for k in ISSUE_KINDS}
_BY_CODE = {k.code: k for k in ISSUE_KINDS}


def code_for_reason(reason: str) -> Optional[str]:
    """화면 글 → 영문 열쇠(모르는 글이면 None)."""
    found = _BY_REASON.get(str(reason or ""))
    return found.code if found else None


def reason_for_issue_kind(value: Any) -> str:
    """줄 입력 ``issue_kind`` 를 화면 글로 — 영문 열쇠(``NO_WORKER``)와 화면 글('시공자 없음') 둘 다 받는다."""
    text = str(value or "").strip()
    found = _BY_CODE.get(text.upper())
    return found.reason if found else text


def _item(check: Mapping[str, Any], kind: Optional[IssueKind]) -> dict[str, Any]:
    out = {key: check.get(key) for key in ("day", "worker", "order_id", "item_ref", "item_name", "item_units", "entry_id",
                                           "target", "source")}
    out["dismissable"] = bool(kind and kind.dismissable and check.get("source") == SOURCE_ITEM)
    return out


def collect_issues(checks: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """확인 필요 한 건 한 건(``reason`` · ``day`` · ``worker`` · ``order_id`` · ``item_ref`` · ``source`` …)을 종류마다 묶는다.

    Returns:
        ``{"total": 건수, "kinds": [{code, reason, count, left_out, how, dismissable, items: [...]}, …]}`` —
        여덟 가지는 늘, 그 밖은 있을 때만. 모르는 글은 ``code='OTHER'`` 로 글마다 따로 묶는다. 같은 날짜 차례.
    """
    groups: dict[str, list[dict[str, Any]]] = {}
    others: dict[str, list[dict[str, Any]]] = {}
    total = 0
    for check in checks or ():
        reason = str(check.get("reason") or "")
        kind = _BY_REASON.get(reason)
        bucket = groups.setdefault(kind.code, []) if kind else others.setdefault(reason, [])
        bucket.append(_item(check, kind))
        total += 1

    def _sorted(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return sorted(items, key=lambda x: (str(x.get("day") or ""), str(x.get("worker") or ""),
                                            int(x.get("order_id") or 0), str(x.get("item_ref") or "")))

    kinds: list[dict[str, Any]] = []
    for kind in ISSUE_KINDS:
        items = groups.get(kind.code, [])
        if not items and kind.code not in CORE_CODES:
            continue
        kinds.append({"code": kind.code, "reason": kind.reason, "count": len(items), "left_out": kind.left_out,
                      "how": kind.how, "dismissable": kind.dismissable, "core": kind.code in CORE_CODES,
                      "items": _sorted(items)})
    for reason, items in sorted(others.items()):
        kinds.append({"code": "OTHER", "reason": reason, "count": len(items), "left_out": "LINE", "how": "",
                      "dismissable": False, "core": False, "items": _sorted(items)})
    return {"total": total, "kinds": kinds}
