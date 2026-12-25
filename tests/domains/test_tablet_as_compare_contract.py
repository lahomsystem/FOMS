"""태블릿 가로 AS 전/후 대조 표면 계약 (2026-07-12, P8 목업 이식).

정적 문자열 잠금 + 사진 전/후 매핑 기능 계약:

  - 신규 파샬 ``templates/cs/partials/tablet_as_compare_body.html`` 존재 + 대조 카드
    그리드 클래스 + rows 재소비 + order-id 소스 + 서비스 보강 필드(as_before/after_photos)
    + 이미지 뷰어 재사용 훅([data-foms-lightbox-gallery]/[data-foms-lightbox-src]) +
    목업 전/후 라벨(접수 시 / 조치 후) + 빈 상태 placeholder(사진 없음).
  - as_dashboard_body 가 erp_mobile_v2_enabled 게이트로 include(전례 패턴). 데스크톱
    테이블 마크업(side-sheet 소스 + T2 lock)은 무변경 보존(회귀 금지).
  - 신규 CSS ``foms-tablet-as-compare.css``: 코어 MQ + base-hide 가 opt-in(grid) 앞
    (순서 계약) + 데스크톱 테이블 은닉(!important) + 코호트/페이지 스코프 + landscape 전용
    (portrait 토큰 금지) + 터치 토큰(48px 행/44px 타깃) 구동.
  - 번들(foms-tablet-bundle.css)이 신규 파일을 @import(신규 ?v).
  - 서비스 ``batch_resolve_as_compare_photos``: created_at vs as_completed_date 로 전/후
    분리, 비이미지 제외, 미완료 건은 전량 before(after 빈 placeholder).
"""

from __future__ import annotations

import datetime
import re
from pathlib import Path
from unittest.mock import patch

from db import db_session
from models import Order, OrderAttachment

from tests.support.asset_urls import css_bundle
from tests.support.as_board_paths import name_in_page
from tests.support.as_board_paths import source as as_source

ROOT = Path(__file__).resolve().parents[2]

COMPARE_PARTIAL = "templates/cs/partials/tablet_as_compare_body.html"
COMPARE_CSS = "static/css/foundation/foms-tablet-as-compare.css"
AS_DASHBOARD_BODY = "templates/cs/partials/as_dashboard_body.html"

CORE_MEDIA_QUERY = (
    "@media (min-width: 992px) and (orientation: landscape) and (pointer: coarse)"
)


def _read(rel: str) -> str:
    return as_source(rel)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text)


# --- (1) 파샬 존재 + 대조 카드 구조 -----------------------------------------


def test_compare_partial_exists_with_card_grid_and_order_id() -> None:
    """파샬 존재 + 대조 섹션/카드 클래스 + rows 재소비 + 카드 order-id 소스."""
    body = _read(COMPARE_PARTIAL)
    assert "foms-as-compare" in body
    assert "foms-as-compare-card" in body
    assert "for r in rows" in body
    assert 'data-order-id="{{ r.id }}"' in body


def test_compare_partial_reuses_service_before_after_fields() -> None:
    """전/후 사진은 서비스 배치 보강 필드(as_before_photos / as_after_photos)를 소비 —
    템플릿에서 DB/N+1 없음."""
    body = _read(COMPARE_PARTIAL)
    assert "r.as_before_photos" in body
    assert "r.as_after_photos" in body


def test_compare_partial_reuses_global_image_viewer_via_lightbox_hooks() -> None:
    """이미지 탭 → 기존 GlobalImageViewer 재사용: lightbox.js 가 자동 마운트하는
    [data-foms-lightbox-gallery] 컨테이너 + [data-foms-lightbox-src] 이미지 훅(신규 뷰어/JS 없음)."""
    body = _read(COMPARE_PARTIAL)
    assert "data-foms-lightbox-gallery" in body
    assert "data-foms-lightbox-src=" in body


def test_compare_partial_has_before_after_labels_and_empty_placeholder() -> None:
    """목업 '접수 사진 → 조치 후' 대조 라벨 + 부재 시 placeholder(사진 없음)."""
    body = _read(COMPARE_PARTIAL)
    assert "접수 시" in body
    assert "조치 후" in body
    assert "사진 없음" in body


def test_compare_partial_no_inline_style_or_script() -> None:
    """인라인 스타일/스크립트 금지(프로젝트 규칙 + perf 가드)."""
    body = _read(COMPARE_PARTIAL)
    assert "<script" not in body
    assert "style=" not in body


# --- (2) as_dashboard_body 게이트 include + 데스크톱 테이블 보존 ------------


def test_as_dashboard_body_includes_compare_cohort_gated() -> None:
    """as_dashboard_body 가 대조 파샬을 코호트 + coarse 게이트 안에서 include.

    코호트 게이트(erp_mobile_v2_enabled)에 coarse_pointer_surfaces 가 AND 로 더해졌다:
    이 표면은 (pointer: coarse) 미디어쿼리로만 표시되므로 마우스 기기엔 서버가 아예
    렌더하지 않는다(스테이징 실측 277.6KB = AS fragment 의 31.2%).
    폰(터치 + 992 미만 창)도 그 식(가로 ≥992)에 안 걸려 wide_viewport_surfaces 가 더해졌다(2026-11-16).
    """
    body = _norm(_read(AS_DASHBOARD_BODY))
    assert (
        "{% if erp_mobile_v2_enabled and coarse_pointer_surfaces and wide_viewport_surfaces %}"
        f"{{% include '{name_in_page('cs/partials/tablet_as_compare_body.html')}' %}}"
        "{% endif %}"
    ) in body


def test_as_dashboard_body_keeps_desktop_table_markup() -> None:
    """데스크톱 테이블 마크업(side-sheet 소스 + T2 lock)은 무변경 보존 — CSS 로만 은닉한다
    (마크업 제거 금지, 회귀 금지)."""
    body = _norm(_read(AS_DASHBOARD_BODY))
    # 래퍼는 헤드 고정(sticky)용 훅 클래스가 하나 더 붙었다 — 코호트 은닉 계약의 핵심인
    # d-none/d-md-block 조합은 그대로다.
    assert 'class="erp-pro-table-wrapper erp-as-table-wrapper d-none d-md-block"' in body
    # 행에는 드리프트 배너 점프 앵커(id="as-row-<id>")가 추가됐다 — data-order-id 계약은 불변.
    assert '<tr id="as-row-{{ r.id }}" data-order-id="{{ r.id }}">' in body


# --- (3) CSS: 코어 MQ + 순서 계약 + 테이블 은닉 + 스코프 + landscape 전용 ---


def test_compare_css_exists_exclusive_and_ordered() -> None:
    """CSS 존재 + 코어 MQ + base-hide(display:none) 가 opt-in(display:grid) 앞(순서 계약)
    + 데스크톱 테이블 은닉(!important) + 대조 표시가 동일 게이트 블록."""
    css = _norm(_read(COMPARE_CSS))
    assert CORE_MEDIA_QUERY in css
    base_idx = css.index(".foms-as-compare { display: none")
    show_idx = css.index(".erp-as-dashboard .foms-as-compare { display: grid")
    assert base_idx < show_idx, "base-hide 규칙이 opt-in(display:grid) 뒤에 있음(순서 계약 위반)"
    assert ".erp-as-dashboard .erp-pro-table-wrapper { display: none !important" in css


def test_compare_css_is_cohort_and_page_scoped() -> None:
    """모든 표시 규칙은 코호트 body class + AS 페이지 스코프 하위 → PC/폰/코호트 OFF 무영향."""
    css = _norm(_read(COMPARE_CSS))
    assert "body.erp-mobile-v2-layout .erp-as-dashboard" in css


def test_compare_css_is_landscape_only_no_portrait_token() -> None:
    """세로=모바일 셸 — 이 파일은 landscape 전용(portrait 토큰 금지, split-view 가드 정합)."""
    css = _read(COMPARE_CSS)
    assert "orientation: portrait" not in css


def test_compare_css_touch_targets_token_driven() -> None:
    """터치 보정: 카드 ≥48px(--foms-touch-target-min), 버튼/썸네일 타깃 44px
    (--foms-touch-target-comfortable) — foms 토큰 구동(하드코딩 회귀 차단)."""
    css = _read(COMPARE_CSS)
    assert "var(--foms-touch-target-min)" in css
    assert "var(--foms-touch-target-comfortable)" in css


def test_compare_css_hmi_color_only_on_dday_chip() -> None:
    """HMI 색 규율: 카드/메타는 무채색, 방문 D-day 칩만 임박/지남 시 유채색."""
    css = _norm(_read(COMPARE_CSS))
    assert ".foms-as-compare-dday.is-imminent" in css
    assert ".foms-as-compare-dday.is-overdue" in css


def test_tablet_bundle_loads_compare_css():
    """묶음이 대조 CSS 를 싣고, 먼저 있던 것도 그대로 싣는다."""
    bundle = css_bundle("foms-tablet-bundle")
    for rel in (
        "css/foundation/foms-tablet-as-compare.css",
        "css/foundation/foms-tablet-landscape.css",
        "css/components/foms-tablet-side-sheet.css",
    ):
        assert rel in bundle, rel


# --- (4) 번들 @import ------------------------------------------------------


# --- (5) 서비스: 전/후 사진 매핑 기능 계약 ----------------------------------


def _make_as_order(*, status, completed=None, received=None):
    return Order(
        received_date="2026-01-01",
        customer_name="대조 고객",
        phone="010-0000-0000",
        address="Seoul",
        product="장",
        status=status,
        as_received_date=received,
        as_completed_date=completed,
        is_erp_order=True,
        structured_data={"shipment": {"as_content": "<div>x</div>"}},
    )


def _make_as_image(order_id, name, when, *, file_type="image", key=None):
    return OrderAttachment(
        order_id=order_id,
        filename=name,
        file_type=file_type,
        category="as",
        file_size=1,
        storage_key=key or ("as/" + name),
        created_at=when,
    )


def test_compare_photos_split_by_completion_date(app) -> None:
    """완료일 이전 이미지 = before(접수 시), 완료일 당일/이후 = after(조치 후). 비이미지 제외."""
    from tests.support.as_board_paths import batch_resolve_as_compare_photos, patch_target

    today = datetime.date.today()
    order = _make_as_order(
        status="AS_COMPLETED",
        completed=today.strftime("%Y-%m-%d"),
        received=(today - datetime.timedelta(days=3)).strftime("%Y-%m-%d"),
    )
    db_session.add(order)
    db_session.commit()
    db_session.add_all(
        [
            _make_as_image(
                order.id,
                "before.jpg",
                datetime.datetime.combine(today - datetime.timedelta(days=2), datetime.time(9)),
            ),
            _make_as_image(
                order.id, "after.jpg", datetime.datetime.combine(today, datetime.time(15))
            ),
            _make_as_image(
                order.id,
                "note.pdf",
                datetime.datetime.combine(today, datetime.time(15)),
                file_type="document",
            ),
        ]
    )
    db_session.commit()

    with patch.object(
        *patch_target("build_file_view_url"),
        side_effect=lambda k: "/f/" + k,
    ):
        result = batch_resolve_as_compare_photos([order], db_session)

    bucket = result[order.id]
    assert [p["name"] for p in bucket["before"]] == ["before.jpg"]  # 완료일 이전
    assert [p["name"] for p in bucket["after"]] == ["after.jpg"]  # 완료일 당일 (pdf 제외)
    assert bucket["before"][0]["full"] == "/f/as/before.jpg"


def test_compare_photos_incomplete_all_before(app) -> None:
    """미완료 건(완료일 없음)은 전량 before, after 는 빈 리스트(→ placeholder)."""
    from tests.support.as_board_paths import batch_resolve_as_compare_photos, patch_target

    today = datetime.date.today()
    order = _make_as_order(status="AS_RECEIVED", completed=None, received=today.strftime("%Y-%m-%d"))
    db_session.add(order)
    db_session.commit()
    db_session.add(
        _make_as_image(order.id, "p.jpg", datetime.datetime.combine(today, datetime.time(9)))
    )
    db_session.commit()

    with patch.object(
        *patch_target("build_file_view_url"),
        side_effect=lambda k: "/f/" + k,
    ):
        result = batch_resolve_as_compare_photos([order], db_session)

    bucket = result[order.id]
    assert len(bucket["before"]) == 1
    assert bucket["after"] == []


# --- (6) frame08 크롬: 클린 pcbar + chip 서브탭 + 방문 블록 + CTA -----------


def test_compare_partial_has_clean_pcbar() -> None:
    """pcbar: 제목 + 미완료 N건(as_tab_counts.incomplete) + AS 접수 CTA + 밀도 토글 include."""
    body = _read(COMPARE_PARTIAL)
    assert "foms-as-compare-pcbar" in body
    assert "AS 대시보드" in body
    assert "as_tab_counts.incomplete" in body
    assert "foms-as-compare-pcbar__cta" in body
    assert "AS 접수" in body
    # 밀도(뷰) 토글 = 공용 컴포넌트 재사용, 대상 = 이 대조 표면.
    assert "partials/shared/foms_density_toggle.html" in body
    assert "foms_density_target = '#foms-as-compare-surface'" in body


def test_compare_partial_has_chip_subtabs_three_tabs() -> None:
    """chip 서브탭(영업/배송·미완료·완료) — PC nav-tabs 대체. 세 탭 링크 + 카운트."""
    body = _read(COMPARE_PARTIAL)
    assert "foms-as-compare-subtabs" in body
    assert body.count("foms-as-compare-subtab ") + body.count('foms-as-compare-subtab{') >= 3
    assert "tab='sales_delivery'" in body
    assert "tab='incomplete'" in body
    assert "tab='completed'" in body
    assert "영업/배송" in body


def test_compare_partial_visit_block_reschedule_time_team_link() -> None:
    """방문 블록: 방문일 재조정 date input + 방문 시각(as_visit_time) + 시공팀
    (construction_workers_text) + 원 주문 보기 링크."""
    body = _read(COMPARE_PARTIAL)
    assert "foms-as-compare-visit__date" in body
    assert 'data-field="as_visit_date"' in body
    assert "r.as_visit_time" in body
    assert "r.construction_workers_text" in body
    assert "원 주문 보기" in body


def test_compare_partial_has_reschedule_and_as_complete_ctas() -> None:
    """foot: 일정 변경(reschedule) + AS 완료(complete, AS_COMPLETED 전이) CTA."""
    body = _read(COMPARE_PARTIAL)
    assert "foms-as-compare-reschedule" in body
    assert "일정 변경" in body
    assert "foms-as-compare-complete" in body
    assert "AS 완료" in body


def test_compare_css_hides_pc_chrome_in_cohort() -> None:
    """코호트에서 PC 헤더/서브탭/필터 은닉(!important — Bootstrap d-md-* 극복). 요약 4-타일
    (.erp-as-summary-strip)은 목업이 유지 → 은닉 아니라 4열 그리드 타일로 재정의(2026-07-13 정합)."""
    css = _norm(_read(COMPARE_CSS))
    assert "body.erp-mobile-v2-layout .erp-as-dashboard .erp-pro-header" in css
    assert ".erp-as-desktop-nav" in css
    assert ".erp-as-desktop-filters" in css
    assert ".erp-as-summary-strip { grid-column: 1 / -1; display: grid" in css


def test_compare_css_has_pcbar_subtab_and_density_levels() -> None:
    """pcbar/subtab 스타일 + 밀도(뷰) 3단(40/56 재정의, 48=기본 유지). 코호트 스코프."""
    css = _norm(_read(COMPARE_CSS))
    assert ".foms-as-compare-pcbar" in css
    assert ".foms-as-compare-subtab" in css
    assert '.foms-as-compare[data-foms-density="40"]' in css
    assert '.foms-as-compare[data-foms-density="56"]' in css


def test_as_dashboard_body_loads_tablet_as_compare_js_cohort_gated() -> None:
    """CTA 배선 JS 는 v2 코호트 게이트 안에서 defer 로드(폰 무동작, 태블릿 활성)."""
    body = _norm(_read(AS_DASHBOARD_BODY))
    script = name_in_page("js/foms/tablet-as-compare.js")
    assert body.count(script) == 1
    js_idx = body.index(script)
    if script.startswith("dist/"):
        # 새 화면은 묶음 하나라 늘 싣는다. 단추는 v2 화면에만 그리는 조각에 있어 다른 화면에서는 눌릴 것이 없다.
        assert "defer" in body[js_idx : body.index("</script>", js_idx)]
        assert "foms-as-compare-complete" not in body and "foms-as-compare-reschedule" not in body
        return
    gate_idx = body.rindex("{% if erp_mobile_v2_enabled %}", 0, js_idx)
    end_idx = body.index("{% endif %}", js_idx)
    assert gate_idx < js_idx < end_idx


def test_service_sets_as_visit_time_from_schedule(app) -> None:
    """방문 시각 DTO(as_visit_time) = 이미 로드된 structured_data.schedule.as_visit.time 재소비."""
    from tests.support.as_board_paths import apply_as_dashboard_row_display_fields

    order = Order(
        received_date="2026-01-01",
        customer_name="방문시각 고객",
        phone="010-0000-0000",
        address="Seoul",
        product="장",
        status="AS_RECEIVED",
        as_received_date="2026-01-01",
        is_erp_order=True,
        structured_data={
            "shipment": {"as_content": "<div>x</div>", "construction_workers": ["시공1팀"]},
            "schedule": {"as_visit": {"date": "2026-01-05", "time": "10:00"}},
        },
    )
    db_session.add(order)
    db_session.commit()

    apply_as_dashboard_row_display_fields([order], db_session, mobile_v2_active=False)
    assert order.as_visit_time == "10:00"
    assert order.construction_workers_text == "시공1팀"


# --- (7) sticky 헤드 구조: pcbar·subtabs = 카드 section 의 형제(grid 밖) -----


def test_compare_partial_head_wrapper_exists_before_card_section() -> None:
    """.foms-as-compare-head 래퍼가 카드 section(#foms-as-compare-surface) 앞에 존재하고,
    pcbar·subtabs 둘 다 head 래퍼 범위 안(= section 밖)에 있다 — grid item 은 sticky 불가라
    grid 밖 형제 래퍼로 옮긴 구조 전환 계약."""
    body = _read(COMPARE_PARTIAL)
    assert '<div class="foms-as-compare-head" id="foms-as-compare-head">' in body
    head_idx = body.index('<div class="foms-as-compare-head" id="foms-as-compare-head">')
    section_idx = body.index('<section class="foms-as-compare" id="foms-as-compare-surface"')
    assert head_idx < section_idx, "head 래퍼가 카드 section 보다 앞에 있어야 함"
    pcbar_idx = body.index("foms-as-compare-pcbar", head_idx)
    subtabs_idx = body.index("foms-as-compare-subtabs", head_idx)
    assert head_idx < pcbar_idx < section_idx, "pcbar 가 head 래퍼 안(=section 밖)에 없음"
    assert head_idx < subtabs_idx < section_idx, "subtabs 가 head 래퍼 안(=section 밖)에 없음"


def test_compare_partial_head_wrapper_is_sibling_not_nested_in_card_section() -> None:
    """head 래퍼가 section 바로 앞에서 닫혀 형제 관계 성립(중첩 아님) — 밀도 토글 대상
    id(#foms-as-compare-surface)는 section 이 그대로 유지(기존 계약 불변)."""
    body = _norm(_read(COMPARE_PARTIAL))
    assert (
        '</div> <section class="foms-as-compare" id="foms-as-compare-surface"'
    ) in body
    assert "foms_density_target = '#foms-as-compare-surface'" in body


# --- (8) 검색폼: 순수 GET + 현재 탭/정렬/필터 컨텍스트 hidden 보존 ----------


def test_compare_partial_has_search_form_with_context_hidden_fields() -> None:
    """검색: role=search 순수 GET 폼 + name=q + tab/sort_dir hidden 보존(검색 후에도 현재
    탭/정렬 컨텍스트 유지, 신규 라우트/JS 없음)."""
    body = _read(COMPARE_PARTIAL)
    assert '<form class="foms-as-compare-search" method="get"' in body
    assert 'role="search"' in body
    assert 'name="q"' in body
    assert "name=\"tab\" value=\"{{ as_tab or 'incomplete' }}\"" in body
    assert "name=\"sort_dir\" value=\"{{ sort_dir or 'desc' }}\"" in body


def test_compare_partial_search_form_sits_between_pcbar_head_and_tools() -> None:
    """검색폼은 pcbar __head(제목)와 __tools(밀도토글·CTA) 사이 — 목업 pcbar 레이아웃 순서 계약."""
    body = _read(COMPARE_PARTIAL)
    head_idx = body.index("foms-as-compare-pcbar__head")
    form_idx = body.index('class="foms-as-compare-search"')
    tools_idx = body.index("foms-as-compare-pcbar__tools")
    assert head_idx < form_idx < tools_idx


# --- (9) CSS: 헤드 base-hide 순서 + sticky + 카드 overflow 해제 -------------


def test_compare_css_head_base_hidden_before_cohort_mq() -> None:
    """헤드 래퍼(.foms-as-compare-head)도 base 구간에서 display:none — 코호트 MQ 앞(순서 계약,
    기존 .foms-as-compare/.foms-as-compare-visit__datetext base-hide 와 동일 패턴). 파일 상단
    주석에도 MQ 문자열이 등장하므로(설명용), 실제 @media 규칙(뒤에 '{')로 앵커링한다."""
    css = _norm(_read(COMPARE_CSS))
    base_idx = css.index(".foms-as-compare-head { display: none")
    mq_idx = css.index(CORE_MEDIA_QUERY + " {")
    assert base_idx < mq_idx, "헤드 base-hide 가 코호트 MQ 뒤에 있음(순서 계약 위반)"


def test_compare_css_head_is_sticky_with_card_overflow_released() -> None:
    """헤드는 코호트에서 position:sticky(top:0) — 전제조건인 .erp-pro-card 의
    overflow:hidden(카드 라운드 클립, sticky 무력화 원인)을 페이지+코호트 스코프에서만 해제."""
    css = _norm(_read(COMPARE_CSS))
    cohort_selector = "body.erp-mobile-v2-layout .erp-as-dashboard .foms-as-compare-head {"
    assert cohort_selector in css
    head_idx = css.index(cohort_selector)
    assert "position: sticky" in css[head_idx : head_idx + 400]
    assert (
        "body.erp-mobile-v2-layout .erp-as-dashboard .erp-pro-card { overflow: visible"
    ) in css
