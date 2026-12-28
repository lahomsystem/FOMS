"""구역 나누기 도구(tools/qa/areas.py)가 파일을 제 구역에 넣는지 본다."""
from __future__ import annotations

from pathlib import Path

import pytest

from tools.qa import areas
from tools.qa.areas import OWNERS, ROOT, SHARED, area_of, areas_of, is_product, owners, tracked, unowned


def make_area(root: Path, folder: str, source: str) -> None:
    init = root / "foms/areas" / folder / "__init__.py"
    init.parent.mkdir(parents=True)
    init.write_text(source, encoding="utf-8")


def make_table(root: Path, *rows: str) -> None:
    table = root / OWNERS
    table.parent.mkdir(parents=True)
    table.write_text("\n".join(["파일\t구역\t새 폴더\t메모", *rows]) + "\n", encoding="utf-8")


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
    "templates/partials/shared/foms_app_shell.html",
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
    ("foms/services/orders/quest_transition_service.py", "주문"),
    ("foms/api/quest.py", "주문"),
    ("foms/api/drawing/request_drawer.py", "도면"),
    ("foms/services/files/share_links.py", "파일 · 공유 링크"),
])
def test_what_belongs_to_an_area_stays_there(path: str, area: str) -> None:
    assert area_of(path) == area


def test_the_table_wins_over_the_words_in_the_path(tmp_path: Path) -> None:
    make_table(tmp_path, "foms/services/drawing_note.py\t생산\tproduction_marks\t", "foms/web/pair.py\t알림\talerts\t함수로 갈림",
               "foms/web/pair.py\t도면\tdrawing_fix\t함수로 갈림")
    assert area_of("foms/services/drawing_note.py", tmp_path) == "생산"
    assert area_of("foms/web/pair.py", tmp_path) == "알림"
    assert areas_of("foms/web/pair.py", tmp_path) == ["알림", "도면"]
    assert area_of("foms/services/drawing_other.py", tmp_path) == "도면"


def test_only_files_nobody_took_are_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # 표에만 있고 이미 지운 파일(gone.py)은 말없이 지나간다. 다른 창의 배포를 막으면 안 된다.
    make_table(tmp_path, "foms/services/taken.py\t주문\torder_rules\t", "foms/services/gone.py\t주문\torder_rules\t")
    make_area(tmp_path, "sample", 'OLD_AREA = "정산"\n')
    monkeypatch.setattr(areas, "tracked", lambda _root: [
        "foms/services/taken.py", "foms/services/fresh.py", "foms/areas/sample/api.py", "templates/sample/page.html",
        "templates/orders/fresh.html", "foms/core/files.py", "tests/test_x.py", "static/vendor/lib.js"])
    assert unowned(tmp_path) == ["foms/services/fresh.py", "templates/orders/fresh.html"]


def test_the_table_names_real_areas_and_shares_a_file_only_on_purpose() -> None:
    rows = [line.split("\t") for line in (ROOT / OWNERS).read_text(encoding="utf-8").splitlines()[1:]]
    names = {SHARED, "바깥 코드", *(name for name, _ in areas.AREAS)}
    assert {len(row) for row in rows} == {4}
    assert {row[1] for row in rows} <= names
    assert not [row for row in rows if not row[2]]
    shared = {name for name, areas_ in owners(ROOT).items() if len(areas_) > 1}
    assert all(row[3].startswith("함수로 갈림") == (row[0] in shared) for row in rows)
    assert len({(row[0], row[1]) for row in rows}) == len(rows)


def test_most_product_files_are_in_the_table() -> None:
    # 새로 생긴 파일 몇 개로는 빨개지지 않는다. 표를 못 읽거나 이름이 통째로 어긋난 때만 잡는다.
    product = [f for f in tracked(ROOT) if is_product(f)]
    assert len(unowned(ROOT)) < len(product) * 0.1
