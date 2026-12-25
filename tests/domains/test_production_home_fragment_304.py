"""생산 첫 화면 셸 조각 304 — 아무것도 안 바뀌면 If-None-Match 에 304, 바뀌면 200(2026-11-22 터치 감사 D3).

예전엔 본문의 받은 시각(``data-loaded-at`` · 'HH:MM 에 받음', 초 단위)과 파트 판의 첫 받아 오기 기준 시각(``data-pp-since``)이
요청마다 달라 같은 화면도 늘 200 이었다(같은 조각 세 번 = ETag 세 개). 받은 시각은 본문에서 빼고(셸이 #main-content 에 적는다),
기준 시각은 본문에 두되 ETag 재료에서 뺀다(``foms.web.production.home._ETAG_VOLATILE``). 시드 · 로그인 도우미는 파트 화면 시험 것.
"""
from __future__ import annotations

import datetime
import difflib
import re
import time

import pytest

from db import db_session
from models import Order
from tests.domains.test_production_parts_screen import _seed_day
from tests.support.production_factory_seed import PC, TABLET, factory_user, mixed_order, set_cookies
from tests.support.production_floor_assets import split_assets
from tests.support.production_floor_paths import swap
from tests.support.production_open_home import HOME, PHONE, cohort  # noqa: F401 — 픽스처
from tests.support.production_orders import lead, user_of, worker
from tests.support.production_part_claim_seed import login, make_order


# --------------------------------------------------------------------------- #
# 셸 조각 304(11-22 터치 감사 D3) — 받은 시각 · 첫 받아 오기 기준 시각 때문에 늘 200 이던 것
# --------------------------------------------------------------------------- #
_SHELL = {"X-FOMS-ERP-SHELL": "1", "X-Requested-With": "XMLHttpRequest"}


def _frag(client, url: str, etag: str | None = None):
    headers = dict(_SHELL, **({"If-None-Match": etag} if etag else {}))
    return client.get(url + ("&" if "?" in url else "?") + "foms_shell=fragment", headers=headers)


@pytest.mark.parametrize("who", ["part", "readonly", "pc", "pc_writer"])
def test_home_fragment_answers_304_until_something_changes(client, cohort, who):
    me, park = worker("cut", name="김재단"), worker("cut", name="박재단")
    ids = _seed_day(me, park)
    if who == "part":
        login(client, me)
        url = HOME + "?tab=parts"  # 파트 계정 판 = 도면 카드 화면(2026-11-29)
    elif who == "readonly":
        login(client, worker(None, name="상담", team="CS"))
        url = HOME + "?tab=parts&part=cut"
    elif who == "pc":
        login(client, worker(None, name="상담", team="CS"))  # PC 보기 전용(쓰기 팀 아님)
        url = HOME + "?tab=all"
    else:
        # 쓰기 팀 PC — [고치기] 단추의 서버 시각(data-foms-prod-edit-now · 초 단위)이 본문에 있다. 11-23 까지는 이 값이 ETag 에
        # 들어가 늘 200 이었고 운영 올림 perf-gate 의 조건부 304 확인이 초 경계에 따라 떨어졌다. 값은 본문에 두고 ETag 재료에서만
        # 뺀다. 전제: foms-production-edit.js 가 단추마다 받은 때부터 흐른 시간만 더하므로 304 로 옛 단추가 남아도 쿠키 시각은
        # 과거 쪽으로만 어긋난다(앞날 값 없음 — 서버는 pc_view.EDIT_CLOCK_SKEW_SECONDS 초 앞선 값까지만 받는다).
        login(client, me)
        url = HOME + "?tab=all"
    set_cookies(client, PC if who.startswith("pc") else TABLET)
    first = _frag(client, url)
    body = first.get_data(as_text=True)
    assert first.status_code == 200 and first.headers.get("X-FOMS-ERP-FRAGMENT") == "1"
    assert "data-loaded-at" not in body and not re.search(r"\d\d:\d\d 에 받", body), "받은 시각은 본문에 없다"
    assert ("data-pp-since=" in body) is (who in ("part", "readonly")), "카드 판이 있는 화면은 첫 받아 오기 기준 시각을 그대로 싣는다"
    stamp = re.search(r'data-foms-prod-edit-now="(\d+)"', body)
    assert (stamp is not None) is (who == "pc_writer"), "[고치기] 단추의 서버 시각은 쓰기 팀 PC 본문에만 있다"
    etag = first.headers["ETag"]
    time.sleep(1.1)  # 예전 data-loaded-at · [고치기] 서버 시각은 초 단위 — 1초 넘겨야 그것만으로도 달라진다
    if stamp:  # 본문 값은 여전히 요청마다 새 서버 시각이다(ETag 만 같다)
        fresh = _frag(client, url)
        assert fresh.headers["ETag"] == etag
        assert int(re.search(r'data-foms-prod-edit-now="(\d+)"', fresh.get_data(as_text=True)).group(1)) > int(stamp.group(1))
    again = _frag(client, url, etag)
    assert again.status_code == 304, "아무것도 안 바뀌었으면 304"
    # 대조군: 바뀌면 200 · 다른 ETag
    order = db_session.get(Order, ids["b"])
    order.customer_name = "늘봄새이름"
    sd = dict(order.structured_data)
    sd["parties"] = {"customer": {"name": "늘봄새이름", "phone": "010-0000-0000"}}
    order.structured_data = sd
    db_session.commit()
    changed = _frag(client, url, etag)
    assert changed.status_code == 200 and changed.headers["ETag"] != etag
    assert "늘봄새이름" in changed.get_data(as_text=True)


def test_negative_control_since_in_etag_breaks_304(client, cohort, monkeypatch):
    """음성 대조군: 기준 시각을 ETag 에서 빼지 않으면(아무것도 안 거르는 식) 같은 화면도 늘 200 이다.

    기준 시각의 시계(``part_sync_cursor`` 가 읽는 ``now_utc_naive``)를 시험이 쥔다. 실제 시계에 맡기면 두 요청이
    같은 눈금(Windows 약 15ms)에 들어 기준 시각이 같아지고, 그러면 304 가 나와 대조군이 거짓으로 깨졌다.
    """
    clock = {"now": datetime.datetime(2026, 11, 22, 1, 2, 3, 456000)}
    swap(monkeypatch, "board_now", lambda: clock["now"])
    me, park = worker("cut", name="김재단"), worker("cut", name="박재단")
    _seed_day(me, park)
    login(client, me)
    set_cookies(client, TABLET)
    swap(monkeypatch, "_ETAG_VOLATILE", re.compile(rb"(?!)"))
    first = _frag(client, HOME + "?tab=parts")
    first_since = re.search(r'data-pp-since="([^"]*)"', first.get_data(as_text=True)).group(1)
    clock["now"] += datetime.timedelta(seconds=30)  # 다음 받아 오기 — 바뀐 것은 기준 시각뿐
    second = _frag(client, HOME + "?tab=parts", first.headers["ETag"])
    assert second.status_code == 200 and second.headers["ETag"] != first.headers["ETag"]
    second_body = second.get_data(as_text=True)
    assert f'data-pp-since="{first_since}"' not in second_body and "data-pp-since=" in second_body
    # 같은 대조 화면도 기준 시각만 같으면 304 — 위의 200 은 기준 시각이 ETag 에 섞인 탓이다(다른 까닭이 아님)
    assert _frag(client, HOME + "?tab=parts", second.headers["ETag"]).status_code == 304


# --------------------------------------------------------------------------- #
# 새 코드가 옛 코드와 같은 답을 하는지 — 사람 · 기기 · 주소마다 두 번 열어 견준다
# --------------------------------------------------------------------------- #
_OTHER_AREAS = "production_steps,production_marks,production_materials,packing,remake"
#: 여는 때마다 달라지는 값(만든 시각 · 토큰 · 걸린 시간). 견주기 전에 가린다.
_MOVING = re.compile(r'(data-foms-prod-edit-now|data-pp-since|nonce|name="csrf_token" value|name="csrf-token" content)="[^"]*"')
_HEADERS = ("Content-Type", "Cache-Control", "Location", "Vary", "X-FOMS-ERP-FRAGMENT", "X-FOMS-HOME-DAY", "X-FOMS-HOME-PANEL")
#: 화면을 열어 보는 사람들. 이름은 시험이 지은 것이다.
_PEOPLE = {
    "cutter": lambda: worker("cut", name="김재단"),
    "both": lambda: worker("cut", name="이둘다", parts=("cut", "assemble")),
    "lead": lambda: lead(name="박반장"),
    "english": lambda: _in_english(worker("assemble", name="Worker")),
    "second": lambda: factory_user("둘째", factory=2, part="cut"),
    "viewer": lambda: worker(None, name="상담", team="CS"),
    "admin": lambda: worker(None, name="관리자", role="ADMIN"),
}


def _in_english(person):
    user_of(person).production_lang = "en"
    db_session.commit()
    return person


def _asks(ids: list[int]) -> list[str]:
    """첫 화면을 여는 주소 — 탭마다, 날마다, 조각마다, 그리고 틀린 값."""
    parts = [f"tab=parts&part={part}{more}" for part in ("cut", "assemble", "inspect") for more in ("", "&day=none", "&factory=2")]
    panels = [f"tab=steps&view=panel&step={step}{more}" for step in ("cut", "edge", "assemble", "inspect", "wrong") for more in ("", "&done=all")]
    days = [f"tab={tab}&view=day&day={day}" for tab in ("date", "parts") for day in ("none", "past", "2026-01-02", "wrong")]
    tabs = [f"tab={tab}" for tab in ("date", "steps", "changes", "all", "parts", "mine", "crew", "defects", "wrong")]
    picked = [f"tab={tab}&order={order}" for tab in ("date", "steps", "parts") for order in (ids[0], ids[-1], 99999999, "x")]
    return ["", *tabs, *parts, *panels, *days, *picked, f"tab=parts&part=cut&order={ids[0]}", "view=counts", "tab=all&view=counts"]


def _answers(client, url: str) -> tuple:
    response = client.get(url)
    lines, scripts, styles = split_assets(_MOVING.sub(r"\1", response.get_data(as_text=True)))
    return response.status_code, {k: response.headers.get(k) for k in _HEADERS}, bool(response.headers.get("ETag")), scripts, styles, lines


def _seed_every_kind() -> list[int]:
    me, park = worker("cut", name="박재단"), worker("assemble", name="최조립")
    ids = [seed.id if hasattr(seed, "id") else seed for seed in _seed_day(me, park).values()]
    ids += [mixed_order().id, make_order(2, steps_done=("cut",)).id, make_order(1, steps_done=("cut", "edge", "assemble")).id]
    return ids


@pytest.fixture
def fresh_request_limits(app):
    """한 시간에 받는 요청 수를 앞뒤로 비운다. 화면을 많이 여는 시험이라 다른 시험까지 429 로 막을 수 있다."""
    def _empty():
        for limiter in app.extensions.get("limiter", set()):
            limiter.reset()

    _empty()
    yield
    _empty()


@pytest.fixture
def templates_read(app, monkeypatch):
    """화면을 그리며 읽은 템플릿 이름."""
    names: list[str] = []
    load = app.jinja_env._load_template
    monkeypatch.setattr(app.jinja_env, "_load_template", lambda name, env_globals: names.append(name) or load(name, env_globals))
    return names


@pytest.mark.usefixtures("fresh_request_limits")
@pytest.mark.parametrize("device", [PC, TABLET, PHONE], ids=["pc", "tablet", "phone"])
@pytest.mark.parametrize("who", list(_PEOPLE))
def test_new_home_answers_the_same(client, cohort, monkeypatch, templates_read, who, device):
    ids = _seed_every_kind()
    login(client, _PEOPLE[who]())
    set_cookies(client, device)
    urls = [f"{HOME}?{ask}" for ask in _asks(ids)]
    urls += [f"{HOME}?tab={tab}&foms_shell=fragment" for tab in ("date", "steps", "all")]
    urls += [f"/erp/production/sheet/{oid}{more}" for oid in (*ids, 99999999) for more in ("", "?day=2026-01-02")]
    urls += ["/api/production/alarms"]
    seen = set()
    for url in urls:
        monkeypatch.setenv("FOMS_NEW_AREAS", _OTHER_AREAS)
        old = _answers(client, url)
        monkeypatch.setenv("FOMS_NEW_AREAS", f"{_OTHER_AREAS},production_floor")
        templates_read.clear()
        new = _answers(client, url)
        old_files = {name for name in templates_read if name.startswith("production/")}
        assert not old_files, f"새 화면이 옛 템플릿을 읽는다: {url} {sorted(old_files)}"
        gap = [line for line in difflib.unified_diff(old[-1], new[-1], "old", "new", n=0, lineterm="")]
        assert new[:-1] == old[:-1] and not gap, "\n".join([url, str(old[:-1]), str(new[:-1]), *gap[:20]])
        seen.add(old[0])
    assert 200 in seen, "모두 막히면 견준 것이 없다"
