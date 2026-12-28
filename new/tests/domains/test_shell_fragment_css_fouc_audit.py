"""Shell FOUC audit — page-local CSS in full-page styles/head must also ride in fragment.

erp-shell `preloadFragmentStylesheets` only extracts `<link rel=stylesheet>` from fragment
HTML before #main-content swap. CSS that lives only in `{% block styles %}` / `head_extra`
never loads on bottom-tab / rail first entry.

This module is a static source audit (no HTTP): for each FRAGMENT_READY tab, every
stylesheet token listed in the full-page styles surface must appear in the fragment
template (or a body partial the fragment includes).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from foms.services.common.erp_navigation_contract import ERP_FRAGMENT_READY_PATHS

from tests.support.asset_urls import hashed_asset_ref
from tests.support import board_paths, history_paths
from tests.support.packing_paths import PATHS as PACKING
from tests.support.ship_board_paths import mobile_css
from tests.support.as_board_paths import source as as_source
from tests.support.drawing_workbench_paths import LIST_FRAGMENT, LIST_PAGE

ROOT = Path(__file__).resolve().parents[2]

# path -> (full_page_html, fragment_or_body_html that shell returns)
# Stylesheet tokens are harvested from the full page's styles/head_extra blocks
# (and for pages without those blocks, from known body includes).
_TAB_TEMPLATES: dict[str, tuple[str, tuple[str, ...]]] = {
    "/erp/dashboard": (
        f"templates/{board_paths.PAGE_TEMPLATE}",
        (f"templates/{board_paths.FRAGMENT_TEMPLATE}",),
    ),
    "/erp/measurement": (
        "templates/measurement/dashboard.html",
        ("templates/measurement/partials/dashboard_fragment.html",),
    ),
    "/erp/drawing-workbench": (
        f"templates/{LIST_PAGE}",
        (f"templates/{LIST_FRAGMENT}",),
    ),
    # 9탭의 생산 칸 = 생산 첫 화면(2026-11-21, 설계서 production-pc-viewer §9-5). 화면 CSS 는 두 쪽이 같이 싣는 home_styles 조각에 있다.
    "/erp/production/home": (
        "templates/production/home.html",
        ("templates/production/partials/home_fragment.html", "templates/production/partials/home_styles.html"),
    ),
    "/erp/shipment": (
        "templates/shipment/dashboard.html",
        ("templates/shipment/partials/dashboard_fragment.html",),
    ),
    "/erp/as": (
        "templates/cs/as_dashboard.html",
        (
            "templates/cs/partials/as_dashboard_fragment.html",
            "templates/cs/partials/as_dashboard_body.html",
        ),
    ),
    "/erp/construction/dashboard": (
        "templates/construction/dashboard.html",
        ("templates/construction/partials/dashboard_fragment.html",),
    ),
    "/erp/completion": (
        "templates/cs/completion_dashboard.html",
        (
            "templates/cs/partials/completion_dashboard_fragment.html",
            "templates/cs/partials/completion_dashboard_body.html",
            "templates/cs/partials/completion_styles.html",
        ),
    ),
    "/erp/history/": (
        f"templates/{history_paths.PAGE_TEMPLATE}",
        (
            f"templates/{history_paths.FRAGMENT_TEMPLATE}",
            f"templates/{history_paths.BODY_TEMPLATE}",
        ),
    ),
}

#: 주소를 바로 열 때만 싣는 CSS. 셸로 옮겨 간 다음 화면에만 먹고 제 화면의 모양에는 쓰지 않으니 조각에는 싣지 않는다.
_ONLY_ON_DIRECT_OPEN = {"dist/drawing-workbench-after-first-open.css"}

# 템플릿이 CSS 를 부르는 두 꼴: asset_url('css/….css') · url_for('static', filename='css/….css')
_LINK_RE = re.compile(
    r"""(?:asset_url\(\s*|url_for\(\s*['\"]static['\"]\s*,\s*filename\s*=\s*)['\"]([^'\"]+\.css)['\"]""",
    re.IGNORECASE,
)
_BLOCK_STYLES_RE = re.compile(
    r"\{%\s*block\s+(?:styles|head|head_extra)\s*%\}(.*?)\{%\s*endblock",
    re.IGNORECASE | re.DOTALL,
)


def _read(rel: str) -> str:
    return as_source(rel)


def _page_local_css_from_full(full_html: str) -> list[str]:
    """Collect .css filenames from styles/head/head_extra blocks (not whole file)."""
    blocks = _BLOCK_STYLES_RE.findall(full_html)
    if not blocks:
        return []
    found: list[str] = []
    for block in blocks:
        for name in _LINK_RE.findall(block):
            if name not in found:
                found.append(name)
    return found


def test_fragment_ready_paths_have_template_map():
    """Every FRAGMENT_READY path must be covered by this audit map."""
    assert set(ERP_FRAGMENT_READY_PATHS) == set(_TAB_TEMPLATES.keys())


@pytest.mark.parametrize("path", list(ERP_FRAGMENT_READY_PATHS))
def test_shell_fragment_includes_full_page_stylesheet_links(path: str):
    """Full-page styles/head CSS links must also appear in the shell fragment tree."""
    full_rel, frag_rels = _TAB_TEMPLATES[path]
    full = _read(full_rel)
    required = _page_local_css_from_full(full)
    if not required:
        # Page keeps CSS in body includes (AS/completion/history) or inline only (drawing).
        return

    frag_blob = "\n".join(_read(rel) for rel in frag_rels)
    missing = [name for name in required if name not in frag_blob and name not in _ONLY_ON_DIRECT_OPEN]
    assert not missing, (
        f"{path}: page-local CSS missing from shell fragment → FOUC on first tab entry. "
        f"missing={missing} full={full_rel} fragment={frag_rels}"
    )


@pytest.mark.parametrize(
    "path", ["/erp/dashboard", "/erp/measurement", "/erp/shipment", "/erp/construction/dashboard"]
)
def test_audit_really_collects_page_css(path: str):
    """화면 CSS 를 styles 블록에 직접 적는 네 화면에서는 감사가 볼 CSS 를 실제로 모은다.

    모은 것이 없으면 위 감사는 그냥 통과한다. 템플릿이 CSS 를 부르는 꼴이 바뀌어 감사가 아무것도
    못 읽게 되면 여기서 먼저 걸린다.
    """
    full_rel, _frag_rels = _TAB_TEMPLATES[path]
    assert _page_local_css_from_full(_read(full_rel)), f"{path}: {full_rel} 의 styles 블록에서 CSS 를 하나도 못 읽었다"


def test_audit_reads_both_link_forms():
    """asset_url 과 url_for 로 부른 CSS 를 모두 읽는다."""
    page = (
        "{% block styles %}<link rel=\"stylesheet\" href=\"{{ asset_url('css/x/a.css') }}\">"
        "<link rel=\"stylesheet\" href=\"{{ url_for('static', filename='css/x/b.css') }}\">{% endblock %}"
    )
    assert _page_local_css_from_full(page) == ["css/x/a.css", "css/x/b.css"]


def test_orders_dashboard_fragment_runtime_css(client, monkeypatch):
    """HTTP: orders fragment must carry cs-hero + call-log."""
    from werkzeug.security import generate_password_hash

    from db import db_session
    from models import User

    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    user = User(
        username="fouc_orders_admin",
        password=generate_password_hash("admin"),
        role="ADMIN",
        team="CS",
        name="FOUC Orders Admin",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role

    # 새 현황판은 구역 묶음을 본문에만 싣는다. 머리에 두면 다른 탭으로 갈아 끼운 뒤에도 남는다.
    body_only = board_paths.HERO_CSS_LINK.startswith("dist/")
    for token in (
        f"{board_paths.HERO_CSS_LINK}') }}",
        f"{board_paths.CALL_LOG_CSS_LINK}') }}",
    ):
        assert (token in _read(f"templates/{board_paths.PAGE_TEMPLATE}")) is not body_only
        assert token in _read(f"templates/{board_paths.FRAGMENT_TEMPLATE}")

    frag = client.get(
        "/erp/dashboard?view=fragment",
        headers={"X-FOMS-ERP-SHELL": "1"},
    ).get_data(as_text=True)
    assert hashed_asset_ref(board_paths.HERO_CSS_LINK) in frag
    assert hashed_asset_ref(board_paths.CALL_LOG_CSS_LINK) in frag


def test_shipment_dashboard_fragment_runtime_css(client, monkeypatch):
    """HTTP: shipment fragment must carry packing + shipment-mobile."""
    from werkzeug.security import generate_password_hash

    from db import db_session
    from models import User

    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    user = User(
        username="fouc_shipment_admin",
        password=generate_password_hash("admin"),
        role="ADMIN",
        team="CS",
        name="FOUC Shipment Admin",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    # v2 셸: shipment-mobile + packing 둘 다 렌더. V2 자격=FOMS_V3_SHELL_COHORT(역사적 이름).
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role

    frag = client.get(
        "/erp/shipment?view=fragment",
        headers={"X-FOMS-ERP-SHELL": "1"},
    ).get_data(as_text=True)
    assert hashed_asset_ref(PACKING.get("list_style")) in frag
    assert hashed_asset_ref(mobile_css) in frag


def test_tablet_split_order_detail_fragment_has_wdc_split_css():
    """HTMX tablet split fragment must carry erp-wdc-split.css (no layout head)."""
    frag = _read("templates/partials/shared/foms_order_detail_fragment.html")
    edit = _read("templates/orders/edit_order.html")
    token = "erp-wdc-split.css') }}"
    assert token in edit
    assert token in frag
