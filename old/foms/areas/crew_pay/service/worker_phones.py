"""기사님 줄에 전화번호를 붙인다."""

from __future__ import annotations

from typing import Any, Iterable, Mapping, Optional

from foms.areas.crew_pay.queries.people import _phone_rows
from foms.areas.crew_pay.schemas.worker_key import norm_name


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
