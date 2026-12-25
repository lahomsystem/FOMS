"""처리할 묶음 한 줄을 만들고 거르고 줄 세운다."""

from __future__ import annotations

from typing import Any

from foms.areas.naver_desk.schemas.labels import WORKBENCH_FILTERS


def _group_matches_filter(group: dict[str, Any], name: str) -> bool:
    """집 하나가 필터 칩 조건에 맞는가 (계약 §2.2 술어 — 화면·숫자가 함께 쓰는 SSOT).

    Args:
        group: :func:`_work_groups` 가 만든 집.
        name: 필터 이름(:data:`WORKBENCH_FILTERS`).

    Returns:
        그 칩 목록에 보여야 하면 True. 모르는 이름은 ``all`` 로 본다.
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
    """행 잠금·벌크 선택 가능 여부를 **서버가 한 번만** 판정해 집에 싣는다.

    이 판정이 서버(:func:`_group_matches_filter`)·목록 템플릿·pane 템플릿 세 곳에
    각각 구현돼 있었다. 그래서 한 곳만 고치면 나머지가 조용히 어긋난다 —
    2026-08-23 의 H1(잠겨야 할 집에 체크박스가 열려 벌크 발주확인 대상이 됐다)이
    정확히 그 갈라짐에서 나왔다. 술어를 한 벌로 만들고 화면은 값을 읽기만 한다.

    Args:
        groups: :func:`_work_groups` 가 만든 집 목록. 제자리에서 두 키를 채운다.
    """
    for group in groups:
        # `claim` 칩과 같은 술어여야 한다 — 잠긴 줄과 취소·반품 칩의 모집단은 하나다.
        group["locked"] = _group_matches_filter(group, "claim")
        # `place` 칩과 같은 술어. 발주확인 대상이 아닌 집은 애초에 고를 수 없다.
        group["can_pick"] = _group_matches_filter(group, "place")


def _row_axes(group: dict[str, Any]) -> dict[str, Any]:
    """줄 표시가 읽는 세 값을 **집 전체 기준**으로 고른다.

    목록 줄의 집은 화면 모집단으로 좁혀져 있어 형제가 밖에 있으면 값이 틀린다. 그래서
    :func:`_apply_household_counts` 가 ``household_*`` 키를 따로 얹고 여기서 그 값을
    먼저 본다. pane 의 집(:func:`_group_of_link`)은 애초에 주문번호 전체로 묶여 있어
    ``household_*`` 가 없고, 그때는 원래 키가 곧 집 전체 값이라 그대로 떨어진다.

    이 고르기가 :func:`_row_view` 와 :func:`_row_badges` 두 곳에 흩어지면 같은 집이
    라벨과 배지에서 다른 말을 한다 — 한 함수로 둔다.

    Args:
        group: 집 dict.

    Returns:
        ``{"dispatched": ..., "order_id": ..., "spec_filled": ...}``.
    """
    return {
        "dispatched": group.get("household_dispatched", group.get("dispatched")),
        "order_id": group.get("household_order_id") or group.get("order_id"),
        "spec_filled": group.get("household_spec_filled", group.get("spec_filled")),
    }


def _row_badges(group: dict[str, Any], kind: str) -> list[dict[str, str]]:
    """목록 줄의 **배지 띠**를 서버가 한 번만 정한다 — 순서·글자·색까지.

    배지 규칙은 목록 템플릿의 Jinja 조건문 아홉 줄에 있었다. 그래서 줄을 눌러 pane 만
    갈아 끼우면 라벨은 새 값인데 옆의 배지는 옛 값 그대로였다 — 한 줄 안에서 `발송까지
    끝남` 과 `발주확인 할 차례` 가 함께 보인다(2026-09-09 CEO 리뷰 M2). 규칙을 여기 한
    벌로 두면 목록 템플릿도 pane 이 실어 보내는 값도 같은 목록을 그린다. JS 는 글자와
    클래스를 옮기기만 하고 조건은 하나도 안 든다.

    잠금·선택 술어는 :func:`_group_matches_filter` 를 **불러서** 본다.
    ``group["locked"]``·``group["can_pick"]`` 은 :func:`_attach_row_flags` 가
    :func:`_work_groups` 에서만 붙이는 키라 pane 의 집에는 없다.

    Args:
        group: 집 dict.
        kind: :func:`_row_view` 가 정한 갈래(배지 억제 조건이 이 값을 읽는다).

    Returns:
        ``[{"text": 글자, "cls": 배지 클래스}, ...]`` — 화면에 그릴 순서 그대로.
    """
    locked = _group_matches_filter(group, "claim")
    can_pick = _group_matches_filter(group, "place")
    axes = _row_axes(group)
    order_id, spec_filled = axes["order_id"], axes["spec_filled"]
    badges: list[dict[str, str]] = []

    # 'N건 묶음'은 **집 전체**의 상품주문 수다(화면 모집단 수를 쓰면 모달과 어긋난다).
    items = int(group.get("household_count") or group.get("count") or 0)
    if items > 1:
        badges.append({"text": f"{items}건 묶음", "cls": "bg-light text-dark"})
    # 관계 배지는 추가결제·재결제에만 단다(결정 D4) — 전부 달면 배지가 배경이 된다.
    relation = (group.get("relation") or "").strip().upper()
    if relation in ("ADDON", "REPAY"):
        badges.append({"text": "추가결제" if relation == "ADDON" else "재결제",
                       "cls": "bg-info text-dark"})
    if group.get("canceled"):
        badges.append({"text": "취소 완료", "cls": "bg-secondary"})
    # '다음 할 일'은 라벨과 **다른 말일 때만** 낸다. 'spec' 줄에서는 오른쪽 라벨이 이미
    # "규격 입력할 차례" 라고 말하고, 'done'·'send' 에서는 정면으로 부딪힌다.
    next_step = "" if order_id and spec_filled else (
        "주문 만들기" if not order_id else "규격 입력")
    if next_step and kind in ("wait", "go"):
        badges.append({"text": next_step, "cls": "bg-primary"})
    # 취소·반품은 끝난 건도 빨강이다 — 회색으로 식히면 목록에서 평범한 집과 구별이 안 된다.
    if group.get("claim_label"):
        badges.append({"text": group["claim_label"],
                       "cls": "bg-danger" if group.get("claim_money_back") else "bg-secondary"})
    if group.get("place_pending") and kind in ("spec", "go"):
        badges.append({"text": "발주확인 할 차례", "cls": "bg-warning text-dark"})
    # **체크박스가 회색인 이유**가 필요한 줄에만 단다 — 잠기지 않았는데 벌크 대상이 아닌 줄.
    if not locked and not can_pick:
        badges.append({"text": "발주확인 완료", "cls": "bg-light text-dark wb-badge--done"})
    # 발송이 끝난 집에서는 뺀다 — 기한의 뜻이 "넘기면 네이버가 자동 취소한다" 인데
    # 이미 나갔으면 아무 결정도 안 바꾼다. 연도는 전부 같은 해라 목록에서만 뗀다.
    due = str(group.get("shipping_due") or "")
    if due and not locked and kind != "done":
        badges.append({"text": f"발송기한 {due[5:] if len(due) > 7 else due}",
                       "cls": "bg-light text-dark"})
    if order_id:
        badges.append({"text": f"주문 #{order_id}", "cls": "bg-light text-dark"})
    return badges


def _row_view(group: dict[str, Any]) -> dict[str, str]:
    """목록 줄의 **표시 갈래와 라벨**을 서버가 한 번만 판정한다.

    이 판정은 원래 목록 템플릿의 Jinja 식에 있었는데, 거기서는 ``group.order_id``
    하나만 봐서 주문이 붙은 집을 전부 ``규격 입력할 차례`` 로 읽었다. 2026-09-09
    신고가 그 결과다 — 규격을 다 넣고 **발송처리까지 끝난 집**이 왼쪽 목록에서는
    여전히 규격을 입력하라고 말했다. 같은 사실을 pane 은 이미 정확히 말하고 있었으니
    한 화면이 두 말을 한 셈이다. :func:`_attach_row_flags` 의 H1 사고와 같은 부류라
    같은 처방을 쓴다: 술어를 한 벌로 만들고 화면은 값을 읽기만 한다.

    잠금은 반드시 :func:`_group_matches_filter` 를 **불러서** 본다. ``group["locked"]``
    는 :func:`_attach_row_flags` 가 :func:`_work_groups` 에서만 붙이는 키라 pane 의
    집(:func:`_group_of_link`)에는 없다 — 읽으면 조용히 안 잠긴 것으로 읽힌다.

    발송 여부는 ``dispatched_any`` 가 아니라 ``dispatched`` 를 쓴다. pane 의 초록
    완료 배지가 같은 값을 읽으므로(:func:`_group_queue` 의 두 값 주석 참조) 그래야
    목록과 상세가 같은 말을 한다.

    **판정부는 한 벌이고 입력도 집 전체로 맞춘다.** 목록 줄은 화면 모집단으로 좁힌 집
    (:func:`_work_groups`)을, pane 은 주문번호 전체 집(:func:`_group_of_link`)을 넣는다.
    그래서 형제가 모집단 밖이면 같은 집이 두 자리에서 다른 갈래로 떨어졌다(2026-09-09
    CEO 리뷰 M1). :func:`_apply_household_counts` 가 잠금 축에 이어 발송·주문·규격도
    집 전체 기준으로 ``household_*`` 키에 얹고, 이 함수가 **그 값을 먼저** 본다.
    원래 키(``dispatched``·``order_id``·``spec_filled``)는 그대로 둔다 — 불가역 모달의
    건수 재진술이 화면 모집단 기준이라 덮으면 그쪽이 거짓이 된다.

    pane 의 집에는 ``household_*`` 가 없다. 그 집은 애초에 주문번호 전체로 묶여 있어
    원래 키가 곧 집 전체 값이므로, 없으면 원래 키로 떨어지는 것이 정답이다.

    Args:
        group: :func:`_group_queue` 또는 :func:`_group_of_link` 가 만든 집 dict.

    Returns:
        ``{"kind": ..., "can": ...}``. ``kind`` 는 색띠·배지 억제가 읽는 닫힌집합
        (``stop`` | ``done`` | ``spec`` | ``send`` | ``wait`` | ``go``)이고,
        ``can`` 은 ``.wb-can`` 자리에 그대로 찍히는 한국어 글자다.
    """
    # 취소가 맨 위다. 아래 `claim` 술어에도 걸리지만 낱말은 취소 쪽이 더 정확하다.
    if group.get("canceled"):
        return {"kind": "stop", "can": "취소한 주문"}
    # 잠금 술어는 `claim` 칩과 한 벌 — 목록 줄과 칩 모집단이 갈리면 안 된다.
    if _group_matches_filter(group, "claim"):
        return {"kind": "stop", "can": "손대지 않음"}
    axes = _row_axes(group)
    dispatched, order_id = axes["dispatched"], axes["order_id"]
    spec_filled = axes["spec_filled"]
    # 발송처리는 되돌릴 수 없는 마지막 문이라 규격·발주확인보다 위에서 끊는다.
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
    """각 집에 줄 표시값(:func:`_row_view`)을 싣는다.

    :func:`_attach_row_flags` 와 같은 모양의 attach 함수다. 목록 템플릿과 pane
    프래그먼트가 **같은 두 키**를 읽으므로, 줄을 다시 그리는 쪽이 어디든 글자와
    색띠가 갈리지 않는다.

    Args:
        groups: 집 목록. 제자리에서 ``row_kind`` · ``row_can`` · ``row_badges`` 를 채운다.
    """
    for group in groups:
        view = _row_view(group)
        group["row_kind"] = view["kind"]
        group["row_can"] = view["can"]
        group["row_badges"] = _row_badges(group, view["kind"])


#: 목록 정렬 닫힌집합. 임의 문자열이 정렬식으로 들어가지 않게 한다.
#: ``new`` = 접수 최신순(기본, v3 부터의 순서) · ``due`` = 발송기한 임박순.
WORKBENCH_SORTS = ("new", "due")

#: 발송기한이 없는 집을 임박순 정렬에서 **맨 뒤로** 보내는 자리표시 날짜.
#: 빈 문자열로 정렬하면 기한 없는 집이 제일 급한 것처럼 맨 앞에 온다.
_NO_DUE = "9999-12-31"


def _sort_groups(groups: list[dict[str, Any]], name: str) -> None:
    """집 목록을 제자리에서 정렬한다.

    **접수순(`new`)이 기본이지만 그냥 두면 안 된다.** 목록은 확인 큐(최신순) 뒤에
    '발주확인 전' 집(최신순)을 이어 붙인 두 덩어리라, 접수시각이 아래로 가다가 중간에서
    다시 최신으로 튄다 — 담당자는 목록이 시간순이라고 믿고 훑는데 그 믿음이 중간에서
    깨진다(2026-08-24 감사). 병합 뒤 **전역으로** 다시 정렬한다.

    화면 문자열(``created_at`` = ``"%m-%d %H:%M"``)로 정렬하면 연말에 뒤집힌다
    (12-31 > 01-02). 그래서 원본 시각 사본(``created_sort``)을 쓴다.

    ``due``(발송기한 임박순)의 동률은 접수 최신순으로 깬다 — 같은 기한이면 나중에 들어온
    집이 손이 덜 간 집이다. 기한이 없는 집은 :data:`_NO_DUE` 로 맨 뒤에 둔다.

    Args:
        groups: :func:`_work_groups` 가 만든 집 목록. **제자리에서** 정렬된다.
        name: :data:`WORKBENCH_SORTS` 중 하나.
    """
    if name == "due":
        # 잠긴 집(취소·반품)은 기한이 아무리 가까워도 **맨 뒤**다. 담당자가 "급한 것부터"
        # 보려고 누른 건데 손댈 수 없는 집이 상단을 차지하면 정렬이 거짓말을 한다
        # (2026-08-24 스테이징 실화면: 임박순 상단 6줄 중 4줄이 취소·반품이었다).
        groups.sort(key=lambda group: (bool(group.get("locked")),
                                       str(group.get("shipping_due") or _NO_DUE),
                                       _sort_stamp_desc(group)))
        return
    groups.sort(key=_sort_stamp_desc)


def _sort_stamp_desc(group: dict[str, Any]) -> float:
    """접수 최신순 정렬키(작을수록 최신). 시각이 없으면 맨 뒤로 보낸다."""
    stamp = group.get("created_sort")
    if stamp is None:
        return float("inf")
    return -stamp.timestamp()


def _actionable_count(groups: list[dict[str, Any]]) -> int:
    """**손댈 수 있는** 집 수 — 스트립·탭 배지·nav 뱃지가 함께 쓰는 SSOT.

    취소·반품 집은 목록에 남지만 어떤 액션도 되지 않는다(체크박스도 disabled). 그런데
    "처리할 집 N집"과 nav 뱃지가 그 집까지 세어서, 담당자가 매일 아침 보는 업무량이 실제
    처리 대상보다 컸다 — 2026-08-24 스테이징 실측으로 확인 큐 72집 중 **13집(18%)**이
    그런 집이었다.

    빼기만 하면 안 된다. 목록에서 지우면 STAFF 는 그 집을 다시 찾을 자리가 없다
    (이력 탭은 ADMIN 전용이고, '취소·반품' 칩의 모집단도 이 목록이다). 그래서 **목록은
    그대로 두고 숫자만 쪼갠다**: 스트립이 "처리 가능 62집 · 손대지 않음 13집"을 함께
    말하므로 62 + 13 = 75(칩 '전체')가 화면에서 맞아떨어진다. 한 화면 두 말이 아니라
    한 말의 분해다.

    술어는 `claim` 칩과 **같은 것**을 쓴다(:func:`_group_matches_filter`) — 잠긴 줄·
    취소·반품 칩·이 숫자의 모집단이 하나여야 한다.

    Args:
        groups: :func:`_work_groups` 의 전체 결과(필터 전).

    Returns:
        int: 손댈 수 있는 집 수. 정의상 ``filter_counts["all"] - filter_counts["claim"]``.
    """
    return sum(1 for group in groups if not _group_matches_filter(group, "claim"))


def _filter_counts(groups: list[dict[str, Any]]) -> dict[str, int]:
    """칩 4종의 숫자 — **필터를 걸기 전 전체**에서 센다.

    거른 뒤에 세면 지금 고른 칩만 제 숫자를 갖고 나머지가 0이 된다 — 사람은 다른 칩에
    몇 집이 남았는지 보려고 칩을 본다.

    Args:
        groups: :func:`_work_groups` 의 전체 결과.

    Returns:
        ``{"all": n, "place": n, "rel": n, "claim": n}``.
    """
    return {name: sum(1 for group in groups if _group_matches_filter(group, name))
            for name in WORKBENCH_FILTERS}
