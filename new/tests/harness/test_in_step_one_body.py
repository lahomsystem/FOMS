"""몸을 foms/core 로 옮기고 옛 파일에 이름만 남긴 줄은 in_step.py 가 묻지 않는지 본다."""
from __future__ import annotations

from pathlib import Path

import pytest

from tests.support.moving_code import OLD
from tests.support.two_codes import FOLDER, SEEN, TABLE, TwoCodes
from tools.qa import in_step, leave_names
from tools.qa.areas import SHARED
from tools.qa.in_step_ledger import NO_AREA

CORE = "foms/core/sample.py"
MORE = ("count < LIMIT", "count <= LIMIT")


def core_codes(root: Path, *names: str, area: str = NO_AREA) -> TwoCodes:
    """옛 파일의 이름을 바탕으로 옮긴 저장소. 옛 코드도 아직 그대로다."""
    codes = TwoCodes(root, table={"moves": {CORE: {"about": "표본.", "from": [f"{OLD}:{name}" for name in names]}}})
    codes.move()
    assert codes.run("seen", FOLDER, "--area", area) == 0
    return codes


def leave_only_names(codes: TwoCodes) -> None:
    assert leave_names.main([str(codes.root / TABLE), "--write"], codes.root) == 0


@pytest.fixture
def whole(tmp_path: Path) -> TwoCodes:
    """옛 파일이 통째로 새 모듈을 가리키는 저장소."""
    codes = core_codes(tmp_path, "*")
    leave_only_names(codes)
    return codes


def test_two_bodies_are_still_compared(tmp_path: Path) -> None:
    codes = core_codes(tmp_path, "*")
    codes.change(OLD, *MORE)
    assert codes.gaps() == [f"{OLD}:many → {CORE}:many"]


def test_old_file_that_only_points_is_settled(whole: TwoCodes) -> None:
    assert "sys.modules[__name__]" in whole.read(OLD)
    assert whole.run() == 0
    whole.change(CORE, *MORE)
    assert whole.run() == 0


def test_seen_drops_the_settled_table(whole: TwoCodes) -> None:
    assert f"{OLD}:many" in whole.read(SEEN)
    assert whole.run("seen", FOLDER) == 0
    assert f"{OLD}:many" not in whole.read(SEEN)
    assert whole.run() == 0


def test_settled_table_needs_no_ledger_line(whole: TwoCodes) -> None:
    whole.write(TABLE.replace("rows", "again"), whole.read(TABLE))
    assert whole.run() == 0


def test_names_sent_out_again_are_settled_one_by_one(tmp_path: Path) -> None:
    codes = core_codes(tmp_path, "LIMIT", "many", "label")
    old = codes.read(OLD)
    start, end = old.index("#: 한 번에"), old.index("@lru_cache")
    codes.write(OLD, old[:start] + "from foms.core.sample import LIMIT, many\n\n\n" + old[end:])
    assert codes.run() == 0
    codes.change(OLD, '" 받음"', '" 받았음"')
    assert codes.gaps() == [f"{OLD}:label → {CORE}:label"]


def test_thin_file_in_the_ledger_is_asked_about_once(tmp_path: Path) -> None:
    """표에서 빠졌다고 하지 않고, 파일이 바뀐 것만 묻는다."""
    codes = core_codes(tmp_path, "*", area=SHARED)
    leave_only_names(codes)
    [gap] = [gap for gaps in in_step.look(codes.root).values() for gap in gaps]
    assert gap.what == f"옛 파일이 바뀌었습니다: {OLD}"
    assert codes.run("seen", FOLDER, OLD) == 0
    assert codes.run() == 0


def test_name_left_out_of_a_thin_file_is_told(tmp_path: Path) -> None:
    codes = core_codes(tmp_path, "LIMIT", "many", "label", "saved")
    codes.write(OLD, "from foms.core.sample import LIMIT, label, many\n")
    assert codes.gaps() == [f"{OLD}:saved"]


def test_name_that_points_nowhere_is_still_told(tmp_path: Path) -> None:
    codes = core_codes(tmp_path, "LIMIT", "many", "label", "saved")
    codes.write(OLD, codes.read(OLD).partition("def saved")[0])
    assert codes.gaps() == [f"{OLD}:saved"]
