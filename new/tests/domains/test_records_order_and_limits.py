"""기록 보기 화면이 무엇을 어떤 차례로 늘어놓고, 어디까지만 훑는지 화면 주소로 본다."""
from __future__ import annotations

import datetime
import re

import pytest

from db import db_session
from models import AccessLog, OrderFieldChange, SecurityLog
from tests.support.client_helpers import client_for_user_id_or_anon
from tests.support.users import create_user

SECURITY = "/security_logs"
FILES = "/admin/file-access-logs"
MOMENT = datetime.datetime(2026, 12, 15, 3)
# 화면이 칸에 띄울 후보를 뽑으려고 훑는 최근 기록 수와, 바뀐 것으로 찾을 때 훑는 최근 변경 수.
RECENT, MATCHES = 5000, 2000


@pytest.fixture
def admin(app):
    with app.app_context():
        client = client_for_user_id_or_anon(app, create_user("rec-admin", "시험관리자", role="ADMIN", returns="id"))
        yield lambda url: client.get(url).get_data(as_text=True)


def _many(model, rows):
    db_session.bulk_insert_mappings(model, rows)
    db_session.commit()


def _change(change_set, path, before="1", after="2"):
    return {"change_set_id": change_set, "order_id": 12, "path": path, "path_template": path, "op": "set",
            "before_value": before, "after_value": after, "created_at": MOMENT}


def _saved(change_set):
    return {"message": f"저장 {change_set}", "action": "ORDER_STRUCTURED_SAVED", "detail": {"change_set": change_set},
            "timestamp": MOMENT}


def _table(html: str) -> str:
    return html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]


def _options(html: str, list_id: str) -> list[str]:
    """거르는 칸에 띄우는 후보를 적힌 차례대로."""
    inside = html.split(f'<datalist id="{list_id}">', 1)[1].split("</datalist>", 1)[0]
    return re.findall(r'<option value="([^"]*)"', inside)


@pytest.fixture
def without_time_index(app):
    """시각 색인을 잠깐 뗀다.

    색인이 있으면 SQLite 는 시각이 같은 줄을 저절로 늦게 남긴 것부터 읽는다. 운영 DB 는 그 차례를 지켜 주지 않는다.
    """
    taken = []

    def take(model, name):
        index = next(index for index in model.__table__.indexes if index.name == name)
        bind = db_session.get_bind()
        db_session.commit()
        index.drop(bind)
        taken.append((index, bind))

    with app.app_context():
        yield take
        db_session.rollback()
        db_session.commit()
        for index, bind in taken:
            index.create(bind)


def test_later_security_record_is_on_top_when_times_are_equal(admin, without_time_index):
    without_time_index(SecurityLog, "ix_security_logs_timestamp_id")
    for message in ("먼저 남긴 기록", "나중에 남긴 기록"):
        _many(SecurityLog, [{"message": message, "timestamp": MOMENT}])
    table = _table(admin(SECURITY))
    assert table.index("나중에 남긴 기록") < table.index("먼저 남긴 기록")


def test_later_file_record_is_on_top_when_times_are_equal(admin, without_time_index):
    without_time_index(AccessLog, "ix_access_logs_timestamp")
    for name in ("먼저연.pdf", "나중연.pdf"):
        _many(AccessLog, [{"action": "FILE_VIEW", "detail": {"storage_key": name}, "timestamp": MOMENT}])
    table = _table(admin(FILES))
    assert table.index("나중연.pdf") < table.index("먼저연.pdf")


def test_files_are_listed_from_the_latest_time(admin):
    """나중에 적힌 줄이라도 연 시각이 앞서면 아래에 놓는다."""
    for name, hour in (("낮에연.pdf", 5), ("아침에연.pdf", 1), ("저녁에연.pdf", 9)):
        _many(AccessLog, [{"action": "FILE_VIEW", "detail": {"storage_key": name}, "timestamp": MOMENT.replace(hour=hour)}])
    table = _table(admin(FILES))
    assert table.index("저녁에연.pdf") < table.index("낮에연.pdf") < table.index("아침에연.pdf")


@pytest.mark.parametrize("url", [SECURITY, FILES])
def test_people_with_the_same_name_are_listed_by_login_id(admin, url):
    create_user("rec-z-same", "같은이름")
    create_user("rec-a-same", "같은이름")
    picker = admin(url).split('<select name="user_id"', 1)[1].split("</select>", 1)[0]
    assert re.findall(r"(rec-[a-z]-same) \(같은이름\)", picker) == ["rec-a-same", "rec-z-same"]


def test_action_choices_come_from_the_latest_records_only(admin):
    old, plain, new = ({"message": "기록", "action": action} for action in ("OLDEST_ACT", "LOGIN_OK", "NEWEST_ACT"))
    second = {"message": "기록", "action": "SECOND_ACT"}
    _many(SecurityLog, [old, second, *[plain] * (RECENT - 2), new])
    assert _options(admin(SECURITY), "action-options") == ["LOGIN_OK", "NEWEST_ACT", "SECOND_ACT"]


def test_changed_field_choices_come_from_the_latest_changes_only(admin):
    paths = ["aaa.oldest", "bbb.second", *["mmm.plain"] * (RECENT - 2), "zzz.newest"]
    _many(OrderFieldChange, [_change("묶음", path) for path in paths])
    assert _options(admin(SECURITY), "changed-field-options") == ["bbb.second", "mmm.plain", "zzz.newest"]


def test_changed_field_choices_are_listed_by_label_then_by_path(admin):
    # 같은 이름이 붙은 경로끼리는 경로 차례다. 경로가 빈 줄은 후보에 넣지 않는다.
    same_label = [
        ["items.*.option_detail", "options"],
        ["manager_name", "parties.manager.name"],
        ["items.*.construction_date", "schedule.construction.date", "scheduled_date"],
        ["items.*.measurement_date", "measurement_date", "schedule.measurement.date"],
    ]
    paths = [path for group in same_label for path in group]
    _many(OrderFieldChange, [_change("묶음", path) for path in [*reversed(paths), ""]])
    shown = _options(admin(SECURITY), "changed-field-options")
    assert sorted(shown) == sorted(paths)
    for group in same_label:
        assert shown[shown.index(group[0]):][:len(group)] == group


def test_change_without_values_is_found_by_its_field(admin):
    """앞뒤 값이 모두 비어 있는 변경도 칸 이름으로는 찾는다."""
    _many(OrderFieldChange, [_change("빈묶음", "items[].width", before=None, after=None)])
    _many(SecurityLog, [_saved("빈묶음")])
    assert "저장 빈묶음" in _table(admin(f"{SECURITY}?changed_field=items[].width"))


def test_search_by_change_looks_at_the_latest_changes_only(admin):
    names = [f"묶음{number:04d}" for number in range(MATCHES + 1)]
    _many(OrderFieldChange, [_change(name, "items[].width") for name in names])
    _many(SecurityLog, [_saved(names[0]), _saved(names[1]), _saved(names[-1])])
    table = _table(admin(f"{SECURITY}?changed_field=items[].width"))
    assert [name for name in (names[0], names[1], names[-1]) if name in table] == [names[1], names[-1]]
