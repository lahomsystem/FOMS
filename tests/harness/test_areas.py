"""구역 나누기 도구(tools/qa/areas.py)가 파일을 제 구역에 넣는지 본다."""
from __future__ import annotations

from pathlib import Path

import pytest

from tools.qa.areas import SHARED, area_of


def make_area(root: Path, folder: str, source: str) -> None:
    init = root / "foms/areas" / folder / "__init__.py"
    init.parent.mkdir(parents=True)
    init.write_text(source, encoding="utf-8")


@pytest.mark.parametrize("path", [
    "foms/areas/my_tasks/__init__.py",
    "foms/areas/my_tasks/service/drawing_files.py",
    "frontend/my_tasks/lib/naver.ts",
    "templates/my_tasks/shell.html",
])
def test_a_new_folder_counts_as_the_area_it_names(tmp_path: Path, path: str) -> None:
    # 읽기만 하고 싣지는 않으므로 없는 이름을 불러도 넘어지지 않는다.
    make_area(tmp_path, "my_tasks", '"""설명"""\nimport no_such_module\n\nTITLE = "내 할 일"\nOLD_AREA = "정산"\n')
    assert area_of(path, tmp_path) == "정산"


@pytest.mark.parametrize(("path", "area"), [
    ("foms/areas/sample/service/drawing.py", "도면"),
    ("templates/sample/shipment.html", "출고"),
    ("foms/areas/sample/service/rows.py", SHARED),
])
def test_a_folder_that_names_nothing_is_sorted_by_its_words(tmp_path: Path, path: str, area: str) -> None:
    make_area(tmp_path, "sample", '"""설명"""\n')
    assert area_of(path, tmp_path) == area


@pytest.mark.parametrize("path", [
    "foms/core/files.py",
    "foms/core/order_doc.py",
    "frontend/shell/overlay-fab.ts",
    "templates/partials/shared/layout_head.html",
    "templates/partials/shared/foms_order_detail_fragment.html",
    "templates/partials/shared/css_bundles/erp-pro.html",
    "foms/services/request_utils.py",
    "foms/services/request_write_guard.py",
    "foms/services/common/request_phase_profile.py",
    "foms/services/security/account_requests.py",
    "templates/auth/password_reset_request.html",
])
def test_the_frame_and_request_helpers_are_shared(path: str) -> None:
    assert area_of(path) == SHARED


@pytest.mark.parametrize(("path", "area"), [
    ("templates/partials/shared/naver_bulk_dispatch_button.html", "네이버"),
    ("templates/partials/shared/notice_popup.html", "알림"),
    ("templates/partials/shared/css_bundles/sheet-factory.html", "생산"),
    ("foms/services/orders/quest_transition_service.py", "도면"),
    ("foms/api/quest.py", "도면"),
    ("foms/api/drawing/request_drawer.py", "도면"),
    ("foms/services/files/share_links.py", "파일 · 공유 링크"),
])
def test_what_belongs_to_an_area_stays_there(path: str, area: str) -> None:
    assert area_of(path) == area
