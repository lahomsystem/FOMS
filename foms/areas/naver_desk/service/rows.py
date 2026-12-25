"""처리할 묶음 한 줄을 만들고 거르고 줄 세운다."""

from __future__ import annotations

from typing import Any

from foms.areas.naver_desk.schemas.labels import WORKBENCH_FILTERS


def _group_matches_filter(group: dict[str, Any], name: str) -> bool:
    """집이 이 거르기 단추에 걸리는지 본다. 목록과 단추의 숫자가 이 함수 하나를 쓴다.

    모르는 이름은 ``all`` 로 본다.
    """
    if name == "place":
        return (bool(group.get("place_pending"))
                and not group.get("claim_blocking") and not group.get("canceled"))
    if name == "rel":
        return str(group.get("relation") or "").upper() in ("ADDON", "REPAY")
    if name == "claim":
        return bool(group.get("claim_blocking")) or bool(group.get("canceled"))
    return True


def _attach_row_flags(groups: list[dict[str, Any]]) -> None:
    """줄이 잠겼는지, 한꺼번에 처리할 때 고를 수 있는지를 집마다 붙인다.

    화면은 이 값을 읽기만 한다. 화면이 따로 판단하면 잠긴 집을 고를 수 있게 되는 일이 생긴다.
    """
    for group in groups:
        group["locked"] = _group_matches_filter(group, "claim")
        group["can_pick"] = _group_matches_filter(group, "place")


def _row_axes(group: dict[str, Any]) -> dict[str, Any]:
    """발송 · 주문 · 규격을 집 전체 기준으로 고른다.

    목록의 집에는 화면에 나온 상품주문만 들어 있어서, 형제까지 본 ``household_*`` 값을 먼저 쓴다. 상세 칸의 집은 처음부터
    형제를 모두 담고 있어 그 값이 없고, 그때는 원래 값을 쓴다.
    """
    return {
        "dispatched": group.get("household_dispatched", group.get("dispatched")),
        "order_id": group.get("household_order_id") or group.get("order_id"),
        "spec_filled": group.get("household_spec_filled", group.get("spec_filled")),
    }


def _row_badges(group: dict[str, Any], kind: str) -> list[dict[str, str]]:
    """목록 줄에 다는 배지의 글자와 색을 그릴 차례대로 준다.

    목록 전체를 그릴 때와 한 줄만 다시 그릴 때 모두 이 답을 쓴다. ``kind`` 는 :func:`_row_view` 가 정한 갈래다.
    """
    axes = _row_axes(group)
    return [
        *_badges_of_group(group),
        *_badges_of_next_step(group, kind, axes),
        *_badges_of_shipping(group, kind),
        *([_badge(f"주문 #{axes['order_id']}", "bg-light text-dark")] if axes["order_id"] else []),
    ]


def _badge(text: str, cls: str) -> dict[str, str]:
    """배지 하나."""
    return {"text": text, "cls": cls}


def _badges_of_group(group: dict[str, Any]) -> list[dict[str, str]]:
    """어떤 묶음인지 알리는 배지. 묶음 건수 · 추가결제 · 취소 완료."""
    badges = []
    # 목록에 안 보이는 형제까지 센 수를 먼저 쓴다. 안 그러면 확인 창의 건수와 어긋난다.
    items = int(group.get("household_count") or group.get("count") or 0)
    if items > 1:
        badges.append(_badge(f"{items}건 묶음", "bg-light text-dark"))
    relation = (group.get("relation") or "").strip().upper()
    if relation in ("ADDON", "REPAY"):
        badges.append(_badge("추가결제" if relation == "ADDON" else "재결제", "bg-info text-dark"))
    if group.get("canceled"):
        badges.append(_badge("취소 완료", "bg-secondary"))
    return badges


def _badges_of_next_step(group: dict[str, Any], kind: str, axes: dict[str, Any]) -> list[dict[str, str]]:
    """다음에 할 일과 취소 · 반품을 알리는 배지."""
    badges = []
    # 오른쪽 글자가 이미 할 일을 말하는 갈래에서는 달지 않는다.
    if kind in ("wait", "go") and not (axes["order_id"] and axes["spec_filled"]):
        badges.append(_badge("규격 입력" if axes["order_id"] else "주문 만들기", "bg-primary"))
    # 돈을 돌려준 집은 끝난 뒤에도 빨갛게 둔다. 회색이면 평범한 집과 구별되지 않는다.
    if group.get("claim_label"):
        badges.append(_badge(group["claim_label"],
                             "bg-danger" if group.get("claim_money_back") else "bg-secondary"))
    if group.get("place_pending") and kind in ("spec", "go"):
        badges.append(_badge("발주확인 할 차례", "bg-warning text-dark"))
    return badges


def _badges_of_shipping(group: dict[str, Any], kind: str) -> list[dict[str, str]]:
    """발주확인이 끝났는지와 발송기한을 알리는 배지. 손댈 수 없는 집에는 달지 않는다."""
    if _group_matches_filter(group, "claim"):
        return []
    badges = []
    # 고르는 칸이 왜 회색인지 알려 준다.
    if not _group_matches_filter(group, "place"):
        badges.append(_badge("발주확인 완료", "bg-light text-dark wb-badge--done"))
    # 발송한 뒤에는 기한이 뜻이 없다. 연도는 거의 같아서 뗀다.
    due = str(group.get("shipping_due") or "")
    if due and kind != "done":
        badges.append(_badge(f"발송기한 {due[5:] if len(due) > 7 else due}", "bg-light text-dark"))
    return badges


def _row_view(group: dict[str, Any]) -> dict[str, str]:
    """목록 줄의 갈래(``kind``)와 오른쪽 글자(``can``)를 정한다.

    갈래는 ``stop`` · ``done`` · ``spec`` · ``send`` · ``wait`` · ``go`` 여섯이고, 줄의 색과 배지가 이 값을 따른다.
    잠겼는지는 ``group["locked"]`` 가 아니라 :func:`_group_matches_filter` 로 본다. 상세 칸의 집에는 그 값이 없어서
    안 잠긴 것으로 잘못 읽힌다.
    """
    # 취소한 집은 아래 조건에도 걸리지만 더 정확한 말을 먼저 쓴다.
    if group.get("canceled"):
        return {"kind": "stop", "can": "취소한 주문"}
    if _group_matches_filter(group, "claim"):
        return {"kind": "stop", "can": "손대지 않음"}
    axes = _row_axes(group)
    dispatched, order_id = axes["dispatched"], axes["order_id"]
    spec_filled = axes["spec_filled"]
    # 발송은 마지막 단계라 규격 · 발주확인보다 먼저 본다.
    if dispatched:
        return {"kind": "done", "can": "발송까지 끝남"}
    if order_id and not spec_filled:
        return {"kind": "spec", "can": "규격 입력할 차례"}
    if order_id and spec_filled and not group.get("place_pending"):
        return {"kind": "send", "can": "발송할 차례"}
    if group.get("place_pending"):
        return {"kind": "wait", "can": "발주확인 먼저"}
    return {"kind": "go", "can": "지금 처리 가능"}


def _attach_row_view(groups: list[dict[str, Any]]) -> None:
    """집마다 줄의 갈래 · 글자 · 배지를 붙인다."""
    for group in groups:
        view = _row_view(group)
        group["row_kind"] = view["kind"]
        group["row_can"] = view["can"]
        group["row_badges"] = _row_badges(group, view["kind"])


#: 고를 수 있는 목록 차례. ``new`` 는 최근에 들어온 것부터(기본), ``due`` 는 발송기한이 가까운 것부터.
WORKBENCH_SORTS = ("new", "due")

#: 발송기한이 없는 집에 대신 쓰는 날짜. 빈 글자로 두면 기한 없는 집이 맨 앞에 온다.
_NO_DUE = "9999-12-31"


def _sort_groups(groups: list[dict[str, Any]], name: str) -> None:
    """집 목록을 받은 자리에서 줄 세운다. ``name`` 은 :data:`WORKBENCH_SORTS` 가운데 하나다.

    목록은 두 덩어리를 이어 붙인 것이라 최신순일 때도 다시 세워야 한다. 화면에 찍는 시각에는 연도가 없어 해가 바뀌면
    차례가 뒤집히므로 원래 시각(``created_sort``)으로 견준다. 발송기한이 같으면 최신 것이 먼저다.
    """
    if name == "due":
        # 취소 · 반품 집은 기한이 가까워도 맨 뒤로 보낸다. 손댈 수 없는 집이 급한 일을 밀어내지 않게 한다.
        groups.sort(key=lambda group: (bool(group.get("locked")),
                                       str(group.get("shipping_due") or _NO_DUE),
                                       _sort_stamp_desc(group)))
        return
    groups.sort(key=_sort_stamp_desc)


def _sort_stamp_desc(group: dict[str, Any]) -> float:
    """최신일수록 작은 값. 시각이 없으면 맨 뒤로 간다."""
    stamp = group.get("created_sort")
    if stamp is None:
        return float("inf")
    return -stamp.timestamp()


def _actionable_count(groups: list[dict[str, Any]]) -> int:
    """손댈 수 있는 집 수. 화면 위 숫자와 메뉴 배지가 함께 쓴다.

    취소 · 반품 집은 목록에는 남지만 할 일이 없으므로 빼고 센다. 그래서 '전체' 에서 '취소 · 반품' 을 뺀 수와 같다.
    """
    return sum(1 for group in groups if not _group_matches_filter(group, "claim"))


def _filter_counts(groups: list[dict[str, Any]]) -> dict[str, int]:
    """거르기 단추마다 붙는 숫자. 거르기 전의 전체 목록을 받아야 다른 단추의 숫자도 맞는다."""
    return {name: sum(1 for group in groups if _group_matches_filter(group, name))
            for name in WORKBENCH_FILTERS}
