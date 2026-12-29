"""PARTNER-02: 협력사 화면(HTML) — 주문 목록 · 새 주문 등록 · 주문 화면.

공용 레이아웃(내부 메뉴 · 배지 · 알림 스크립트)을 쓰지 않는 단독 화면이다(``partner/layout.html``).
금액 · 원가 · 내부 메모 · 다른 협력사 주문은 보여 주지 않는다 — 주문 화면은 협력사 투영
(:func:`build_partner_order_view`)만 받는다.
스펙: docs/specs/2026-10-08-partner-portal_SPEC.md §5.1 · docs/specs/2026-10-19-partner-foms-mode_SPEC.md §12
"""
from __future__ import annotations

from flask import Blueprint, abort, g, render_template, request, url_for

from db import get_db
from foms.api.files.routes import build_file_download_url, build_file_view_url
from foms.api.wdcalculator.blueprint import load_products
from foms.services.auth.partner_scope import partner_can_read_order, partner_drawing_status, partner_required
from foms.services.order_attachment_permissions import is_partner_original_key
from foms.services.datetime_kst import format_datetime_kst, get_today_kst
from foms.services.files.list_thumb import list_thumb_url, mid_thumb_url
from foms.services.orders.drawing_customer_send import drawing_round_info, round_text
from foms.services.orders.upload_ticket import _file_type as attachment_file_type  # 확장자→image/video/file (첨부 정본과 같은 규칙)
from foms.services.partners import as_intake as as_svc
from foms.services.partners.completion import as_progress_for_partner, construction_photos_for_partner
from foms.services.partners.as_history import as_history_for_partner
from foms.services.partners.channel_push import push_state
from foms.services.partners.measure_ready import drawing_request_state
from foms.services.partners.notices import pending_partner_notices
from foms.services.notices.service import notice_summary, visible_notices
from foms.services.partners.construction_calendar import partner_construction_calendar
from foms.services.partners.drawing_tab import build_partner_drawing_tab
from foms.services.partners.order_delete import partner_delete_open
from foms.services.partners.drawing_confirm import final_drawings_for_partner
from foms.services.partners.history import partner_order_history
from foms.services.partners.item_options import current_options, option_review, pick_lists
from foms.services.partners.items_edit import partner_edit_open
from foms.services.order_hold.partner_listing import CHECK_SORT, picks_check_sort
from foms.services.partners.list_view import SORTS, pick_sort
from foms.services.partners.manager import org_member_choices
from foms.services.partners.price_list import active_price_list
from foms.services.partners.order_list import partner_list_filters, partner_order_board, partner_turn_count
from foms.services.partners.revision import pending_revision_for_partner
from foms.services.partners.shipment_board import partner_shipment_board
from foms.services.partners.statement_partner import order_statements
from foms.services.partners.view import build_partner_order_view, partner_steps
from models import Order, OrderAttachment, PartnerOrg

partner_portal_bp = Blueprint("partner_portal", __name__, url_prefix="/partner")

MAX_PRODUCT_NAMES = 500


# "도면 확인" 탭 정렬 — 기본은 도면 나온 순(목업 2026-10-30). 목록과 같은 sort 인자.
TURN_SORTS = (("drawing", "도면 나온 순"), ("date", "시공일"))


def _org() -> PartnerOrg:
    return get_db().query(PartnerOrg).filter(PartnerOrg.id == g.current_user.partner_org_id).first()


def _item_name(items: list, item_index: int | None) -> str:
    """품목 실측 사진이 묶인 품목 이름(공통 사진이면 빈 문자열)."""
    if item_index is None or not isinstance(items, list) or not 0 <= item_index < len(items):
        return ""
    item = items[item_index]
    return str(item.get("product_name") or "") if isinstance(item, dict) else ""


def _product_names() -> list[str]:
    """제품명 ▾ 목록 — 우리 제품 목록의 **이름만**(단가 · 쿠폰 · 옵션 값은 협력사에게 싣지 않는다, §17)."""
    names: set[str] = set()
    for product in load_products() or []:
        name = str(product.get("name") or "").strip() if isinstance(product, dict) else ""
        if name:
            names.add(name[:100])
    return sorted(names)[:MAX_PRODUCT_NAMES]


def _pick_context(db, org_id: int) -> dict:
    """제품명 ▾ 목록 · 옵션 칸 목록. 협력사 단가표 지금 판이 있으면 그 이름만(금액 없음 — 설계서 2026-11-03-partner-statement
    §5.2), 없으면 옛 방식(우리 제품 목록 이름 · 옵션은 글 칸)."""
    price_list = active_price_list(db, org_id)
    if price_list is None:
        return {"product_names": _product_names(), "option_catalog": None}
    lists = pick_lists(price_list.sheet)
    return {"product_names": {"groups": lists["products"], "tree": lists["tree"]} if lists["products"] else [],
            "option_catalog": lists["options"]}


@partner_portal_bp.context_processor
def _partner_nav():
    """머리 메뉴 "도면 확인 N"(협력사 차례 수) · 공지 안 읽음 수와 확인 안 한 공지(창으로 띄운다). 협력사 화면을 그릴 때만 센다.

    공지는 창 · 배지 요약만 읽는다(:func:`notice_summary` — 목록 본문은 안 읽고, 창에 띄울 최대 5건 본문만).
    """
    user = getattr(g, "current_user", None)
    if user is None or not getattr(user, "partner_org_id", None):
        return {}
    db = get_db()
    summary = notice_summary(db, user)
    return {"partner_turn_count": partner_turn_count(db, user.partner_org_id),
            "partner_notices": _pending_notice_queue(db, user, summary["pending"]),
            "partner_notice_unread": summary["unread"]}


def _pending_notice_queue(db, user, popups: list[dict]) -> list[dict]:
    """공지 창에 띄울 차례 — 기존 협력사 공지(PARTNER_NOTICE) 먼저, 그다음 FOMS 공지사항(POPUP 미확인).

    두 출처는 확인 주소가 다르다(``source``: ``partner`` → /api/partner/notices/<id>/ack, ``notice`` →
    /api/notices/<id>/ack). 새 공지는 사진 주소(``images`` — 설계서 §8)도 싣는다. 설계서 docs/specs/2026-11-02-foms-notices_SPEC.md §3 · §5.
    """
    queue = [{"source": "partner", "id": n["id"], "title": n["title"], "message": n["message"], "images": []}
             for n in pending_partner_notices(db, user)]
    queue += [{"source": "notice", "id": n["id"], "title": n.get("title") or "", "message": n.get("body") or "",
               "by": n.get("created_by_name") or "", "at": n.get("created_at") or "", "images": n.get("images") or []}
              for n in popups]
    return queue


@partner_portal_bp.route("/notices")
@partner_required
def notices():
    """협력사 공지 목록 — FOMS 공지사항 중 우리 회사가 받는 것(고정 먼저 · 최근 순). 펼쳐 읽으면 읽음."""
    items = visible_notices(get_db(), g.current_user)
    current = "unread" if request.args.get("filter") == "unread" else "all"
    return render_template(
        "partner/notices.html",
        org=_org(),
        notices=[n for n in items if not n.get("read")] if current == "unread" else items,
        total=len(items),
        unread=sum(1 for n in items if not n.get("read")),
        filters=(("all", "전체"), ("unread", "안 읽음")),
        current_filter=current,
    )


@partner_portal_bp.route("")
@partner_required
def home():
    db = get_db()
    org = _org()
    members = org_member_choices(db, org.id)
    filters = partner_list_filters(request.args)
    asked = request.args.get("sort")
    sort = CHECK_SORT if picks_check_sort(filters, asked) else pick_sort(asked or ("drawing" if filters["turn"] else None))
    # 휴대폰 홈 = 달력 대시보드, 주문 목록은 '주문' 탭(?view=orders · 거르기 · 정렬 · 검색). 사용자 2026-10-30.
    view = "orders" if (request.args.get("view") == "orders" or any(filters.values()) or request.args.get("sort")) else "home"
    board = partner_order_board(db, org.id, g.current_user.id, filters, {u.id: u.name for u in members}, sort)
    return render_template(
        "partner/home.html",
        org=org,
        me=g.current_user,
        members=members,
        filters=filters,
        # 달력은 걸러 보지 않는 "주문" 첫 화면에만 — 탭(도면 확인 · 완공 · AS) · 칩으로 거르면 달력이 휴대폰
        # 화면을 다 덮어 목록이 바뀐 게 안 보였다(사용자 2026-10-28).
        cal=partner_construction_calendar(db, org.id, request.args.get("cal")) if view == "home" else None,
        view=view,
        cal_url=url_for("partner_portal.home"),
        sort=sort,
        sorts=TURN_SORTS if filters["turn"] else SORTS,
        **board,
    )


@partner_portal_bp.route("/shipments")
@partner_required
def shipments():
    """출고 탭 — 우리 출고 탭의 하루치 출고표를 자기 회사 주문만(읽기만). 사용자 2026-11-12.

    회사는 로그인한 계정의 회사로만 정한다(주소로 바꿀 수 없다). 줄은 서비스가 만든 dict 만 받는다.
    """
    board = partner_shipment_board(get_db(), g.current_user.partner_org_id, request.args.get("date"), get_today_kst())
    return render_template("partner/shipments.html", org=_org(), board=board)


@partner_portal_bp.route("/orders/new")
@partner_required
def new_order():
    return render_template(
        "partner/new_order.html",
        org=_org(),
        me=g.current_user,
        today=get_today_kst().isoformat(),
        steps=partner_steps("DRAWING"),  # 보내면 바로 "도면 작업 중" — 주문 화면과 같은 진행 칸
        **_pick_context(get_db(), g.current_user.partner_org_id),
    )


@partner_portal_bp.route("/orders/<int:order_id>")
@partner_required
def order_detail(order_id: int):
    db = get_db()
    order = db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
    if not partner_can_read_order(g.current_user, order):
        abort(404)
    view = build_partner_order_view(order)
    partner_files, item_photos = _partner_files(db, order, view["items"])
    stage = view["stage_code"]
    # AS 할 일(설계서 2026-11-13-partner-as-intake-edit-push): 진행 중이면 고치기, 시공 뒤면 접수 · 재접수.
    as_mode = as_svc.as_mode(order)
    as_open = as_mode == as_svc.MODE_EDIT
    finals = _final_drawings(order)
    statements = order_statements(db, order.partner_org_id, order.id)
    # 도면 확인 차례(CONFIRM)이고 도면이 확정됐고 아직 제작을 요청하지 않았을 때만 버튼을 연다(서버가 다시 판정한다).
    can_approve = stage == "CONFIRM" and bool(finals) and partner_drawing_status(order.structured_data) == "CONFIRMED"
    # 저희가 보낸 도면을 협력사가 확인(받음) — FOMS 영업 "도면 고객컨펌 완료"와 같은 자리(사용자 2026-10-28).
    can_receive = (stage in ("DRAWING", "CONFIRM") and bool(finals)
                   and (order.structured_data or {}).get("drawing_status") == "TRANSFERRED")
    return render_template(
        "partner/order_detail.html",
        org=_org(),
        view=view,
        partner_files=partner_files,
        item_photos=item_photos,
        can_upload=partner_edit_open(order),
        final_drawings=finals,
        can_approve=can_approve,
        can_receive=can_receive,
        can_revise=stage in ("DRAWING", "CONFIRM") and bool(finals)
        and (order.structured_data or {}).get("drawing_status") in ("TRANSFERRED", "CONFIRMED"),
        can_as=as_mode in (as_svc.MODE_NEW, as_svc.MODE_REINTAKE),
        as_open=as_open,
        as_mode=as_mode,
        as_push=as_svc.push_status(order) if as_open else None,
        drawing_cards=[f for f in finals if f["is_image"]],
        drawing_files=[f for f in finals if not f["is_image"]],
        drawing_round=_drawing_round(order),
        revision_pending=pending_revision_for_partner(order) if stage in ("DRAWING", "CONFIRM") else None,
        drawing_tab=_drawing_tab(order, finals, can_receive, can_approve),
        history=partner_order_history(db, order),
        active_tab="drawing" if (can_approve or can_receive) else "order",
        manager_choices=org_member_choices(db, order.partner_org_id),
        channel_push=push_state(order),
        drawing_request=drawing_request_state(order),
        measure_file_count=_measurement_push_count(db, order.id),
        # 확정 뒤에도 읽기로 보인다 — 우리 CS 가 확정 옵션을 고친 이유(설계서 2026-11-11-partner-confirmed-option-fix §2.4)
        option_review=option_review(db, order) if finals else None,
        statements=statements,
        # 주문 지우기(2026-11-04) — "이대로 만들어 주세요" 전 · 발행 명세서 없음(서버가 다시 본다).
        can_delete=partner_delete_open(order) and not statements,
        **(dict(_pick_context(db, order.partner_org_id), item_options=current_options(db, order.id))
           if view["items_editable"] else {"product_names": [], "option_catalog": None, "item_options": {}}),
        **_completion_context(db, order, stage),
    )


def _measurement_push_count(db, order_id: int) -> int:
    """영발 PUSH에 실릴 실측 첨부 수. 저장 키가 있는 measurement만. 없으면 글만 나간다."""
    return (
        db.query(OrderAttachment)
        .filter(
            OrderAttachment.order_id == order_id,
            OrderAttachment.category == "measurement",
            OrderAttachment.storage_key.isnot(None),
            OrderAttachment.storage_key != "",
        )
        .count()
    )


def _final_drawings(order: Order) -> list[dict]:
    """최종 도면 — 그림은 고객 공유 화면과 같은 갤러리 카드(``url`` · ``label`` · ``download_url``), 그 밖은 파일 줄."""
    rows = []
    for f in final_drawings_for_partner(order):
        no = f["no"]  # 우리 ERP 도면 번호(걸러진 줄이 있어도 다시 세지 않는다)
        name = f.get("filename") or f.get("key", "").rsplit("/", 1)[-1]
        rows.append({
            "key": f["key"],  # "도면 확인했어요" 때 진행할 도면 고르기(설계서 2026-11-09)
            "filename": name,
            "no": no,  # 공통 첨부 도면 썸네일 밑 "1번"(사용자 11-05)
            "label": f"{no}번 · {name}",  # 우리 도면 작업실처럼 번호로 부른다(수정 요청 때 "2번 도면")
            "url": build_file_view_url(f["key"]),
            # 파일 탭 '도면' 72x72 칸 <img src> 전용 작은 그림(SPEC 2026-11-19). 도면 탭 16:9 큰 카드는 url(원본).
            "thumb_url": list_thumb_url(f["key"]) or build_file_view_url(f["key"]),
            "download_url": build_file_download_url(f["key"]),
            "is_image": attachment_file_type(name) == "image",
        })
    return rows


def _drawing_tab(order: Order, finals: list[dict], can_receive: bool, can_approve: bool) -> dict:
    """도면 탭 차례 띠 · 단계 · 주고받은 기록(우리 도면 작업실 휴대폰 화면 모양). 참고 사진 주소는 여기서 key 로."""
    tab = build_partner_drawing_tab(order, finals, can_receive=can_receive, can_approve=can_approve)
    for event in tab["thread"]:
        for ref in event["refs"]:
            ref["url"] = build_file_view_url(ref["key"])
            # 56x56 칸 <img src> 전용 작은 그림 — 확대 창(data-foms-lightbox-src)은 url(원본).
            ref["thumb_url"] = list_thumb_url(ref["key"]) or ref["url"]
    return tab


def _drawing_round(order: Order) -> str:
    """도면 탭 제목 옆 "2차 · 10-20 14:05 올라옴"(올린 적이 없으면 빈 문자열)."""
    info = drawing_round_info(order.structured_data or {})
    if not info.round:
        return ""
    at = format_datetime_kst(info.round_at, "%m-%d %H:%M") if info.round_at else None
    return f"{round_text(info.round)} · {at} 올라옴" if at else round_text(info.round)


def _partner_files(db, order: Order, items: list) -> tuple[list[dict], dict[int, list[dict]]]:
    """협력사가 낸 파일(공통 첨부 목록)과 품목별 실측 사진(품목 카드). 우리 작업 파일은 넣지 않는다."""
    rows = (
        db.query(OrderAttachment)
        .filter(OrderAttachment.order_id == order.id)
        .order_by(OrderAttachment.id)
        .all()
    )
    files: list[dict] = []
    by_item: dict[int, list[dict]] = {}
    for a in rows:
        if not is_partner_original_key(a.storage_key):
            continue
        entry = {
            "filename": a.filename,
            "id": a.id,
            "item_index": a.item_index,
            # 제품 연결 · 해제는 협력사가 보낸 실측 사진만(5-3, partner_api.link_attachment 와 같은 판정).
            "linkable": a.category == "measurement",
            "kind": "초안 도면" if "/partner_draft/" in (a.storage_key or "") else "실측 사진",
            "item_name": _item_name(items, a.item_index),
            "url": build_file_view_url(a.storage_key),
            # 40 · 72px 칸 <img src> — 320px 작은 그림 길이 먼저(SPEC 2026-11-19 — 옛 300px thumb_ 는 투명 칸 검정 ·
            # 누운 사진 · no-store). 만들 수 없는 key 면 옛 썸네일 · 원본. 확대 창은 url(원본).
            "thumb_url": list_thumb_url(a.storage_key) or build_file_view_url(a.thumbnail_key or a.storage_key),
            "is_image": (a.file_type or "") == "image",
        }
        files.append(entry)
        if entry["item_name"]:
            by_item.setdefault(a.item_index, []).append(entry)
    return files, by_item


def _with_urls(photos: list[dict]) -> list[dict]:
    """서비스가 돌려준 key 로 보기 주소를 붙인다(주소 만들기는 웹 층 몫 — 층 의존 규칙).

    완공 · AS 사진 칸(정사각 120px~ · 폰 두 칸 약 175px)의 ``thumb_url`` = 640 중간 크기 그림 길(SPEC
    2026-11-20-mid-size-image — 320 은 2배 화면에 모자람, 30일 캐시). 만들 수 없는 key 면 옛 썸네일 · 원본.
    확대 창(``data-foms-lightbox-src``)은 ``url``(원본).
    """
    return [
        {**p, "url": build_file_view_url(p["storage_key"]),
         "thumb_url": mid_thumb_url(p["storage_key"]) or build_file_view_url(p["thumbnail_key"])}
        for p in photos
    ]


def _completion_context(db, order: Order, stage: str) -> dict:
    """완공 사진 탭(시공이 시작된 뒤만) · AS 진행 상황. 설계서 2026-10-19 §3.6."""
    show = as_svc.stage_allows_as(stage, order.structured_data)  # AS 접수와 같은 판정(N10 · 검수 E2-3)
    progress = as_progress_for_partner(db, order) if show else None
    if progress is not None:
        progress = {**progress, "photos": _with_urls(progress["photos"])}
    # AS 내역 — 건마다 접수 내역 · 완료 내역(사용자 2026-11-13). 첫 칸이 진행 중인 건이면 위 진행 칸이 그 건을 그린다.
    history = [{**c, "reception_photos": _with_urls(c["reception_photos"]), "work_photos": _with_urls(c["work_photos"])}
               for c in as_history_for_partner(db, order)] if show else []
    return {
        "show_completion": show,
        "construction_photos": _with_urls(construction_photos_for_partner(db, order)) if show else [],
        "as_progress": progress,
        "as_current": history[0] if history and history[0]["is_open"] else None,
        "as_closed": [c for c in history if not c["is_open"]],
    }
