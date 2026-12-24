"""설치 시공비 달 자료(회계 화면) — 기사님 전화번호(``phone``)가 실린다(2026-12-19, [기사님께 전화] 단추).

- 설정의 기사님에 계정이 붙어 있으면 그 계정의 ``installation_workers`` 행 번호, 없으면 이름이 같은 활성 행 번호.
- 번호가 없거나 비활성 행이면 빈 글.

저장소가 공개라 번호는 모두 지어낸 값(010-0000-0000 꼴)이다. 준비 방식은 ``test_installer_pay_closing.py`` 를 따른다.
"""
from __future__ import annotations

from db import db_session
from models import InstallationWorker
from tests.domains.test_installer_pay_closing import (  # noqa: F401 — fakes · ctx 는 픽스처
    _person,
    _view,
    ctx,
    fakes,
)


def _worker(name, phone, *, user_id=None, active=True, tag="A"):
    db_session.add(InstallationWorker(external_worker_id=f"PH-{tag}-{name}", display_name=name, phone=phone,
                                      user_id=user_id, is_active=active))
    db_session.commit()


def test_phone_comes_by_account_or_by_name(ctx):
    _worker("다른이름", "010-0000-0001", user_id=ctx.user.id)   # 가가 — 계정으로 찾는다(이름은 달라도)
    _worker("나나", "010-0000-0002")                            # 나나 — 계정이 없어 이름으로 찾는다
    view = _view(ctx.client)
    assert _person(view, "가가")["phone"] == "010-0000-0001"
    assert _person(view, "나나")["phone"] == "010-0000-0002"


def test_phone_is_empty_when_none_or_inactive(ctx):
    _worker("라라", "010-0000-0003", active=False)   # 쉬는 행은 쓰지 않는다
    view = _view(ctx.client)
    assert _person(view, "라라")["phone"] == ""
    assert _person(view, "가가")["phone"] == ""
