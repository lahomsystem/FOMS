"""
ERP 시공 대시보드 페이지 (ERP-SLIM-10)
erp.py에서 분리: /erp/construction/dashboard
"""

import time
from typing import Any

from flask import Blueprint, g, make_response, render_template, request

from foms.web.auth import login_required
from db import get_db
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.common.dashboard_cache import (
    KEY_VERSION,
    TTL_ATTACHMENT_COUNT_MAP,
    TTL_SUMMARY_COUNTS,
    build_dashboard_cache_key,
    format_slice_observations,
    get_or_compute_dashboard_slice,
)
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers, phase
from foms.services.common.erp_shell_http import apply_erp_shell_fragment_headers, wants_erp_shell_tab_body
from foms.services.common.partner_order_filter import partner_filter_value, partner_order_clause
from foms.services.erp_permissions import (
    build_mine_sql_filter,
    mine_membership_clause,
    can_act_construction,
    can_edit_erp,
    is_order_related_to_user,
)
from foms.services.erp_policy import STAGE_LABELS
from foms.services.orders.construction_dates import attach_remaining_construction_notes
from foms.services.orders.item_construction_view import annotate_split_rows, split_production_candidate_ids
from foms.services.partners.schedule_request import pending_request_ids_by_date
from foms.services.orders.schedule_row_kind import as_hides_main_flow, is_as_status
from foms.services.orders.team_labels import TEAM_LABELS
# namespace surface 계약(pin): 라우트 본문 미사용이어도 erp_display 재export 유지
from foms.services.erp_display import (
    _ensure_dict,  # noqa: F401  # 시험이 모듈 속성으로 꺼내 쓴다
    _erp_get_stage,  # noqa: F401  # 시험이 모듈 속성으로 꺼내 쓴다
    _erp_has_media,  # noqa: F401  # 시험이 모듈 속성으로 꺼내 쓴다
    _erp_alerts,  # noqa: F401  # 시험이 모듈 속성으로 꺼내 쓴다
    self_measurement_four_checks_done,  # noqa: F401  # 시험이 모듈 속성으로 꺼내 쓴다
)
from foms.services.construction_dashboard_filters import parse_construction_dashboard_filters
from foms.services.construction_dashboard_display import (
    enrich_construction_mobile_rows,
    build_construction_row_dtos,
)
from foms.services.construction.pc_list_wait import mark_wish_dates, scheduled_wait_ids, wish_dates_for
from foms.services.construction_read_model import (
    CONSTRUCTION_BROWSE_CAP,
    CONSTRUCTION_DASHBOARD_PAGE_SIZE,
    CONSTRUCTION_SEARCH_CAP,
    apply_construction_search_filter,
    apply_construction_list_scope_filter,
    build_construction_process_steps,
    compute_construction_summary_blob,
    fetch_construction_attachment_counts,
    list_sort_for_stage,
    paginate_construction_orders,
)
from foms.services.construction.as_visit_drawings import attach_as_drawings
from foms.services.construction.phone_home import AFTER_PHOTOS_REQUIRED, build_day_cards, build_phone_home
from foms.services.construction.split_lists import attach_list_split
from foms.services.construction.split_visit import arrange_drawings, attach_split, keep_other_rounds
from foms.services.installer_pay.home_card import home_pay_card
from foms.services.construction.my_drawings import other_people_drawing_views
from foms.services.install_checklist.views import attach_lists
from foms.services.production.inspect_photo_field import attach_card_photos
from foms.services.construction.tablet_first import _DayRow, build_tablet_first, parse_day
from foms.services.construction.tablet_view import (
    annotate_rows,
    build_detail,
    mark_wish_rows,
    build_undated,
    day_label,
    day_row_kinds,
    resolve_focus_day,
    tablet_mode,
)
from foms.services.feature_flags import (
    is_first_visit_phone,
    is_mobile_v2_shell,
    resolve_shell_variant_cached,
    wants_coarse_pointer_surfaces,
    wants_wide_only_surfaces,
    wants_wide_viewport_surfaces,
)
from foms.services.construction.as_visit_done import build_as_done_view
from foms.services.construction.done_photos import build_done_photos
from foms.services.construction.undo_screen import attach_undo, failed_today
from foms.services.datetime_kst import get_today_kst
from models import Order

erp_construction_page_bp = Blueprint("erp_construction_page", __name__, url_prefix="/erp")


#: 나눠 시공 생산 단계 주문이 들 수 있는 단계 칩 — 그 줄의 표시 단계는 시공대기 · 시공중이다.
_SPLIT_STAGE_CHIPS = ("", "시공대기", "시공중")


def _phone_mode(*, phone: bool, focus_order_id: Any, q: str, stage: str, view: str) -> str:
    """폰 시공 탭 화면(설계서 2026-12-09 §1 · §3 S2 · S3): ``home`` 첫 화면 · ``site`` 현장 상세 · ``''`` 옛 목록.

    폰(모바일 셸 + 터치 + 992 미만 창)이 아니거나 ``?view=list`` 면 늘 옛 목록이다. 찾기(``q``) · 단계 칩도 옛 목록.
    """
    if not phone or view == "list":
        return ""
    if focus_order_id:
        return "site"
    if (q or "").strip() or stage:
        return ""
    return "home"


def _phone_site(db: Any, focus: Any, date_arg: Any, user: Any = None) -> dict | None:
    """현장 상세 카드 하나 — 첫 화면 카드와 같은 ``build_day_cards`` 값(날짜 없는 옛 링크는 그 집 시공일, 쿼리 많아야 1번).

    AS 접수 여부 · 날짜 글(``day_label``)도 카드가 이미 든다. 카드 단계가 빈 글인 주문은
    None — 상세를 그리지 않고 옛 목록의 빈 화면으로 간다. 생산 전 단계(접수 · 도면 등)는 "도면 대기" 카드라 상세가 뜨고 시작은 막힌다.
    """
    day = parse_day(date_arg) or resolve_focus_day(db, focus.id, is_as=as_hides_main_flow(focus),
                                                   as_status=is_as_status(focus)) or ""
    # 줄 종류는 첫 화면과 같게 그날 일정 줄로 정한다(본 흐름이 열린 AS 접수 집의 AS 방문 날 — #2208). 줄이 없으면 주문 상태로.
    kinds = day_row_kinds(db, focus.id, day)
    has_cons, has_as = kinds if kinds else (not as_hides_main_flow(focus), as_hides_main_flow(focus))
    # 협력사 희망일 줄인가 — 첫 화면 줄과 같은 판정(우리 시공일 줄이 없고 희망일이 그 날). 쿼리 1번.
    wish = bool(day) and not kinds and has_cons and pending_request_ids_by_date(db.query(Order).filter(Order.id == focus.id), [day]).get(focus.id) == day
    row = _DayRow(focus, day, has_cons=has_cons, has_as=has_as, is_wish=wish)
    site = build_day_cards([row], day=day)[0]
    attach_split(db, [site], [row], user=user, day=day, today=get_today_kst(), photos_needed=AFTER_PHOTOS_REQUIRED)  # 분할시공 차수
    attach_undo([site], [focus], user, get_today_kst())  # 마지막에 누른 처리의 취소 단추
    attach_as_drawings(db, [site], [row])  # AS 방문 상세 — 도면 탭 맨 앞에 AS 도면(쿼리 많아야 1번)
    attach_card_photos(db, [site], [row], user)  # 도면 탭 — 공장 검수 사진(쿼리 1번)
    attach_lists([site], [focus], user, day)  # 시공 체크리스트(쿼리 없음)
    site["day"] = day  # 시공팀 도면 거르기가 보는 날
    return site if site.get("stage") else None


def _split_ids(query: Any, cons_tablet: dict[str, Any], focus_order_id: Any, phone_mode: str = "") -> list[int]:
    """PC · 폰 목록 · 숫자판에 더할 나눠 시공 생산 단계 주문 번호(2단계, 쿼리 1번). 태블릿 가로 화면은 첫 화면 ·
    상세가 생산 단계 집을 따로 실으므로(``keep_production``), 한 집 보기(``focus_order``)는 목록을 안 읽으므로 묻지 않는다.
    폰 첫 화면(``phone_mode``)도 50줄 목록을 읽지 않으므로 묻지 않는다."""
    if cons_tablet.get("mode") or focus_order_id or phone_mode:
        return []
    return split_production_candidate_ids(query)


@erp_construction_page_bp.route("/construction/dashboard")
@login_required
def erp_construction_dashboard():
    """시공 대시보드"""
    db = get_db()
    user = getattr(g, "current_user", None)
    is_admin = user and user.role == "ADMIN"

    _cf = parse_construction_dashboard_filters(request, user)
    f_stage = _cf.stage
    f_q = _cf.q
    focus_order_id = _cf.focus_order_id
    mine_only = _cf.mine_only

    partner_org = partner_filter_value(request)
    query = db.query(Order).filter(Order.dashboard_active_filter(days=60), Order.is_erp_order.is_(True),
                                   partner_order_clause(partner_org))

    if mine_only and user:
        mine_conds = build_mine_sql_filter(user)
        if mine_conds:
            query = query.filter(mine_membership_clause(mine_conds, scope_conds=[query.whereclause]))
        else:
            query = query.filter(Order.id == -1)

    # 태블릿 가로 시공 탭(설계서 tablet-production-ui §13): 첫 화면 = 날짜 버튼 + 시공자 묶음(쿼리 A · B),
    # 상세(?focus_order=) = 3분할 왼쪽을 그날 · 그 시공자 집으로. 폰 · PC · 코호트 밖은 mode '' — 지금 그대로.
    current_user = getattr(g, "current_user", None)
    shell_variant = resolve_shell_variant_cached(current_user.id if current_user else None)
    mobile_v2_active = is_mobile_v2_shell(shell_variant)
    cons_tablet: dict[str, Any] = {"mode": tablet_mode(
        mobile_v2=mobile_v2_active, coarse=wants_coarse_pointer_surfaces(), wide=wants_wide_only_surfaces(),
        focus_order_id=focus_order_id, q=f_q, undated=request.args.get("undated") == "1")}
    # 폰 시공 탭(설계서 2026-12-09): 첫 화면 = 주간 띠 · 오늘 고리 · 시간순 카드, ?focus_order= = 현장 상세, ?view=list = 옛 목록.
    # 폰(터치 + 좁은 창, 쿠키가 없는 첫 방문은 기기 이름)으로 확인될 때만 — PC · 태블릿 가로면 '' 라 응답이 지금 그대로다.
    phone_mode = _phone_mode(phone=mobile_v2_active and (not wants_wide_viewport_surfaces() or is_first_visit_phone(request)),
                             focus_order_id=focus_order_id, q=f_q, stage=f_stage, view=(request.args.get("view") or "").strip())
    if phone_mode:  # 태블릿 세로(좁은 창)도 폰 화면을 그린다 — 태블릿 가로 화면은 좁은 창에서 그리지 않는다
        cons_tablet["mode"] = ""
    cons_phone: dict[str, Any] = {"mode": phone_mode, "hide_fab": bool(_cf.is_construction)}

    # 나눠 시공하는 생산 단계 주문(남은 제품 · 오늘 이후 시공일) — 숫자판 · 목록(단계 미선택 · 시공대기 · 시공중 칩)에 같이 든다.
    split_ids = _split_ids(query, cons_tablet, focus_order_id, phone_mode)

    # 요약(KPI/step_stats)은 위 ``query`` 만 읽는다. 그 query 는 mine_only 일 때만 사용자
    # 조건을 얹으므로, 공용(mine=False) 결과는 누가 열어도 값이 같다. 그런데도 키에 uid/role 을
    # 넣으면 같은 숫자를 사용자 수만큼 따로 계산·저장하게 되어(캐시 미스 = 60일 주문 전량 순회
    # ≈ 88ms 실측) 만료 직후 사용자마다 그 비용을 다시 떠안았다. 공용 결과는 키를 공유한다.
    _summary_fp: dict[str, Any] = {
        # 스캔 스코프가 바뀌면 숫자의 의미도 바뀐다 — 구 스코프로 계산된 캐시 값을
        # 그대로 이어 쓰지 않도록 키에 스코프 표식을 남긴다(배포 즉시 자연 무효화).
        "v": KEY_VERSION,
        "scope": "construction_stage",
        "mine": bool(mine_only),
        "partner_org": partner_org,
    }
    if mine_only:
        _summary_fp["uid"] = user.id if user else None
        _summary_fp["role"] = getattr(user, "role", None) if user else None
        # 켜진 프리랜서(FCOMM-01)는 mine 이 늘 켜지고 "내 것"이 연결 표다 — 지정 직후 이름 판정 캐시를 받지 않게 표시.
        if is_list_freelancer(user):
            _summary_fp["freelancer"] = True
    if split_ids:  # 더한 주문이 바뀌면 숫자도 바뀐다(없으면 키는 지금과 같다)
        _summary_fp["split"] = sorted(split_ids)
    _summary_key = build_dashboard_cache_key("construction", "summary_counts", _summary_fp)
    # 숫자판(긴급 발주·시공 D-3·단계별 건수)은 시공 대시보드의 것이므로 시공 표시단계
    # 주문만 센다. 목록과 같은 스코프(apply_construction_list_scope_filter)를 써서
    # "위 숫자와 아래 목록이 다른 모집단" 이던 어긋남도 함께 사라진다.
    _summary_query = apply_construction_list_scope_filter(query, "", split_ids)
    with phase("summary_slice"):
        _summary_blob = get_or_compute_dashboard_slice(
            _summary_key,
            TTL_SUMMARY_COUNTS,
            # 더한 주문이 없으면 지금과 같은 부름(인자 하나) — 숫자판 계약 시험이 이 꼴을 본다.
            (lambda: compute_construction_summary_blob(_summary_query, split_ids)) if split_ids
            else (lambda: compute_construction_summary_blob(_summary_query)),
            page="construction",
            slice_name="summary_counts",
        )
    step_stats = _summary_blob["step_stats"]
    kpis = _summary_blob["kpis"]

    page = request.args.get("page", 1, type=int)
    per_page = CONSTRUCTION_DASHBOARD_PAGE_SIZE
    total_pages = 0
    total_orders = 0
    orders: list[Order] = []
    pc_wait_ids: list[int] = []

    if focus_order_id:
        focus = (
            db.query(Order)
            .filter(
                Order.id == focus_order_id,
                partner_order_clause(partner_org),
                Order.active_filter(),
                Order.is_erp_order.is_(True),
            )
            .first()
        )
        orders = (
            [focus]
            if focus
            and (not mine_only or is_order_related_to_user(focus, user))
            else []
        )
        total_orders = len(orders)
        total_pages = 1
        page = 1
    elif f_q:
        # 검색도 시공 단계로 선스코프(전 단계) 후 검색 — 페이지네이션이 시공 주문 위에서 동작.
        list_query = apply_construction_list_scope_filter(query, f_stage, split_ids)
        list_query = apply_construction_search_filter(list_query, f_q)
        with phase("list_query"):
            page, total_pages, total_orders, orders = paginate_construction_orders(
                list_query,
                page=page,
                per_page=per_page,
                total_cap=CONSTRUCTION_SEARCH_CAP,
                **list_sort_for_stage(f_stage, _cf.sort, _cf.sort_dir),
            )
    elif phone_mode == "home":  # 폰 첫 화면은 50줄 목록 대신 그날 카드만 읽는다(아래 build_phone_home)
        pass
    elif cons_tablet["mode"] != "undated":  # 날짜 미정(§13.10 a51)은 아래에서 목록을 그 집들로 바꾸므로 50건 목록을 받지 않는다
        # 브라우즈 기본 뷰: 단계 미선택 시 전 시공 단계(대기+중+완료)로 SQL 선스코프 →
        # 페이지네이션이 시공 주문 위에서 동작(전체 60일 활성 리스트 newest-N에 시공 주문이
        # 없어 board가 0건 되던 회귀의 근본 차단). 단계 칩 선택 시 해당 단계로 좁혀진다.
        # PC 목록(단계 칩 없음): 시공일 · 협력사 희망일이 잡힌 생산 전 · 생산 단계 집도 싣는다(사장님 12-17, pc_list_wait).
        if not cons_tablet["mode"] and not phone_mode and not f_stage:
            pc_wait_ids = scheduled_wait_ids(query, get_today_kst())
        list_query = apply_construction_list_scope_filter(query, f_stage, sorted(set(split_ids) | set(pc_wait_ids)))
        with phase("list_query"):
            page, total_pages, total_orders, orders = paginate_construction_orders(
                list_query,
                page=page,
                per_page=per_page,
                total_cap=CONSTRUCTION_BROWSE_CAP,
                **list_sort_for_stage(f_stage, _cf.sort, _cf.sort_dir),
            )

    if cons_tablet["mode"] == "first":
        with phase("tablet_first"):
            cons_tablet["first"] = build_tablet_first(
                db, user=user, mine_only=mine_only, partner_org=partner_org, selected=request.args.get("date"),
                worker=request.args.get("worker"), is_freelancer=is_list_freelancer(user))
    elif cons_tablet["mode"] == "detail" and orders:
        with phase("tablet_detail"):
            cons_tablet["detail"] = build_detail(
                db, focus=orders[0], user=user, mine_only=mine_only, partner_org=partner_org,
                date_arg=request.args.get("date"), worker_arg=request.args.get("worker"))
        orders = cons_tablet["detail"]["orders"]
        total_orders = len(orders)
    elif cons_tablet["mode"] == "undated":
        cons_tablet["detail"] = build_undated(db, user=user, mine_only=mine_only, partner_org=partner_org,
                                              date_arg=request.args.get("date"), worker_arg=request.args.get("worker"))
        orders = cons_tablet["detail"]["orders"]
        total_orders = len(orders)
    elif phone_mode == "home":
        with phase("phone_home"):
            cons_phone["home"] = build_phone_home(db, user=user, mine_only=mine_only, partner_org=partner_org,
                                                  selected=request.args.get("date"))
        if cons_phone["home"]["is_today"]:  # 오늘 시공 불가로 다른 날에 옮긴 집 — 잘못 눌렀으면 취소(12-22)
            cons_phone["failed_today"] = failed_today(db, user, get_today_kst(), [c["id"] for c in cons_phone["home"]["cards"]])
        cons_phone["pay_card"] = home_pay_card(db, user)  # 계정이 붙은 기사님만(없으면 None · 실패해도 홈은 그대로)
    elif phone_mode == "site" and orders:
        with phase("phone_site"):
            cons_phone["site"] = _phone_site(db, orders[0], request.args.get("date"), user)
            if cons_phone["site"] and cons_phone["site"].get("as_visit"):  # AS 방문 상세 — 'AS 처리' 값 + 떠 있는 + 단추 숨김
                cons_phone["site"]["as_done"] = build_as_done_view(
                    orders[0], user, get_today_kst().isoformat(), can_act=can_act_construction(user), db=db)
                cons_phone["hide_fab"] = True
            elif cons_phone["site"] and cons_phone["site"].get("phase") == "done":  # 시공완료 — 올린 사진(12-22)
                cons_phone["site"]["done_photos"] = build_done_photos(db, orders[0])
                cons_phone["hide_fab"] = True  # 떠 있는 + 단추가 [사진 다시 올리기]를 가린다
            cons_phone["hide_fab"] = cons_phone.get("hide_fab") or bool((cons_phone["site"] or {}).get("split_wait"))  # 시작하는 날 글도 가린다
            if cons_phone["site"] and getattr(user, "team", None) == "CONSTRUCTION":  # 시공팀은 그날 내 품목 도면만(12-14)
                cons_phone["site_hidden_views"] = keep_other_rounds(cons_phone["site"], orders[0], other_people_drawing_views(orders[0], user, cons_phone["site"].get("day") or ""))

    # 첨부 개수는 주문 id 집합에만 의존한다(fetch_construction_attachment_counts 는 ids 로만
    # 집계). uid/mine/stage/q/page 는 그 ids 를 **고르는** 축일 뿐이라 키에 함께 넣으면
    # 같은 주문 묶음을 화면·사용자별로 다시 집계한다. 결과를 결정하는 축(ids)만 키로 쓴다.
    _att_fp = {
        "v": KEY_VERSION,
        "ids": sorted(o.id for o in orders),
    }
    _att_key = build_dashboard_cache_key("construction", "attachment_counts", _att_fp)

    def _compute_att_counts() -> dict[str, int]:
        raw = fetch_construction_attachment_counts(db, orders)
        return {str(k): int(v) for k, v in raw.items()}

    with phase("attachment_slice"):
        _att_blob = get_or_compute_dashboard_slice(
            _att_key,
            TTL_ATTACHMENT_COUNT_MAP,
            _compute_att_counts,
            page="construction",
            slice_name="attachment_counts",
        )
    att_counts = {int(k): int(v) for k, v in (_att_blob or {}).items()}

    with phase("row_dtos"):
        # 단계 칩 + 나눠 시공 줄: 생산 단계 줄의 표시 단계는 annotate_split_rows 뒤에 정해지므로 칩 거르기를 그 뒤로 미룬다.
        _late_chip = bool(split_ids) and f_stage in _SPLIT_STAGE_CHIPS[1:]
        enriched = build_construction_row_dtos(orders, att_counts, "" if _late_chip else f_stage,
                                               keep_production=bool(cons_tablet["mode"]) or phone_mode == "site",
                                               wait_ids=pc_wait_ids)
        if not cons_tablet["mode"] and not phone_mode:  # PC 시공일 칸 — 우리 시공일 없이 협력사 희망일만 있는 집
            mark_wish_dates(enriched, wish_dates_for(orders))
        elif cons_tablet["mode"] == "detail":  # 태블릿 상세 왼쪽 목록 — 희망 시간 + '협력사 희망' 알약
            mark_wish_rows(enriched, orders)
        annotate_rows(enriched)
        # 나눠 시공 줄(2단계): 생산 단계 줄 단추 · "생산 · 부분 시공" · "부분 시공 · 남은 11/17" · 완료 창이 고를 날.
        annotate_split_rows(enriched, visit_date=(cons_tablet.get("detail") or {}).get("date") or None)
        if _late_chip:
            enriched = [row for row in enriched if row.get("stage") == f_stage]
        attach_undo(enriched, orders, user, get_today_kst())  # 마지막에 누른 처리의 취소 단추(쿼리 없음)
        attach_remaining_construction_notes(enriched)  # [시공 완료] 확인 창의 "남은 시공" 한 줄

    if f_q or focus_order_id:
        step_stats = {
            "시공대기": {"count": 0, "overdue": 0, "imminent": 0},
            "시공중": {"count": 0, "overdue": 0, "imminent": 0},
            "시공완료": {"count": 0, "overdue": 0, "imminent": 0},
        }
        for item in enriched:
            stage_name = item.get("stage")
            if stage_name in step_stats:
                step_stats[stage_name]["count"] += 1
                alerts = item.get("alerts") or {}
                if alerts.get("construction_d3"):
                    step_stats[stage_name]["imminent"] += 1

    process_steps = build_construction_process_steps(step_stats)

    with phase("mobile_enrich"):
        enrich_construction_mobile_rows(enriched, db, mobile_v2_active=mobile_v2_active, drawing_only=True)
    if not phone_mode:  # PC 목록 · 태블릿 작업 화면의 분할시공 표시. 도면 그림을 붙인 뒤에 차례를 바꾼다
        attach_list_split(enriched, orders)
    if cons_phone.get("site"):  # 현장 상세 도면 탭 — 위에서 실은 전달본 도면 미리보기(시공팀은 도면만)
        _focus_row = next((r for r in enriched if r.get("id") == cons_phone["site"]["id"]), {})
        _hidden = cons_phone.get("site_hidden_views") or set()
        cons_phone["site_drawings"] = arrange_drawings(cons_phone["site"], orders[0], list(cons_phone["site"].get("as_drawings") or []) + [  # AS 방문 집은 AS 도면이 맨 앞
            {"url": it["view"], "thumb": it["thumb"], "title": it["label"]}
            for it in (_focus_row.get("attachment_preview_items") or []) if it["view"] not in _hidden])
    # detail_payload eager 조립 제거: 템플릿 preload가 lazy fetch(/api/orders/<id>/
    # detail-payload)로 전환되어 이 서버측 계산은 미사용이다(매 요청 50행 낭비 + fragment 174KB).

    template_name = (
        "construction/partials/dashboard_fragment.html"
        if wants_erp_shell_tab_body(request)
        else "construction/dashboard.html"
    )
    _t0 = time.perf_counter()
    response = make_response(
        render_template(
            template_name,
            orders=enriched,
            kpis=kpis,
            process_steps=process_steps,
            filters={"stage": f_stage, "q": f_q, "sort": _cf.sort, "dir": _cf.sort_dir},
            team_labels=TEAM_LABELS,
            stage_labels=STAGE_LABELS,
            is_admin=is_admin,
            can_edit_erp=can_edit_erp(user),
            # C-D1: 시공 액션 버튼(시작·완료 준비·완료·시공 불가)은 서버 데코레이터
            # (erp_construction_edit_required)와 **같은 함수**로 판정한다 — CS·영업팀도
            # 서버가 200 을 주므로 버튼이 보여야 한다(막다른 길 0).
            can_act_construction=can_act_construction(user),
            erp_mine_only=mine_only,
            page=page,
            per_page=per_page,
            total_pages=total_pages,
            total_orders=total_orders,
            today_iso=get_today_kst().isoformat(),
            cons_tablet=cons_tablet,
            cons_day_label=day_label,
            cons_phone=cons_phone,
            site=cons_phone.get("site"),
            site_drawings=cons_phone.get("site_drawings") or [],
        )
    )
    apply_ept_b7_render_headers(
        response,
        route_id="erp_construction_dashboard",
        render_ms=(time.perf_counter() - _t0) * 1000,
    )
    # 슬라이스 진단: 이번 요청이 어떤 read-model 조각을 hit/miss 했고 재계산에 몇 ms 를
    # 썼는지. render_ms 는 템플릿 시간만 담아 "캐시 만료 순간의 재계산 비용"이 안 보였다.
    _slice_obs = format_slice_observations()
    if _slice_obs:
        response.headers["X-FOMS-DASH-SLICES"] = _slice_obs
    apply_erp_shell_fragment_headers(response, request)
    return response
