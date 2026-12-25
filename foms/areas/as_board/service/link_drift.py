"""이어 둔 일정이 어긋났는지 가리고 알림 띠에 보일 글을 만든다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from foms.areas.as_board.queries.linked_orders import _batch_load_ref_schedule_snapshot
from foms.areas.as_visits.service.schedule_link import evaluate_drift, read_as_visit_date, read_link
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.datetime_kst import parse_iso_date
from foms.services.erp_display import _ensure_dict
from foms.services.orders.order_mutation_policy import user_can_read_order

_DRIFT_WARN_STATES = ("ref_moved", "both_moved")

# 배너 점프 칩 상한. 100행 페이지 전부가 드리프트면 칩 벽이 목록을 밀어내므로 접는다 —
# 접었을 때는 반드시 "외 N건"을 함께 낸다(조용한 절단은 지금의 숫자만 있는 배너보다 나쁘다).
_DRIFT_BANNER_CHIP_LIMIT = 5


def _collect_schedule_link_ref_ids(rows) -> set[int]:
    """행들의 schedule_link 가 참조하는 기준 주문 id 집합을 모은다(중복 제거).

    Args:
        rows: structured_data 가 이미 dict 로 정규화된 Order 리스트.

    Returns:
        ref_order_id 집합(링크 없거나 형식이 이상하면 제외).
    """
    ref_ids: set[int] = set()
    for r in rows:
        link = read_link(r.structured_data)
        ref_id = link.get("ref_order_id") if link else None
        if isinstance(ref_id, int):
            ref_ids.add(ref_id)
    return ref_ids


def _viewer_can_read_ref(viewer: Any, ref_id: Any, ref_snapshot: dict[int, dict[str, Any]]) -> bool:
    """보는 사람이 기준 주문을 읽을 수 있나 — 정본 판정 ``user_can_read_order`` 에 스냅샷 값만 넘긴다(쿼리 0).

    T18 R1: 링크는 주문 structured_data 안의 값이라, 판정 없이 그리면 남의 주문 고객명 · 시공일(없는 번호면 존재
    여부)이 배너로 샌다. 우리 직원은 지금처럼 전부 읽고(없는 번호는 "찾을 수 없습니다" 그대로), 켜진 프리랜서 ·
    협력사 계정은 읽을 수 있는 주문만 — 없는 번호도 남의 주문과 같은 답(못 읽음)이다.

    Args:
        viewer: 화면을 보는 사람(None 이면 못 읽음).
        ref_id: 링크의 기준 주문 id.
        ref_snapshot: :func:`_batch_load_ref_schedule_snapshot` 결과.

    Returns:
        읽을 수 있으면 True.
    """
    info = ref_snapshot.get(ref_id) if isinstance(ref_id, int) else None
    # 판정이 읽는 칸(id · partner_org_id)만 담은 얇은 대리 — Order 행을 다시 읽지 않는다.
    ref = SimpleNamespace(id=ref_id, partner_org_id=info.get("partner_org_id")) if info is not None else None
    return user_can_read_order(viewer, ref)


def _freelancer_ref_reader(viewer: Any) -> Any:
    """목록 행이 가리키는 다른 주문(기준 일정 · 전달 배정의 기준 실측 주문)을 거를 판정 함수.

    켜진 프리랜서(FCOMM-01 §6.3 겹 3)만 거른다 — 프리랜서가 아니면 None(거르지 않음, 직원 · 협력사 화면은 그대로).
    판정은 정본 ``user_can_read_order`` 다(프리랜서 갈래는 주문 번호만 본다). 없는 번호 · 정수가 아닌 값도 못 읽음
    — 남의 주문과 같은 답이라 존재 여부가 새지 않는다.

    Args:
        viewer: 화면을 보는 사람(None 이면 거르지 않음).

    Returns:
        ``ref_id -> bool`` 함수 또는 None.
    """
    if viewer is None or not is_list_freelancer(viewer):
        return None

    def can_read(ref_id: Any) -> bool:
        if not isinstance(ref_id, int) or isinstance(ref_id, bool):
            return False
        return user_can_read_order(viewer, SimpleNamespace(id=ref_id, partner_org_id=None))

    return can_read


def _short_md(iso_date: Any) -> str:
    """'YYYY-MM-DD' → 'M/D'(0 패딩 없음). 파싱 실패/None 이면 빈 문자열."""
    parsed = parse_iso_date(iso_date)
    return f"{parsed.month}/{parsed.day}" if parsed else ""


def _ref_label(ref_id: Any, customer_name: Any) -> str:
    """드리프트 배지의 기준 주문 표시명 — 고객명이 있으면 이름, 없으면 '#id' 폴백.

    UI 피드백: id 만 보여주면("기준 #4348") 어떤 주문인지 알아보려면 클릭해 열어야
    했다. 이름이 비어있거나 기준 주문을 못 찾은 경우(고아 링크)엔 이름이 아예 없으므로
    옛 id 표기로 안전하게 폴백해 "기준  8/7" 같은 빈칸을 내지 않는다.

    Args:
        ref_id: 기준 주문 id.
        customer_name: 배치 스냅샷에서 읽은 기준 주문 고객명(없으면 None/빈 문자열).

    Returns:
        고객명(공백 trim) 또는 ``#<id>``.
    """
    name = str(customer_name or "").strip()
    return name if name else f"#{ref_id}"


def _evaluate_link_drift(link, ref_snapshot: dict[int, dict[str, Any]], as_visit_date: Any) -> dict:
    """링크 + 기준 주문 스냅샷 → 표시 필드까지 채운 드리프트 dict (목록·주문 상세 공용 SSOT).

    목록(행 배지)과 주문 상세(상단 배너)가 같은 판정·같은 표기를 내도록 여기 한 곳만
    거친다 — 기준일 해석(erp_construction_date → scheduled_date)과 삭제 판정은
    `_batch_load_ref_schedule_snapshot` 이, 상태 판정은 `evaluate_drift` 가 소유한다.

    Args:
        link: `read_link(sd)` 결과(없으면 None → 상태 `none`).
        ref_snapshot: `_batch_load_ref_schedule_snapshot` 결과(해당 ref 가 없어도 됨).
        as_visit_date: 이 AS 건의 현재 방문일(Da).

    Returns:
        `evaluate_drift` 결과 + 표시 전용 파생 필드
        (`ref_customer_name`/`ref_label`/`ref_date_md`/`ref_current_date_md`).
    """
    ref_info = ref_snapshot.get(link.get("ref_order_id")) if link else None
    drift = evaluate_drift(
        link,
        ref_current_date=(ref_info or {}).get("current_date"),
        as_visit_date=as_visit_date,
        ref_missing=bool(link) and (ref_info is None or bool(ref_info.get("missing"))),
    )
    # 배지 렌더용 표시 필드(매크로가 조립) — id 는 ref_order_id 로 그대로 유지된다
    # (액션 버튼·테스트가 소비하는 값이라 표시만 이름으로 바꾸고 데이터는 안 건드린다).
    drift["ref_customer_name"] = (ref_info or {}).get("customer_name") if link else None
    drift["ref_label"] = _ref_label(drift.get("ref_order_id"), drift.get("ref_customer_name"))
    drift["ref_date_md"] = _short_md(drift.get("ref_date"))
    drift["ref_current_date_md"] = _short_md(drift.get("ref_current_date"))
    return drift


def build_schedule_link_drift(structured_data: Any, db: Any, *, viewer: Any) -> dict:
    """단건 주문의 기준 일정 드리프트 (주문 상세 최상단 배너용).

    목록 경로(`apply_schedule_link_drift_fields`)와 동일한 배치 스냅샷·판정 함수를 쓴다 —
    기준일 해석/삭제 판정을 여기서 다시 구현하지 않는다. 링크가 없으면 DB 조회 자체를
    하지 않으므로 AS 가 아닌 주문 상세에는 쿼리 비용이 0이다.

    Args:
        structured_data: 주문 structured_data(dict 가 아니면 링크 없음으로 취급).
        db: SQLAlchemy 세션.
        viewer: 화면을 보는 사람. 기준 주문을 못 읽으면 링크가 없는 것처럼 그린다(T18 R1).

    Returns:
        `_evaluate_link_drift` 결과. 링크가 없으면 `state == 'none'`(템플릿이 렌더 생략).
    """
    sd = _ensure_dict(structured_data) or {}
    link = read_link(sd) if isinstance(sd, dict) else None
    ref_id = link.get("ref_order_id") if link else None
    ref_snapshot = (
        _batch_load_ref_schedule_snapshot({ref_id}, db) if isinstance(ref_id, int) else {}
    )
    if link is not None and not _viewer_can_read_ref(viewer, ref_id, ref_snapshot):
        link, ref_snapshot = None, {}
    return _evaluate_link_drift(link, ref_snapshot, read_as_visit_date(sd))


def _drift_banner_chip(row: Any, drift: dict) -> dict[str, Any]:
    """경고 상태 행 1건 → 배너 점프 칩 데이터(고객명 · id · 옛 기준일 → 새 기준일).

    칩이 부르는 이름은 **그 AS 건 자신의 고객명**이다(기준 주문 고객명이 아니다) —
    배너는 "어느 AS 를 손봐야 하나"를 답해야 하고, 목록에서 눈으로 찾는 단서도 AS 행의
    고객명이다. 기준 주문 쪽 표기는 행 배지(`ref_label`)가 이미 담당한다.

    Args:
        row: 현재 페이지 Order(고객명·id 소유).
        drift: `_evaluate_link_drift` 결과(M/D 표시 파생 필드 포함).

    Returns:
        템플릿이 그대로 배치하는 dict — `order_id`/`customer_name`/`old_md`/`new_md`/`state`.
        고객명이 비어 있으면 빈 문자열(템플릿이 `#id` 만 낸다).
    """
    return {
        "order_id": int(row.id),
        "customer_name": str(getattr(row, "customer_name", "") or "").strip(),
        "old_md": drift.get("ref_date_md") or "",
        "new_md": drift.get("ref_current_date_md") or "",
        "state": drift.get("state"),
    }


def apply_schedule_link_drift_fields(rows, db: Any, *, viewer: Any = None) -> dict[str, Any]:
    """행마다 `schedule_link_drift` 를 부착하고, 상단 배너용 요약을 반환한다.

    렌더된 행 집합에 한정해 기준 주문을 `in_()` 1회 배치 조회한다(전체 미완료 AS
    스캔 없음 — 스펙 §8). 읽기 전용: DB write 없음(`resolved` 자동 갱신은 여기서 하지 않는다).
    배너 칩(누가 영향받았나)도 **이 한 번의 루프**에서 함께 모은다 — 재평가·재조회 없음.

    Args:
        rows: structured_data 가 이미 dict 로 정규화되고 `as_visit_date` 가 채워진
            Order 리스트(`apply_erp_display_fields_to_orders` 이후 호출 전제).
        db: SQLAlchemy 세션.
        viewer: 화면을 보는 사람. 켜진 프리랜서면 못 읽는 기준 주문은 링크가 없는 것처럼 그린다
            (단건 배너 :func:`build_schedule_link_drift` 와 같은 규칙). 그 밖은 거르지 않는다.

    Returns:
        `{"count": 경고 행 총수, "chips": 상한(_DRIFT_BANNER_CHIP_LIMIT)까지의 칩 리스트,
        "overflow": 칩으로 못 낸 나머지 건수}`. 경고가 없으면 count=0(템플릿이 배너 생략).
    """
    can_read = _freelancer_ref_reader(viewer)
    ref_ids = _collect_schedule_link_ref_ids(rows)
    if can_read is not None:
        ref_ids = {ref_id for ref_id in ref_ids if can_read(ref_id)}
    ref_snapshot = _batch_load_ref_schedule_snapshot(ref_ids, db)
    chips: list[dict[str, Any]] = []
    for r in rows:
        link = read_link(r.structured_data)
        if link is not None and can_read is not None and not can_read(link.get("ref_order_id")):
            link = None
        drift = _evaluate_link_drift(link, ref_snapshot, getattr(r, "as_visit_date", None))
        r.schedule_link_drift = drift
        if drift["state"] in _DRIFT_WARN_STATES:
            chips.append(_drift_banner_chip(r, drift))
    return {
        "count": len(chips),
        "chips": chips[:_DRIFT_BANNER_CHIP_LIMIT],
        "overflow": max(len(chips) - _DRIFT_BANNER_CHIP_LIMIT, 0),
    }
