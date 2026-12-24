"""AS 담당 AS 탭 순수 함수 — 지역 · 동 뽑기, 본인 건 맞추기, 완결 · 미결 단추가 되는 조건(ASINST-01 §3-1 · §4).

이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest

from foms.services.construction.as_board import (
    REGION_OTHER,
    address_city,
    address_dong,
    installer_verdict_denial,
    is_my_as,
    round_verdict,
    week_range,
)
from foms.services.construction.as_installer import (
    account_as_installer,
    as_installer_for_team,
    team_can_be_as_installer,
)


@pytest.mark.parametrize("address, city", [
    ("경기도 수원시 영통구 가짜로 1", "수원"),
    ("경기 양평군 양서면 가짜길 2", "양평"),
    ("서울특별시 강남구 가짜대로 3", "서울"),
    ("서울 마포구 가짜로 4", "서울"),
    ("인천광역시 연수구 가짜로 5", "인천"),
    ("광주광역시 북구 가짜로 6", "광주광역시"),
    ("광주 광산구 가짜로 6", "광주광역시"),  # 광역시를 줄여 쓴 꼴(구 이름으로 가른다)
    ("경기도 광주시 오포읍 가짜로 7", "광주"),
    ("경기 광주시 오포읍 가짜로 7", "광주"),
    ("[16677] 경기 수원시 영통구 가짜로 1", "수원"),  # 우편번호가 앞에 붙은 꼴
    ("(13561) 경기도 성남시 분당구 가짜로 9", "성남"),
    ("경기도 성남시분당구 정자동 1", "성남"),  # 시와 구가 붙은 꼴
    ("경기도 화성시 동탄면 가짜로 10", "화성"),
    ("용인시 수지구 가짜로 8", "용인"),
    ("강동구 가짜로 49길 58, 102-109", "서울"),  # 서울 구만 적은 꼴(운영에 많다)
    ("마포 가짜로 12길 41-7", "서울"),
    ("수원 영통 가짜더샵 103-4202", "수원"),  # '시' 를 뺀 꼴
    ("부천소사 가짜스테이트 204-2104", "부천"),  # 붙여 쓴 꼴
    ("일산서구 가짜로 140", "고양"),  # 동네 이름만
    ("동탄역 가짜 상록 633-1504", "화성"),
    ("경기 남양주 가짜아파트 2210-2004", "남양주"),
    ("914동 603호", REGION_OTHER),
    ("", REGION_OTHER),
    (None, REGION_OTHER),
    ("가짜 아무말", REGION_OTHER),
])
def test_address_city(address, city) -> None:
    assert address_city(address) == city


@pytest.mark.parametrize("address, dong", [
    ("경기도 수원시 영통구 가짜로 1 (영통동)", "영통동"),
    ("경기 양평군 양서면 가짜길 2", "양서면"),
    ("경기도 광주시 오포읍 가짜로 7", "오포읍"),
    ("서울 마포구 가짜로 4", ""),
    ("경기 수원시 영통구 가짜로 1 101동 1203호", ""),  # 아파트 '101동'은 동네가 아니다
    ("(16677) 경기 광주시 오포읍 매산리 12", "오포읍"),
    ("경기도 성남시분당구 정자동 1", "정자동"),
    ("서울 종로구 종로1가 1 가동 101호", "종로1가"),
])
def test_address_dong(address, dong) -> None:
    assert address_dong(address) == dong


def _user(name="가짜기사", username="fake-kim", team="CONSTRUCTION", as_installer=True):
    return SimpleNamespace(name=name, username=username, team=team, as_installer=as_installer, role="STAFF",
                           is_active=True)


def _sd(*, workers=("가짜기사",), visit="2026-12-16", log=None) -> dict:
    return {"shipment": {"construction_workers": list(workers), "as_log": list(log or [])},
            "schedule": {"as_visit": {"date": visit, "time": "10:00"}}}


def test_my_as_matches_name_or_username() -> None:
    assert is_my_as(_sd(), _user())
    assert is_my_as(_sd(workers=("fake-kim",)), _user())
    assert not is_my_as(_sd(workers=("다른기사",)), _user())
    assert not is_my_as(_sd(workers=()), _user())


def test_denial_reasons() -> None:
    today = "2026-12-16"
    assert installer_verdict_denial(_sd(), _user(), today) == ""
    assert installer_verdict_denial(_sd(visit="2026-12-10"), _user(), today) == ""  # 지난 건도 된다
    assert installer_verdict_denial(_sd(visit="2026-12-17"), _user(), today) == "방문 날에 완결 · 미결 단추가 나옵니다."
    assert installer_verdict_denial(_sd(visit=""), _user(), today) == "방문 날에 완결 · 미결 단추가 나옵니다."
    assert installer_verdict_denial(_sd(workers=("다른기사",)), _user(), today) == "다른기사 기사님 건입니다."
    assert installer_verdict_denial(_sd(workers=()), _user(), today) == "아직 기사가 정해지지 않은 건입니다."
    for text in ("번째", "재발"):
        for sd in (_sd(visit="2026-12-17"), _sd(workers=("다른기사",)), _sd(workers=())):
            assert text not in installer_verdict_denial(sd, _user(), today)


def test_round_verdict_sees_only_this_round() -> None:
    resolved = {"id": "v1", "type": "verdict", "verdict": "resolved", "round": 1, "cycle_id": None}
    assert round_verdict(_sd(log=[resolved]))["id"] == "v1"
    unresolved = {"id": "v2", "type": "verdict", "verdict": "unresolved", "round": 1, "cycle_id": None}
    assert round_verdict(_sd(log=[unresolved])) is None  # 미결이면 2회차가 열려 아직 안 정한 상태
    assert round_verdict(_sd(log=[{**resolved, "deleted": True}])) is None


def test_week_range_is_sunday_to_saturday() -> None:
    today = datetime.date(2026, 12, 16)  # 수요일
    assert week_range(None, today) == (datetime.date(2026, 12, 13), datetime.date(2026, 12, 19))
    assert week_range("2026-12-20", today) == (datetime.date(2026, 12, 20), datetime.date(2026, 12, 26))
    assert week_range("엉뚱한 값", today)[0] == datetime.date(2026, 12, 13)


def test_as_installer_only_for_construction_team() -> None:
    assert team_can_be_as_installer("CONSTRUCTION")
    assert not team_can_be_as_installer("CS")
    assert as_installer_for_team("CONSTRUCTION", True) is True
    assert as_installer_for_team("CS", True) is None  # 다른 팀이면 저장하지 않는다
    assert account_as_installer(_user())
    assert not account_as_installer(_user(as_installer=None))
    assert not account_as_installer(_user(team="CS"))
    assert not account_as_installer(None)
