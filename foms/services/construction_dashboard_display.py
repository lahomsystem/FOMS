"""Display helpers for ERP construction dashboard mobile queue cards."""

from __future__ import annotations

from typing import Any

from foms.api.files import build_file_view_url
from foms.services.drawing_confirm_cleanup import exclude_superseded_drawing_rows
from foms.services.feature_flags import env_bool_or_mobile_v2
from foms.services.files.list_thumb import list_thumb_url as _list_thumb_url  # 작은 칸 = 320px 작은 그림 길
from foms.services.erp_display import (
    _ensure_dict,
    _erp_alerts,
    _erp_has_media,
    self_measurement_four_checks_done,
)
from foms.services.construction_workmode_fields import _workmode_display_fields  # noqa: F401 — 밖에서 이 이름으로도 부른다
from foms.services.erp_mobile_order_display import resolve_manager_phone_for_queue
from foms.services.estimate_service import build_measurement_manager_phone_map
from foms.services.orders.as_open_label import as_view_flags
from foms.services.orders.board_state_display import construction_display_stage as _display_stage_for_order
from foms.services.orders.erp_policy_constants import STAGE_NAME_TO_CODE
from foms.services.orders.item_construction_view import production_split_listed
from foms.services.orders.manager_names import manager_label_from_parties
from foms.services.orders.remake_state import card_view as remake_card_view
from foms.services.orders.schedule_row_kind import row_is_as
from models import OrderAttachment

__all__ = [
    "construction_stage_badge_modifier",
    "construction_thumb_enabled",
    "enrich_construction_mobile_rows",
    "build_construction_preview_attachments_map",
    "build_construction_row_dtos",
]

#: 생산에 아직 안 넘어간 단계(주문접수 · 실측 · 도면 · 고객컨펌 — 이름 · 코드 둘 다, 옛 주문은 이름으로 적혀 있다).
#: 출고팀이 시공일을 잡았으면 여기 머문 집도 시공 화면에 "도면 대기"로 보인다(사장님 2026-12-17).
DRAWING_WAIT_STAGE_CODES: tuple[str, ...] = tuple(
    v for name in ("주문접수", "실측", "도면", "고객컨펌") for v in (name, STAGE_NAME_TO_CODE[name]))
DRAWING_WAIT_LABEL = "도면 대기"
#: 그 가운데 실측 전(주문접수 · 실측)에 머문 집은 "실측 대기"로 보인다 — 시작 막힘 · 색은 "도면 대기"와 같다(사장님 2026-12-17).
MEASURE_WAIT_STAGE_CODES: tuple[str, ...] = tuple(
    v for name in ("주문접수", "실측") for v in (name, STAGE_NAME_TO_CODE[name]))
MEASURE_WAIT_LABEL = "실측 대기"
#: 생산 전에 머문 집 줄에 붙는 단계 글 둘 — 같은 갈래(시작 막힘 · 노랑 바탕 · drawwait)로 다룬다.
WAIT_LABELS: tuple[str, ...] = (DRAWING_WAIT_LABEL, MEASURE_WAIT_LABEL)


def wait_label_for_stage(stage_code: Any) -> str:
    """생산 전 단계 코드(이름 · 코드 둘 다) → 줄 단계 글. 접수 · 실측 = 실측 대기, 도면 · 고객컨펌 = 도면 대기, 그 밖 = 빈 글."""
    code = str(stage_code or "").strip().upper()
    if code in MEASURE_WAIT_STAGE_CODES:
        return MEASURE_WAIT_LABEL
    return DRAWING_WAIT_LABEL if code in DRAWING_WAIT_STAGE_CODES else ""

_IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp")
_DRAWING_CATEGORIES = frozenset({"drawing"})
_MEASUREMENT_CATEGORIES = frozenset({"measurement", "measure_photo", "photo"})
_ATTACHMENT_CATEGORIES = _DRAWING_CATEGORIES | _MEASUREMENT_CATEGORIES | frozenset(
    {"construction"}
)
# Soft cap for lightbox gallery hydration (card chrome still shows 3+N via template).
# Was 4 — left siblings beyond cap unreachable in GlobalImageViewer.
_MAX_PREVIEW_COUNT = 50


def _preview_categories(*, drawing_only: bool) -> frozenset[str]:
    """Return attachment categories allowed on construction mobile card previews."""
    if drawing_only:
        return _DRAWING_CATEGORIES
    return _ATTACHMENT_CATEGORIES


def construction_thumb_enabled(*, mobile_v2_active: bool = False) -> bool:
    """Return whether construction mobile card thumbnails are enabled.

    Args:
        mobile_v2_active: ERP mobile v2 cohort active for current user.

    Returns:
        True when explicit env is truthy, or env unset and ``mobile_v2_active``.
    """
    return env_bool_or_mobile_v2(
        "FOMS_V3_CONSTRUCTION_THUMB_ENABLED",
        mobile_v2_active=mobile_v2_active,
    )


def construction_stage_badge_modifier(stage: str | None) -> str:
    """Return v1.1 stage badge CSS modifier for a construction queue row.

    Args:
        stage: Human-readable stage label (e.g. ``시공중``, ``시공완료``).

    Returns:
        Modifier suffix such as ``--construction`` or ``--completed``.
    """
    label = (stage or "").strip()
    if label == "시공완료":
        return "--completed"
    return "--construction"


def _is_image_filename(filename: str | None) -> bool:
    name = (filename or "").strip().lower()
    if not name:
        return False
    return name.endswith(_IMAGE_SUFFIXES)


def _is_image_file_entry(entry: dict[str, Any]) -> bool:
    name = (
        (entry.get("filename") or entry.get("name") or entry.get("key") or "")
        .strip()
        .lower()
    )
    if not name:
        return False
    return name.endswith(_IMAGE_SUFFIXES)


def _url_from_file_entry(entry: dict[str, Any]) -> str | None:
    if not isinstance(entry, dict):
        return None
    key = (entry.get("key") or "").strip()
    if not key or not _is_image_file_entry(entry):
        return None
    return build_file_view_url(key)  # 저장 view_url 불신(SPEC §4.3.4) — key 로만


# drawing_current_files should hold drawings, but the transfer API accepts
# arbitrary keys, so measurement/general photos leak in. Drawings live under
# many folders (orders/<id>/drawing, drawing_wizard, drawing_gateway, blueprint);
# an allow-list of those proved fragile (missed drawing_gateway → hid real
# drawings). Deny only the known non-drawing location instead.
_NON_DRAWING_KEY_MARKERS = ("/attachments/",)


def _is_drawing_file_entry(entry: dict[str, Any]) -> bool:
    """True unless a ``drawing_current_files`` entry points at a non-drawing file.

    Measurement/general photos live under ``orders/<id>/attachments/`` and can
    leak into drawing_current_files via the transfer API (arbitrary keys, no
    category field). Every other location is a drawing. Keeps the construction
    card (drawing-only) from showing measurement photos while never hiding a
    real drawing (drawing/ · drawing_wizard/ · drawing_gateway/ · blueprint/).

    Args:
        entry: A drawing_current_files list item.

    Returns:
        True when the entry is a drawing (i.e. not a known non-drawing path).
    """
    if not isinstance(entry, dict):
        return False
    path = f"{entry.get('key') or ''} {entry.get('view_url') or ''}".lower()
    if not path.strip():
        return False
    return not any(marker in path for marker in _NON_DRAWING_KEY_MARKERS)


def _thumb_url_from_attachment(attachment: OrderAttachment) -> str | None:
    """Card thumbnail URL — the 320px list thumb route first, then a legacy ``thumbnail_key``, then the original.

    옛 300px 썸네일(``thumb_``)은 원본 보기 길(no-store 302)로 나가 브라우저가 기억하지 못한다 — 탭에 다시 들어갈 때마다
    같은 그림을 또 받았다(2026-11-19 스테이징 실측). 그림이면 캐시되는 작은 그림 길을 먼저 쓴다.
    """
    view_url = _view_url_from_attachment(attachment)
    small = _list_thumb_url((attachment.storage_key or "").strip()) if view_url else None
    if small:
        return small
    thumb_key = (attachment.thumbnail_key or "").strip()
    return build_file_view_url(thumb_key) if thumb_key else view_url


def _view_url_from_attachment(attachment: OrderAttachment) -> str | None:
    """Full attachment view URL for lightbox zoom (original storage_key)."""
    storage_key = (attachment.storage_key or "").strip()
    if not storage_key:
        return None
    if (attachment.file_type or "").strip().lower() == "image" or _is_image_filename(
        attachment.filename
    ):
        return build_file_view_url(storage_key)
    return None


def _preview_item_from_file_entry(entry: dict[str, Any]) -> dict[str, str] | None:
    """확정 도면 항목 → ``thumb``(작은 칸 = 320px 작은 그림 길) · ``view``(크게 보기 = 원본)."""
    view_url = _url_from_file_entry(entry)
    if not view_url:
        return None
    label = (
        (entry.get("filename") or entry.get("name") or entry.get("key") or "도면")
        .strip()
        or "도면"
    )
    thumb_url = _list_thumb_url((entry.get("key") or "").strip()) or view_url
    return {"thumb": thumb_url, "view": view_url, "label": label}


def _preview_item_from_attachment(attachment: OrderAttachment) -> dict[str, str] | None:
    view_url = _view_url_from_attachment(attachment)
    if not view_url:
        return None
    thumb_url = _thumb_url_from_attachment(attachment) or view_url
    label = (attachment.filename or "도면").strip() or "도면"
    return {"thumb": thumb_url, "view": view_url, "label": label}


def _collect_preview_items(
    row: dict[str, Any],
    db: Any,
    *,
    drawing_only: bool = False,
    preloaded_attachments: list[OrderAttachment] | None = None,
) -> list[dict[str, str]]:
    """Resolve preview items (thumb + full view) for one construction queue row.

    ``preloaded_attachments`` 제공 시 주문별 OrderAttachment 단건 조회를 생략한다
    (배치 사전조회로 N+1 제거). None이면 기존 per-row 조회 경로를 그대로 사용한다.
    """
    categories = _preview_categories(drawing_only=drawing_only)
    seen_views: set[str] = set()
    items: list[dict[str, str]] = []

    def _add(item: dict[str, str] | None) -> None:
        if not item:
            return
        view = (item.get("view") or "").strip()
        if not view or view in seen_views:
            return
        seen_views.add(view)
        items.append(
            {
                "thumb": item.get("thumb") or view,
                "view": view,
                "label": (item.get("label") or "도면").strip() or "도면",
            }
        )

    sd = row.get("structured_data") if isinstance(row.get("structured_data"), dict) else {}
    order_id = row.get("id")
    if not drawing_only or _DRAWING_CATEGORIES.intersection(categories):
        for entry in sd.get("drawing_current_files") or []:
            if drawing_only and not _is_drawing_file_entry(entry):
                continue
            _add(_preview_item_from_file_entry(entry))
            if len(items) >= _MAX_PREVIEW_COUNT:
                return items[:_MAX_PREVIEW_COUNT]

    if not order_id:
        return items[:_MAX_PREVIEW_COUNT]

    if preloaded_attachments is not None:
        attachments = preloaded_attachments
    else:
        attachments = (
            db.query(OrderAttachment)
            .filter(
                OrderAttachment.order_id == int(order_id),
                OrderAttachment.category.in_(sorted(categories)),
            )
            .order_by(OrderAttachment.created_at.asc(), OrderAttachment.id.asc())
            .all()
        )

    def _sort_key(att: OrderAttachment) -> tuple[int, Any]:
        cat = (att.category or "").strip().lower()
        if cat in _DRAWING_CATEGORIES:
            bucket = 0
        elif cat in _MEASUREMENT_CATEGORIES:
            bucket = 1
        else:
            bucket = 2
        return (bucket, att.created_at or "")

    for attachment in sorted(attachments, key=_sort_key):
        _add(_preview_item_from_attachment(attachment))
        if len(items) >= _MAX_PREVIEW_COUNT:
            break

    return items[:_MAX_PREVIEW_COUNT]


def count_preview_attachments(
    row: dict[str, Any],
    db: Any,
    *,
    drawing_only: bool = False,
    preloaded_count: int | None = None,
) -> int:
    """Count preview-eligible attachments for card +N badge (may exceed grid cap).

    ``preloaded_count`` 제공 시 주문별 COUNT 조회를 생략한다(배치 사전조회 길이 재사용).
    """
    categories = _preview_categories(drawing_only=drawing_only)
    sd = row.get("structured_data") if isinstance(row.get("structured_data"), dict) else {}
    order_id = row.get("id")
    structured_count = len(
        [
            entry
            for entry in (sd.get("drawing_current_files") or [])
            if _url_from_file_entry(entry)
            and (not drawing_only or _is_drawing_file_entry(entry))
        ]
    )
    if not order_id:
        return structured_count

    if preloaded_count is not None:
        db_count = preloaded_count
    else:
        db_count = (
            db.query(OrderAttachment)
            .filter(
                OrderAttachment.order_id == int(order_id),
                OrderAttachment.category.in_(sorted(categories)),
            )
            .count()
        )
    return max(structured_count, db_count)


def build_construction_preview_attachments_map(
    db: Any, rows: list[dict[str, Any]], *, drawing_only: bool = False
) -> dict[int, list[OrderAttachment]]:
    """페이지 행들의 미리보기 첨부를 1회 in_ 조회로 주문별 사전 그룹화(N+1 제거).

    per-row ``_collect_preview_items``/``count_preview_attachments``의 주문별
    OrderAttachment 조회를 대체한다. 카테고리 필터·created_at asc 정렬을 per-row 경로와
    동일하게 유지하므로(전역 created_at asc → 주문별 부분수열도 asc) 결과는 byte-identical.

    Args:
        db: SQLAlchemy 세션.
        rows: 현재 페이지 행 dict 리스트.
        drawing_only: 시공팀 도면 전용 미리보기 여부(카테고리 결정).

    Returns:
        dict[int, list[OrderAttachment]]: order_id -> 첨부 리스트(created_at asc).
    """
    categories = _preview_categories(drawing_only=drawing_only)
    order_ids: list[int] = []
    for row in rows or []:
        oid = row.get("id")
        if oid:
            order_ids.append(int(oid))
    out: dict[int, list[OrderAttachment]] = {oid: [] for oid in order_ids}
    if not order_ids:
        return out
    # 교체된 옛 도면 행은 뺀다(확정이 지우지 않게 된 뒤 남는다 — drawing_confirm_cleanup).
    sd_by_order = {int(r["id"]): r.get("structured_data") for r in rows if r.get("id")}
    attachments = (
        exclude_superseded_drawing_rows(db.query(OrderAttachment), sd_by_order)
        .filter(
            OrderAttachment.order_id.in_(order_ids),
            OrderAttachment.category.in_(sorted(categories)),
        )
        .order_by(OrderAttachment.created_at.asc(), OrderAttachment.id.asc())
        .all()
    )
    for att in attachments:
        out.setdefault(int(att.order_id), []).append(att)
    return out


def enrich_construction_mobile_rows(
    rows: list[dict[str, Any]],
    db: Any,
    *,
    mobile_v2_active: bool = False,
    drawing_only: bool = False,
) -> None:
    """Attach v1.1 badge + thumbnail fields to construction ``paginated_orders`` dicts.

    Args:
        rows: Mutable list of row dicts built in ``construction.dashboard``.
        db: SQLAlchemy session for attachment lookup.
        drawing_only: When True (시공팀), show drawing-category previews only.
    """
    thumb_on = construction_thumb_enabled(mobile_v2_active=mobile_v2_active)
    # N+1 제거: 미리보기 첨부를 페이지 전체 1회 in_ 조회로 사전 그룹화(행마다 조회 X).
    preview_map = (
        build_construction_preview_attachments_map(db, rows, drawing_only=drawing_only)
        if thumb_on
        else {}
    )
    for row in rows:
        stage = row.get("stage")
        row["stage_badge_modifier"] = construction_stage_badge_modifier(
            str(stage) if stage is not None else None
        )
        row["construction_thumb_active"] = thumb_on
        row["drawing_preview_only"] = drawing_only
        if not thumb_on:
            row["thumbnail_url"] = None
            row["attachment_previews"] = []
            row["attachment_preview_items"] = []
            continue
        oid = row.get("id")
        preloaded = preview_map.get(int(oid)) if oid else None
        preview_items = _collect_preview_items(
            row, db, drawing_only=drawing_only, preloaded_attachments=preloaded
        )
        preview_urls = [item["view"] for item in preview_items]
        row["attachment_preview_items"] = preview_items
        row["attachment_previews"] = preview_urls
        row["thumbnail_url"] = preview_items[0]["thumb"] if preview_items else None
        if drawing_only:
            row["attachments_count"] = count_preview_attachments(
                row,
                db,
                drawing_only=True,
                preloaded_count=(len(preloaded) if preloaded is not None else None),
            )


def build_construction_row_dtos(orders, att_counts, f_stage, *, keep_production=False, wait_ids=()):
    """시공 대시보드 표시용 row DTO 조립 (구 erp_construction_dashboard enriched 루프). 동작 보존.

    자가실측 미완료 / 표시단계 없음 / f_stage 불일치는 기존대로 건너뛴다(verbatim).
    필터링·정렬·pagination 결정은 하지 않는다(라우트 유지).

    Args:
        orders: 표시 후보 Order 객체 리스트.
        att_counts: order_id -> 첨부 수.
        f_stage: 단계 필터('' 또는 시공대기/시공중/시공완료).
        keep_production: 태블릿 시공 첫 화면 · 상세(설계서 tablet-production-ui §13, D42 ①) — 생산 단계 줄도
            버리지 않고 표시 단계 '생산중' 으로 남긴다(시공일이 잡힌 집). AS 방문 줄로 든 집(그날 줄 종류, D43)은 'AS 방문'.
        wait_ids: PC 목록에 더한 생산 전 · 생산 단계 집 번호(``pc_list_wait.scheduled_wait_ids``) — 이 집만
            ``keep_production`` 처럼 '생산중' · '도면 대기' · '실측 대기'로 남긴다(사장님 2026-12-17).

    Returns:
        list[dict]: 원본 enriched와 동일 구조.
    """
    enriched = []
    # N+1 제거: 실측담당자 연락처는 출고 설정 1회 로드로 만든 map을 행마다 재사용.
    # (이전엔 행마다 load_erp_shipment_settings 재조회 → 브라우즈 최대 300행 N+1)
    manager_phone_map = build_measurement_manager_phone_map()
    wait_set = set(wait_ids or ())
    for order in orders:
        keep = keep_production or order.id in wait_set
        if getattr(order, "is_self_measurement", False) and not self_measurement_four_checks_done(order):
            continue
        structured_data = _ensure_dict(order.structured_data)
        display_stage = _display_stage_for_order(order, structured_data)
        if keep_production and row_is_as(order):
            display_stage = 'AS 방문'
        elif not display_stage and (keep and str(order.erp_stage_code or '').strip().upper() in ('PRODUCTION', '생산')
                                    or production_split_listed(order, structured_data)):  # 나눠 시공 생산 줄(2단계)
            display_stage = '생산중'
        elif not display_stage and keep and wait_label_for_stage(order.erp_stage_code):
            display_stage = wait_label_for_stage(order.erp_stage_code)  # 첫 화면 '도면 대기' · '실측 대기' 줄을 눌러 들어온 집 — 시공 단추 없이 보인다
        if not display_stage:
            continue
        if f_stage and display_stage != f_stage:
            continue

        alerts = _erp_alerts(order, structured_data, att_counts.get(order.id, 0))
        workmode_product_label, workmode_spec_display = _workmode_display_fields(structured_data)
        enriched.append(
            {
                "id": order.id,
                "is_erp_order": order.is_erp_order,
                "is_self_measurement": getattr(order, "is_self_measurement", False),
                "structured_data": structured_data,
                "customer_name": (((structured_data.get("parties") or {}).get("customer") or {}).get("name")) or "-",
                "address": (
                    ((structured_data.get("site") or {}).get("address_full"))
                    or ((structured_data.get("site") or {}).get("address_main"))
                )
                or "-",
                "stage": display_stage,
                "alerts": alerts,
                "has_media": _erp_has_media(order, att_counts.get(order.id, 0)),
                "attachments_count": att_counts.get(order.id, 0),
                "orderer_name": (((structured_data.get("parties") or {}).get("orderer") or {}).get("name") or "").strip()
                or None,
                "owner_team": "CONSTRUCTION",
                "measurement_date": (((structured_data.get("schedule") or {}).get("measurement") or {}).get("date")),
                "construction_date": (((structured_data.get("schedule") or {}).get("construction") or {}).get("date")),
                "manager_name": manager_label_from_parties(structured_data.get("parties")) or "-",
                "manager_phone": resolve_manager_phone_for_queue(
                    structured_data.get("parties") or {},
                    order=order,
                    manager_phone_map=manager_phone_map,
                ),
                "phone": (((structured_data.get("parties") or {}).get("customer") or {}).get("phone")) or "-",
                "as_received_date": getattr(order, "as_received_date", None) or "",
                "as_received_done": bool((getattr(order, "as_received_date", None) or "").strip()),
                **as_view_flags(structured_data),  # as_label · as_open(현장 상세 AS 띠) · as_completed(끝난 AS 는 [AS 접수])
                "remake": remake_card_view(structured_data),  # 열린 재시공 건 — 폰 옛 목록이 완료 단추를 감춘다
                # 태블릿 workmode 카드용 표시 필드(파생만; ''는 미표시).
                "workmode_product_label": workmode_product_label,
                "workmode_spec_display": workmode_spec_display,
            }
        )
    return enriched
