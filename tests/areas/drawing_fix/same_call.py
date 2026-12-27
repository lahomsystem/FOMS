"""DB 를 쓰지 않는 함수를 옛것과 새것에 똑같이 시켜 견주는 준비물."""

from __future__ import annotations

import copy
from types import ModuleType, SimpleNamespace
from typing import Any

from models import User

ORDER_ID = 7
AT = "2026-11-25T05:10:00Z"

#: 이름마다 (팀, 권한, 그 밖의 칸).
_PEOPLE: dict[str, tuple[str | None, str, dict[str, Any]]] = {
    "admin": (None, "ADMIN", {}),
    "drawer": ("DRAWING", "STAFF", {}),
    "viewer": ("DRAWING", "VIEWER", {}),
    "sales": ("SALES", "STAFF", {}),
    "lead": ("PRODUCTION", "MANAGER", {"production_lead": True}),
    "lead2": ("PRODUCTION", "MANAGER", {"production_lead": True, "production_factory": 2}),
    "cutter": ("PRODUCTION", "STAFF", {"production_parts": ["cut"], "production_part": "cut", "production_factory": 1}),
    "cutter2": ("PRODUCTION", "STAFF", {"production_parts": ["cut"], "production_part": "cut", "production_factory": 2}),
    "helper": ("PRODUCTION", "STAFF", {}),
    "left": ("PRODUCTION", "MANAGER", {"production_lead": True, "is_active": False}),
}
PEOPLE = ["nobody", *_PEOPLE]
#: 공장에 도면 수정을 요청할 수 있는 사람.
ASKERS = {"admin", "lead", "lead2", "cutter", "cutter2"}


def person(name: str) -> User | None:
    """이름에 맞는 사람. ``nobody`` 는 로그인하지 않은 것이다."""
    if name == "nobody":
        return None
    team, role, more = _PEOPLE[name]
    return User(**{"id": 3, "username": name, "name": "홍길동", "team": team, "role": role, "is_active": True, **more})


def drawing(name: str, **more: Any) -> dict[str, Any]:
    """마법사로 그린 도면 한 장."""
    return {"key": f"orders/{ORDER_ID}/drawing_wizard/exports/{name}.png", "filename": f"{name}.png", "sheet_id": name, **more}


UPLOADED = {"key": f"orders/{ORDER_ID}/drawing/up.pdf", "filename": "up.pdf"}


def sheets_of(*, stage: str = "PRODUCTION", second: tuple[str, ...] = ("s1",), **more: Any) -> dict[str, Any]:
    """도면 셋(시트 s0 · s1, 직접 올린 파일)이 든 주문 자료. ``second`` 는 2공장으로 보낸 시트다."""
    return {"workflow": {"stage": stage}, "drawing_status": "CONFIRMED", "drawing_current_files": [drawing("s0"), drawing("s1"), UPLOADED],
            "drawing_factory": {"sheets": {name: 2 for name in second}, "files": {}}, **more}


def ask(rid: Any = "fr_a1", targets: Any = ("sheet:s1",), numbers: Any = (2,), **more: Any) -> dict[str, Any]:
    """공장이 보낸 고침 요청 한 줄."""
    return {"id": rid, "from": "factory", "targets": list(targets), "numbers": list(numbers), "note": "상판 깊이가 달라요", "photos": [],
            "by_name": "김철수", "at": AT, "state": "open", "checked": False, "resolved": [], **more}


def order_of(sd: Any, stage: str = "PRODUCTION") -> SimpleNamespace:
    """DB 에 넣지 않은 주문."""
    return SimpleNamespace(id=ORDER_ID, structured_data=sd, erp_stage_code=stage, status=stage, is_erp_order=True, partner_org_id=None)


def _run(module: ModuleType, name: str, args: tuple[Any, ...], options: dict[str, Any]) -> tuple[Any, str]:
    """한쪽을 돌린다. 답(또는 멈춘 까닭)과, 넘긴 자료가 어떻게 바뀌었는지를 함께 준다."""
    args, options = ([copy.deepcopy(a) if isinstance(a, (dict, list)) else a for a in args],
                     {k: copy.deepcopy(v) if isinstance(v, (dict, list)) else v for k, v in options.items()})
    try:
        answer = getattr(module, name)(*args, **options)
    except Exception as stop:  # noqa: BLE001 — 멈추는 것까지 같아야 한다
        answer = ("멈춤", type(stop).__name__, str(stop))
    data = [a for a in (*args, *options.values()) if isinstance(a, (dict, list))]
    return answer, repr((answer, data))


def same(old: ModuleType, new: ModuleType, name: str, *args: Any, **options: Any) -> Any:
    """같은 것을 넣어 답과 바뀐 자료가 칸의 차례까지 같은지 보고, 그 답을 돌려준다."""
    want, wanted = _run(old, name, args, options)
    _got, got = _run(new, name, args, options)
    assert got == wanted, name
    return want
