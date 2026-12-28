"""설치 시공비 설정 중 '기사님 폰' 칸 — 보일 범위(phone_level)와 사무실 전화(office_phone).

``settings.py`` 가 500줄 래칫에 가까워 검사 · 정리만 여기로 뺐다. 틀린 값은 :class:`ValueError` 로 알리고,
``settings.py`` 가 화면에 보일 거부 이유로 바꿔 던진다.
"""
from __future__ import annotations

import re
from typing import Any

#: 기사님 폰에 보일 범위 — off = 안 보임, daily = 일 마감한 날만(처음 값, 사장님 12-27 "일 마감 후 시공자들에게 당일 마감
#: 정산 보이게"), basic = 한 일 · 금액만, all = 전부. 옛 처음 값 hidden(12-22 "못보게 막아")은 daily 로 읽는다 — 일 마감을
#: 하기 전에는 아무것도 보이지 않으므로 그때 막은 뜻도 그대로 지킨다.
#: 저장 칸은 ``phone_level`` 이다. 옛 칸 ``phone_visibility`` 는 처음부터 '전부'로 저장돼 있어 읽지 않는다
#: — 새 칸이 비어 있으면 일 마감한 날만 보인다.
PHONE_OFF, PHONE_DAILY = "off", "daily"
PHONE_LEVEL_VALUES: tuple[str, ...] = (PHONE_OFF, PHONE_DAILY, "basic", "all")
MSG_PHONE_HIDDEN = "지금은 폰에서 시공비를 볼 수 없습니다. 궁금한 점은 사무실에 말씀해 주세요."
OFFICE_PHONE_MAX = 20
_PHONE_RE = re.compile(r"^[0-9\- ]*$")


def clean_phone_level(value: Any) -> str:
    """``off`` | ``daily`` | ``basic`` | ``all``. 비었거나 옛 값(``hidden``)이거나 엉뚱한 값은 ``daily``."""
    text = str(value if value is not None else "").strip().lower()
    return text if text in PHONE_LEVEL_VALUES else PHONE_DAILY


def phone_level_of(settings: Any) -> str:
    """저장된 시공비 설정 값에서 폰에 보일 범위. 설정 줄이 없으면 처음 값(``daily``)."""
    return clean_phone_level(settings.get("phone_level") if isinstance(settings, dict) else None)


def phone_is_hidden(settings: Any) -> bool:
    """시공비 설정 값이 기사님 폰을 막아 둔 상태인지. 폰 화면 · 홈 칸 · 서랍 · 문의 · 답 알림이 같이 쓰는 정본."""
    return phone_level_of(settings) == PHONE_OFF


def clean_office_phone(value: Any) -> str:
    """사무실 전화 — 숫자 · 하이픈 · 공백만, 20자까지. 비면 빈 글. 어긋나면 ``ValueError``."""
    text = str(value if value is not None else "").strip()
    if not text:
        return ""
    if len(text) > OFFICE_PHONE_MAX or not _PHONE_RE.match(text):
        raise ValueError(f"사무실 전화는 숫자와 하이픈으로 {OFFICE_PHONE_MAX}자까지 적어 주세요.")
    return text


def clean_pay_day(value: Any) -> int | None:
    """돈 드리는 날 — 매달 1~31 정수. 비었거나 범위 밖 · 숫자 아님은 ``None``."""
    if isinstance(value, bool):
        return None
    try:
        day = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return day if 1 <= day <= 31 else None


def clean_phone_fields(payload: dict[str, Any], previous: dict[str, Any]) -> dict[str, Any]:
    """폰 칸 셋 — 화면이 안 보낸 칸은 저장돼 있던 값을 지킨다(없으면 처음 값). 전화가 어긋나면 ``ValueError``."""
    def pick(key: str, fallback: Any) -> Any:
        return payload[key] if key in payload else previous.get(key, fallback)
    return {"phone_level": clean_phone_level(pick("phone_level", PHONE_DAILY)),
            "office_phone": clean_office_phone(pick("office_phone", "")),
            "pay_day": clean_pay_day(pick("pay_day", None))}


#: 기사님에게 이을 수 있는 계정의 팀(시공팀만).
WORKER_ACCOUNT_TEAM = "construction"


def worker_account_team_error(user: Any, name: str = "") -> str | None:
    """이을 계정이 시공팀이 아니면 거절 글(기사님 이름 포함), 맞으면 ``None``."""
    team = str(getattr(user, "team", "") or "").strip().lower()
    if team == WORKER_ACCOUNT_TEAM:
        return None
    return f"{name} 기사님은 시공팀 계정만 이을 수 있습니다." if name else "시공팀 계정만 이을 수 있습니다."


def saved_worker_pairs(previous: Any) -> set[tuple[str, int]]:
    """이미 저장된 (이름, user_id) 짝 — 이 짝은 계정 팀이 바뀌었어도 다시 막지 않는다."""
    pairs: set[tuple[str, int]] = set()
    rows = previous.get("workers") if isinstance(previous, dict) else None
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict) or isinstance(row.get("user_id"), bool):
            continue
        try:
            pairs.add((str(row.get("name") or "").strip(), int(row.get("user_id"))))
        except (TypeError, ValueError):
            continue
    return pairs


def linked_names_from_value(value: Any) -> dict[int, str]:
    """시공비 설정 값에서 계정이 붙은 기사님 — {계정 번호: 이름}. 폰 화면 · 문의가 같이 쓰는 정본."""
    workers = value.get("workers") if isinstance(value, dict) else None
    names: dict[int, str] = {}
    for worker in workers if isinstance(workers, list) else []:
        if not isinstance(worker, dict) or worker.get("user_id") in (None, ""):
            continue
        name = str(worker.get("name") or "").strip()
        try:
            user_id = int(worker.get("user_id"))
        except (TypeError, ValueError):
            continue
        if name:
            names.setdefault(user_id, name)
    return names


def worker_account_choices(db) -> list[dict[str, Any]]:
    """설정 화면 '로그인 계정' 칸 목록 — 사용 중인 시공팀 계정만, 이름순. ``[{id, name, username}]``."""
    from sqlalchemy import func

    from models import User

    rows = (db.query(User.id, User.name, User.username)
            .filter(User.is_active.is_(True), func.lower(func.trim(User.team)) == WORKER_ACCOUNT_TEAM)
            .all())
    out = [{"id": int(uid), "name": str(name or "").strip(), "username": str(username or "")} for uid, name, username in rows]
    return sorted(out, key=lambda a: (a["name"], a["username"]))
