"""설치 시공비 달 자료(회계 화면) — 기사님마다 전화번호를 붙인다(2026-12-19, [기사님께 전화] 단추).

번호 출처는 ``installation_workers`` 표(활성 행의 ``phone``)다. 설정의 기사님에 계정(``user_id``)이 붙어 있으면 그 계정의
행으로, 없으면(또는 그 계정 행에 번호가 없으면) 이름 · 별칭이 ``display_name`` 과 같은 활성 행으로 찾는다. 쿼리는 달마다
한 번이다(활성 행 전부를 한 번에 읽어 메모리에서 맞춘다). 읽기만 한다.

회계 화면 응답(``GET /api/installer-pay/month``)에만 붙인다 — 기사님 폰 쪽 자료에는 넣지 않는다.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping, Optional

from foms.services.installer_pay.names import norm_name
from models import InstallationWorker

__all__ = ["attach_phones"]


def _phone_rows(db: Any) -> list:
    return (db.query(InstallationWorker.user_id, InstallationWorker.display_name, InstallationWorker.phone)
            .filter(InstallationWorker.is_active.is_(True), InstallationWorker.phone.isnot(None))
            .order_by(InstallationWorker.id).all())


def _names_of(worker: Mapping[str, Any]) -> list[str]:
    return [n for n in (norm_name(x) for x in [worker.get("name"), *(worker.get("aliases") or [])]) if n]


def attach_phones(db: Any, people: Iterable[dict[str, Any]], settings: Mapping[str, Any]) -> None:
    """사람 사전마다 ``phone`` 을 붙인다(제자리). 번호가 없으면 빈 글."""
    people = list(people or [])
    if not people:
        return
    by_user: dict[int, str] = {}
    by_name: dict[str, str] = {}
    for user_id, display_name, phone in _phone_rows(db):
        text = str(phone or "").strip()
        if not text:
            continue
        if user_id is not None:
            by_user.setdefault(int(user_id), text)
        by_name.setdefault(norm_name(display_name), text)
    owner: dict[str, Optional[int]] = {}   # 이름 · 별칭 → 설정의 계정
    for worker in settings.get("workers") or []:
        if isinstance(worker, Mapping):
            uid = worker.get("user_id")
            for name in _names_of(worker):
                owner.setdefault(name, int(uid) if uid not in (None, "") else None)
    for person in people:
        name = norm_name(person.get("worker"))
        uid = owner.get(name) if name in owner else owner.get(norm_name(person.get("worker_key")))
        phone = by_user.get(uid) if uid is not None else None
        person["phone"] = phone or by_name.get(name) or by_name.get(norm_name(person.get("worker_key"))) or ""
