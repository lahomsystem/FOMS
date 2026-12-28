"""P1-05~07 contract tests."""

from __future__ import annotations

import re
from pathlib import Path

from tests.support.asset_urls import CSS_BUNDLE_DIR, asset_calls, asset_url_call, css_bundle

ROOT = Path(__file__).resolve().parents[2]
NEW_FRAME_STYLES = ROOT / "templates/frame/head/styles.html"


def test_split_shell_templates() -> None:
    shell = (ROOT / "templates/partials/shared/foms_split_shell.html").read_text(encoding="utf-8")
    assert "data-foms-split-shell" in shell
    assert "foms_master_list.html" in shell
    css = (ROOT / "static/css/foundation/foms-split-view.css").read_text(encoding="utf-8")
    # 3-tier split band: tablet master-detail renders 992–1365.98px (D03).
    assert "max-width: 1365.98px" in css
    js = (ROOT / "static/js/foms/split-shell.js").read_text(encoding="utf-8")
    assert "data-foms-master-card" in js


_STYLESHEET_LINK_RE = re.compile(
    r"""<link\b[^>]*\brel=["']stylesheet["'][^>]*>""", re.I
)
_ERP_PRO_INCLUDE = "{% include 'partials/shared/css_bundles/erp-pro.html' %}"


#: 갈림 줄에서 새 공용 틀 쪽만.
_NEW_FRAME_SIDE_RE = re.compile(r"\{% if area_is_new\('frame'\) %\}(.*?)(?=\{% else %\}|\{% endif %\})", re.S)


#: 토큰이 든 묶음. 협력사 화면의 묶음은 bare 를 그대로 끼워 넣는다.
_WITH_TOKENS = ("dist/frame-base.css", "dist/frame-bare.css", "dist/frame-partner.css")


def _tokens_come_first(calls: list[str]) -> bool:
    """새 공용 틀 쪽이 토큰이 든 묶음 · 주문 목록 CSS · erp-pro 묶음을 이 차례로 한 번씩 싣는지."""
    wanted = [name for name in calls if name in (*_WITH_TOKENS, "dist/frame-erp.css")
              or name.startswith("css/foundation/erp-pro")]
    return len(wanted) == 3 and wanted[0] in _WITH_TOKENS and wanted[1:] == [
        "css/foundation/erp-pro/08-order-list-page.css", "dist/frame-erp.css"]


def _stylesheet_links(template: str) -> list[str]:
    """템플릿 안 stylesheet <link> 태그를 나온 순서대로 돌려준다(Jinja 주석은 뺀다)."""
    return _STYLESHEET_LINK_RE.findall(re.sub(r"\{#.*?#\}", "", template, flags=re.S))


def test_token_alias_bridge() -> None:
    """P1-06 토큰 브리지 계약: erp-pro 를 쓰는 모든 화면에 --foms-* 토큰이 erp-pro 보다 먼저 깔린다.

    예전엔 이 계약을 `01-intro-tokens.css` 의 `@import url("../foms-tokens.css")` 글자로 지켰다.
    그 무버전 @import 는 layout_head 의 `?v=` 링크와 URL 이 달라 **같은 파일을 페이지마다 두 번**
    받았다(2026-10-01 성능 원장 P2 첫 로드 ③). 지키려던 것은 글자가 아니라 아래 세 가지다.

    1) 브리지 변수(`--foms-bridge-erp-*`)가 그대로 있다.
    2) erp-pro.css 를 싣는 템플릿은 **전부** foms-tokens.css 를 한 번, erp-pro.css **바로 앞**
       stylesheet 로 싣는다 — 옛 @import 자리(erp-pro 첫 규칙 앞)와 같은 캐스케이드 순서다.
       이 검사는 템플릿 전체를 훑으므로 새 레이아웃이 토큰 없이 erp-pro 만 실으면 여기서 걸린다.
    3) 토큰 링크는 어디서나 `asset_url` 로 만든다(주소가 하나라 화면을 옮겨 다녀도 캐시 한 칸).

    erp-pro 는 묶음 조각(`css_bundles/erp-pro.html`)을 끼워서 싣는다. 그래서 끼우는 줄을 erp-pro 자리로 본다.
    """
    tokens = (ROOT / "static/css/foundation/erp-pro/01-intro-tokens.css").read_text(encoding="utf-8")
    assert "--foms-bridge-erp-primary: var(--erp-primary)" in tokens
    code = re.sub(r"/\*.*?\*/", "", tokens, flags=re.S)
    assert "@import" not in code, "01-intro-tokens.css 가 다시 @import 한다 — 토큰 이중 다운로드"

    users = 0
    for path in sorted((ROOT / "templates").rglob("*.html")):
        if path in (CSS_BUNDLE_DIR / "erp-pro.html", NEW_FRAME_STYLES):
            continue
        whole = path.read_text(encoding="utf-8")
        source = _NEW_FRAME_SIDE_RE.sub("", whole)
        new_side = asset_calls("".join(_NEW_FRAME_SIDE_RE.findall(whole)))
        if any(name == "dist/frame-erp.css" or name.startswith("css/foundation/erp-pro") for name in new_side):
            assert _tokens_come_first(new_side), f"{path.relative_to(ROOT).as_posix()}: 새 공용 틀 쪽의 차례가 다르다"
        direct = [c for c in asset_calls(source) if c == "css/foundation/erp-pro.css" or c.startswith("css/foundation/erp-pro/")]
        assert not direct, f"{path.relative_to(ROOT).as_posix()}: erp-pro 를 묶음 조각 없이 바로 싣는다 {direct}"
        links = _stylesheet_links(source.replace(_ERP_PRO_INCLUDE, '<link rel="stylesheet" data-erp-pro-bundle>'))
        erp_idx = [i for i, ln in enumerate(links) if "data-erp-pro-bundle" in ln]
        if not erp_idx:
            continue
        users += 1
        rel = path.relative_to(ROOT).as_posix()
        tok_idx = [i for i, ln in enumerate(links) if "css/foundation/foms-tokens.css" in ln]
        assert len(erp_idx) == 1, f"{rel}: erp-pro 묶음을 {len(erp_idx)}번 끼운다"
        assert len(tok_idx) == 1, f"{rel}: foms-tokens.css 링크가 {len(tok_idx)}개(정확히 1개여야 한다)"
        assert tok_idx[0] == erp_idx[0] - 1, (
            f"{rel}: foms-tokens.css 가 erp-pro.css 바로 앞 stylesheet 가 아니다 — 캐스케이드 순서 변경"
        )
        assert asset_url_call("css/foundation/foms-tokens.css") in links[tok_idx[0]], f"{rel}: foms-tokens.css 를 asset_url 로 싣지 않는다"
    # 새 공용 틀은 토큰과 erp-pro 를 제 묶음으로 싣는다. 주문 목록 CSS 는 토큰이 든 묶음 뒤에 온다.
    assert _tokens_come_first(asset_calls(NEW_FRAME_STYLES.read_text(encoding="utf-8"))), "새 공용 틀이 토큰보다 erp-pro 를 먼저 싣는다"
    assert users >= 2, "erp-pro.css 를 싣는 템플릿(layout_head·WAM)을 못 찾았다 — 정규식 확인"
    assert "css/foundation/erp-pro.css" in css_bundle("erp-pro")


def test_foms_kv_macro_deeplinks() -> None:
    macro = (ROOT / "templates/macros/foms_kv.html").read_text(encoding="utf-8")
    assert "tel:" in macro
    assert "map.kakao.com" in macro
    assert "mailto:" in macro


def test_wizard_alpine_validation_and_multi_product() -> None:
    shell = (ROOT / "templates/orders/wizard/wizard_shell.html").read_text(encoding="utf-8")
    assert 'x-data="fomsWizardValidation"' in shell
    step1 = (ROOT / "templates/orders/wizard/step1_basic.html").read_text(encoding="utf-8")
    assert "foms-wizard__error" in step1
    step2 = (ROOT / "templates/orders/wizard/step2_products.html").read_text(encoding="utf-8")
    assert "foms-wizard-add-product" in step2
    js = (ROOT / "static/js/foms/wizard.js").read_text(encoding="utf-8")
    assert "cloneProductCard" in js
    assert "applyAlpineErrors" in js
    assert "css/components/foms-kv-row.css" in css_bundle("foms-mobile-surfaces")


def test_wizard_product_card_renumber_and_remove() -> None:
    """복제 카드 헤더 번호 재매김 + 카드 삭제 버튼 계약."""
    step2 = (ROOT / "templates/orders/wizard/step2_products.html").read_text(encoding="utf-8")
    assert "data-foms-product-remove" in step2
    js = (ROOT / "static/js/foms/wizard.js").read_text(encoding="utf-8")
    assert "renumberProductCards" in js
    assert '[data-foms-product-remove]' in js
    item_js = (ROOT / "static/js/foms/product-item.js").read_text(encoding="utf-8")
    # 헤더 삭제 버튼 클릭은 접기/펴기 토글이 아니다.
    assert "data-foms-product-remove" in item_js
    css = (ROOT / "static/css/components/foms-product-item.css").read_text(encoding="utf-8")
    assert "foms-product-item__remove" in css


def test_c14_product_item_contract() -> None:
    js = (ROOT / "static/js/foms/product-item.js").read_text(encoding="utf-8")
    assert "fomsProductItem" in js
    assert "foms-product-item--collapsed" in js
    edit = (ROOT / "templates/orders/edit_order.html").read_text(encoding="utf-8")
    assert "foms-product-item.css" in edit


def test_build_split_master_cards() -> None:
    from foms.services.foms_split_view import build_split_master_cards

    cards = build_split_master_cards(
        [{"id": 1, "customer_name": "A", "product": "장"}],
        active_order_id=1,
    )
    assert cards[0]["active"] is True
    assert cards[0]["detail_href"] == "/edit/1?open=erp-order&pane=1"
    assert cards[0]["edit_href"] == "/edit/1?open=erp-order"
