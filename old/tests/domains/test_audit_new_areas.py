"""새 구역의 함수가 이어받은 쓰기 주소도 감사 기록 검사에 걸리는지 본다."""

from __future__ import annotations

from pathlib import Path

import pytest

from tools.harness import audit_coverage_scan as scanner

_OLD = """\
from flask import Blueprint
from models import SecurityLog
shop_bp = Blueprint("shop", __name__)

@shop_bp.route("/save", methods=["POST"], endpoint="save")
def api_save():
    {body}

@shop_bp.route("/list")
def show():
    return {{}}
"""
_ROUTES = """\
from foms.areas.shop.routes import api
NEW_VIEWS = {**api.NEW_VIEWS}
"""
_API = """\
from ..service import writer
from ..service.writer import save as save_shop

def save():
    {call}

def show():
    return {{}}

NEW_VIEWS = {{"shop.save": save, "shop.show": show}}
"""
_WRITER = """\
from models import SecurityLog

def save():
    {body}
"""
_RECORDS = "SecurityLog(message='고침')"
_SILENT = "return {}"


@pytest.fixture
def classify(tmp_path, monkeypatch):
    """견본 저장소를 만들어 새 구역의 쓰기 주소를 분류한다."""
    monkeypatch.setattr(scanner, "REPO_ROOT", tmp_path)

    def run(old: str, new: str, *, call: str = "return save_shop()", allow: dict[str, str] | None = None, routes: str = _ROUTES):
        files = {
            "foms/api/shop.py": _OLD.format(body=old),
            "foms/areas/shop/routes/__init__.py": routes,
            "foms/areas/shop/routes/api.py": _API.format(call=call),
            "foms/areas/shop/service/__init__.py": "",
            "foms/areas/shop/service/writer.py": _WRITER.format(body=new),
        }
        for name, text in files.items():
            path: Path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        records = scanner.scan_new_areas(tmp_path, allow or {}, scanner._ModuleIndex())
        return [(r["endpoint"], r["methods"], r["classification"]) for r in records]

    return run


@pytest.mark.parametrize("call", ["return save_shop()", "return writer.save()", "return {'go': save_shop}['go']()"])
def test_new_function_is_followed_to_its_record(classify, call):
    """별명 · 모듈을 거친 호출 · 골라 부르기를 모두 따라간다. 읽기 주소는 세지 않는다."""
    assert classify(_RECORDS, _RECORDS, call=call) == [("save", ["POST"], "AUDITED")]


def test_new_function_that_drops_the_record_is_caught(classify):
    assert classify(_RECORDS, _SILENT) == [("save", ["POST"], "UNAUDITED")]


def test_exemption_is_inherited_only_when_the_old_function_records_nothing(classify):
    """면제한 옛 함수가 실제로는 기록을 남긴다면, 새 함수가 빠뜨린 것은 면제가 아니라 잘못이다."""
    allow = {"foms/api/shop.py::api_save": "화면만 다시 그린다"}
    assert classify(_SILENT, _SILENT, allow=allow) == [("save", ["POST"], "EXEMPT")]
    assert classify(_RECORDS, _SILENT, allow=allow) == [("save", ["POST"], "UNAUDITED")]


def test_a_rule_added_without_an_old_address_is_counted(classify):
    routes = """\
from flask import Blueprint
from foms.areas.shop.routes.api import save
shop_new_bp = Blueprint("shop_new", __name__)
shop_new_bp.add_url_rule("/new", view_func=save, methods=["PUT"])
BLUEPRINTS = (shop_new_bp,)
"""
    assert classify(_SILENT, _SILENT, routes=routes) == [("save", ["PUT"], "UNAUDITED")]


@pytest.mark.parametrize("table", ["{'shop.gone': api.save}", "{'shop.save': api.gone}", "dict(api.NEW_VIEWS)"])
def test_a_table_we_cannot_read_stops_the_scan(classify, table):
    """조용히 넘기면 그 주소는 아무도 보지 않게 된다."""
    with pytest.raises(ValueError):
        classify(_RECORDS, _SILENT, routes=f"from foms.areas.shop.routes import api\nNEW_VIEWS = {table}\n")


def test_role_check_does_not_count_as_a_record(tmp_path):
    """권한이 없어 막힌 사람을 적는 것은 저장한 사람을 적는 것이 아니다."""
    path = tmp_path / "routes.py"
    path.write_text(
        "from models import SecurityLog\n\n"
        "def role_required(role):\n    SecurityLog(message='막힘')\n\n"
        "@bp.route('/x', methods=['POST'])\n@role_required('ADMIN')\ndef api_x():\n    return {}\n",
        encoding="utf-8",
    )
    assert [r["classification"] for r in scanner._scan_file(path, {}, scanner._ModuleIndex())] == ["UNAUDITED"]
