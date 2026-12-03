"""생산 화면 Blueprint(``erp_production_page``)와 템플릿 전역 셋 — 생산 페이지 라우트가 모두 이 Blueprint 에 붙는다.

옛 생산 보드 파일(``dashboard.py``)에 있던 것을 그대로 옮겼다(설계서 2026-11-27-production-legacy-board-removal §6-2).
옛 보드(``/erp/production/dashboard``) · 옛 태블릿 옆 시트는 라우트째 지웠다(§0-1-3, 404).

라우트는 ``home.py``(첫 화면 · 작업 시트 · 인쇄) · ``part_thumb.py``(도면 카드 작은 그림)가 더한다.
``foms/web/production/__init__.py`` 가 두 모듈을 import 해야 라우트가 붙는다.
"""
from __future__ import annotations

import json
from typing import Any

from flask import Blueprint, g, has_request_context

from foms.services.production.lang import CARD_SCOPE, KO, raw_attr, raw_text, script_words, t, tr_html, user_lang
from foms.services.production.home_scope import production_home_mine_only
from foms.services.production.lang import enabled as lang_enabled
from foms.services.production.nav_target import production_nav_href
from foms.services.production.steps import PRODUCTION_FINISHED_STAGE
from foms.services.production.write_access import can_write_production

erp_production_page_bp = Blueprint(
    'erp_production_page', __name__, url_prefix='/erp'
)


@erp_production_page_bp.app_template_global('production_nav_href')
def _production_nav_href() -> str:
    """생산 메뉴 칸 주소(템플릿 전역) — PC 둘째 줄 메뉴 · 폰 아래 메뉴가 부른다. 늘 첫 화면, 판정은 레일 · 바로가기와
    같은 한 곳(:func:`foms.services.production.nav_target.production_nav_href`, 설계서 2026-11-21-production-pc-viewer §9)."""
    return production_nav_href(getattr(g, 'current_user', None))


@erp_production_page_bp.app_template_global('production_work_user')
def _production_work_user() -> bool:
    """지금 사용자가 생산 쓰기 팀(관리자 · 생산팀)인지(템플릿 전역) — 셸 스크립트 태그의 data-foms-production-work.
    erp-shell.js 가 생산 첫 화면 50초 하트비트를 일터인 사람에게만 돌릴 때 쓴다(:func:`can_write_production` 와 같은 판정, 11-22)."""
    return can_write_production(getattr(g, 'current_user', None))


# 첫 화면 큰 글자 '검수 완료'(템플릿 전역 — 날짜 줄 · PC 줄 매크로가 글자 그대로 견준다, 정본 steps.py 한 곳 —
# 설계서 2026-11-25-production-multi-holder §8-2 40). 파이썬 쪽 견주는 곳도 같은 상수를 쓴다.
erp_production_page_bp.add_app_template_global(PRODUCTION_FINISHED_STAGE, 'PRODUCTION_FINISHED_STAGE')


# ── 생산 화면 영어 보기(설계서 2026-12-03-production-english §4-2 · §4-6) ──────────────────────────────────────────
# 그 요청의 언어는 화면 라우트가 :func:`bind_production_lang` 으로 한 번 묶는다(묶지 않은 화면 · 다른 탭 화면 · 인쇄지는 늘 한글 —
# 옮긴 화면만 영어). 틀은 전역 ``T('한글 글', 자리=값)`` 로 바꾼다 — 매크로 파일(``home_date_macros.html``)은 문맥 없이 import 되어
# 라우트가 넘긴 값을 못 보므로, 라우트 값 대신 전역 함수 + 요청 묶음(``g``)으로 둔다(``production_nav_href`` 와 같은 꼴).
_LANG_G = 'foms_prod_lang'
_TOGGLE_G = 'foms_prod_lang_toggle'


def bind_production_lang(user: Any, *, pc: bool = False) -> str:
    """이 요청의 생산 화면 언어를 묶고 돌려준다 — 계정 언어(:func:`user_lang`, 스위치 꺼짐이면 늘 한글). PC 꼴 응답은 다음 조각이라
    늘 한글이고 [한 | EN] 단추도 없다(사장님 답 257 — 태블릿 먼저). 쿼리 0(로그인한 계정 행 · 프리랜서 설정은 이미 읽혀 있다).

    Args:
        user: 로그인한 사용자.
        pc: PC(마우스) 꼴 응답인지.

    Returns:
        ``'en'`` 또는 ``'ko'``.
    """
    lang = KO if pc else user_lang(user)
    setattr(g, _LANG_G, lang)
    # 켜진 프리랜서는 저장 API 를 문지기가 막아(설계서 2026-11-27 옛 보드 없애기 §3-2 — 생산 쓰기는 기본 거부) 단추를 안 그린다
    setattr(g, _TOGGLE_G, lang_enabled() and not pc and not production_home_mine_only(user))
    return lang


def bound_production_lang() -> str:
    """묶인 언어(묶지 않은 요청 · 요청 밖은 ``'ko'``)."""
    return g.get(_LANG_G, KO) if has_request_context() else KO


@erp_production_page_bp.app_template_global('T')
def _production_t(text: str, **slots: Any) -> str:
    """틀 글 바꾸기 — ``{{ T('작업 중') }}`` · ``{{ T('도면 {n}장', n=3) }}``. 한글(묶지 않은 요청 포함)은 받은 글에 자리만 채운다."""
    return t(text, bound_production_lang(), **slots)


@erp_production_page_bp.app_template_filter('tr')
def _production_tr(text: Any) -> str:
    """틀 글 바꾸기 거르개 — ``{% filter tr %}{{ '내 공정' if … else '작업 중' }}{% endfilter %}``. 글 원문을 그대로 두어야 하는 자리
    (기존 시험이 원문 식을 본다)에서 :func:`_production_t` 대신 쓴다. 그린 글 전체가 열쇠다(자리 없음)."""
    return t(str(text), bound_production_lang())


@erp_production_page_bp.app_template_filter('tr_html')
def _production_tr_html(html: Any) -> Any:
    """틀 조각 통째 바꾸기 거르개 — ``{% filter tr_html %}…{% endfilter %}``(도면 판 · 작업 중 · 내 공정 · 창, 원문을 단언하는 기존 시험이
    많은 틀). 영어일 때만 글 조각 · 읽기 글 칸을 표로 바꾸고 한글은 받은 그대로(:func:`~foms.services.production.lang.tr_html`)."""
    return tr_html(html, bound_production_lang())


@erp_production_page_bp.app_template_filter('tr_card')
def _production_tr_card(html: Any) -> Any:
    """도면 카드 좁은 줄 거르개 — ``{% filter tr_card %}``(시공일 줄 · 작은 공정 줄). 영어면 카드 줄 전용 열쇠(:data:`CARD_SCOPE` — 사장님 답 262
    "공정 이름만 줄임")를 먼저 보고 없으면 보통 열쇠, 한글은 받은 그대로."""
    return tr_html(html, bound_production_lang(), CARD_SCOPE)


@erp_production_page_bp.app_template_global('no_tr')
def _production_no_tr(on: Any = True) -> Any:
    """사람이 적은 글 칸 표지 — 영어면 `` translate="no"``(글 조각 바꾸기 · 브라우저 번역이 그 요소 안을 건너뛴다), 한글이면 빈 글.
    ``<b{{ no_tr() }}>{{ c.customer_name }}</b>`` · 조건부 ``<span{{ no_tr(c.item_label) }}>``(:func:`~foms.services.production.lang.raw_attr`)."""
    return raw_attr(bound_production_lang(), on)


@erp_production_page_bp.app_template_filter('no_tr')
def _production_no_tr_text(value: Any) -> Any:
    """우리 글과 한 요소에 섞인 사람 글 하나 — 영어면 표지 단 ``<span>`` 으로 감싸고 한글이면 ``{{ value }}`` 와 같은 글
    (``{{ p.name | no_tr }}`` — :func:`~foms.services.production.lang.raw_text`)."""
    return raw_text(value, bound_production_lang())


@erp_production_page_bp.app_template_global('prod_lang')
def _prod_lang() -> str:
    """틀이 보는 이 화면 언어 — ``'ko'`` · ``'en'``(몸통 ``lang="en"`` · 단위 글 · [한 | EN] 눌림 상태)."""
    return bound_production_lang()


@erp_production_page_bp.app_template_global('prod_lang_toggle')
def _prod_lang_toggle() -> bool:
    """[한 | EN] 단추를 그릴지 — 스위치가 켜졌고 이 화면 라우트가 언어를 묶었고 PC 꼴이 아닐 때만(꺼짐이면 마크업 0)."""
    return bool(g.get(_TOGGLE_G, False)) if has_request_context() else False


@erp_production_page_bp.app_template_global('prod_lang_words')
def _prod_lang_words() -> str:
    """스크립트용 영어 표 JSON(영어일 때만 — 한글은 빈 글이라 ``data-foms-prod-words`` 칸을 안 그린다)."""
    words = script_words(bound_production_lang())
    return json.dumps(words, ensure_ascii=False, separators=(',', ':'), sort_keys=True) if words else ''


__all__ = ["bind_production_lang", "bound_production_lang", "erp_production_page_bp"]
