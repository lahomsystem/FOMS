"""섞인 주문 작업 시트 — 보는 사람 공장 도면이 먼저(2공장 계정 2공장 먼저 · 1공장 계정 1공장 먼저 · 관리자 그대로). 번호는 원래 그대로."""
from __future__ import annotations

from types import SimpleNamespace

from foms.services.production_sheet_view import _prod_sheet_drawing_files


def _user(*, factory=None, role="STAFF", parts=("cut",)):
    return SimpleNamespace(team="PRODUCTION", role=role, production_factory=factory, production_parts=list(parts) if parts else None,
                           production_part=parts[0] if parts else None, production_lead=None, is_active=True,
                           partner_org_id=None, id=9)


def _sd():
    # 도면 1 = 1공장, 2 = 2공장, 3 = 1공장, 4 = 2공장 (시트 신원으로 2공장 지정)
    return {
        "drawing_current_files": [{"key": f"d/{n}.PNG", "filename": f"{n}.PNG", "sheet_id": f"s{n}"} for n in range(1, 5)],
        "drawing_factory": {"sheets": {"s2": 2, "s4": 2}},
    }


def _keys(files):
    return [f["key"] for f in files]


def test_2공장_계정은_2공장_도면이_먼저_번호는_그대로() -> None:
    files = _prod_sheet_drawing_files(_sd(), _user(factory=2))
    assert _keys(files) == ["d/2.PNG", "d/4.PNG", "d/1.PNG", "d/3.PNG"]
    assert [f["no"] for f in files] == [2, 4, 1, 3]


def test_1공장_계정은_지금처럼_1공장_먼저() -> None:
    files = _prod_sheet_drawing_files(_sd(), _user(factory=None))
    assert _keys(files) == ["d/1.PNG", "d/3.PNG", "d/2.PNG", "d/4.PNG"]
    assert [f["no"] for f in files] == [1, 3, 2, 4]


def test_관리자와_보기만_계정은_도면_번호_순_그대로() -> None:
    for user in (_user(role="ADMIN", factory=2), _user(parts=None), None):
        files = _prod_sheet_drawing_files(_sd(), user)
        assert _keys(files) == ["d/1.PNG", "d/2.PNG", "d/3.PNG", "d/4.PNG"]
        assert [f["no"] for f in files] == [1, 2, 3, 4]


def test_한_공장_주문은_순서가_안_바뀐다() -> None:
    sd = {"drawing_current_files": [{"key": f"d/{n}.PNG", "filename": f"{n}.PNG"} for n in range(1, 4)]}
    assert _keys(_prod_sheet_drawing_files(sd, _user(factory=2))) == ["d/1.PNG", "d/2.PNG", "d/3.PNG"]
