"""담당 이름을 읽고 견준다."""

from __future__ import annotations

from typing import Any

MANAGER_NAMES_SEPARATOR = ", "
_SEPARATORS = ",\n"
_LEGACY_SEPARATORS = ",/\n"


def _split_outside_parens(text: str, separators: str) -> list[str]:
    """괄호 밖의 구분자에서만 나눈다 — ``"백재현(2번, 3번)"`` 은 한 사람이다(운영 #5579 실측)."""
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")" and depth > 0:
            depth -= 1
        if depth == 0 and ch in separators:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return parts


def normalize_name_list(value: Any) -> list[str]:
    """이름 목록을 앞뒤 공백 없는 중복 없는 문자열 목록으로 만든다.

    Args:
        value: 목록(문자열·``{"name": ...}`` 원소) 또는 쉼표·줄바꿈으로 나뉜 문자열.

    Returns:
        입력 순서를 지킨 이름 목록.
    """
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        raw_items: list[Any] = list(value)
    else:
        raw_items = _split_outside_parens(str(value), _SEPARATORS)
    names: list[str] = []
    for item in raw_items:
        if isinstance(item, dict):
            item = item.get("name") or item.get("text") or item.get("value") or ""
        name = str(item or "").strip()
        if name and name not in names:
            names.append(name)
    return names


def _legacy_names(value: Any) -> list[str]:
    """대표 칸 값 하나를 이름 목록으로 나눈다(옛 한 칸 여러 이름 꼴 포함)."""
    if value is None or isinstance(value, (dict, list, tuple)):
        return []
    return normalize_name_list(_split_outside_parens(str(value), _LEGACY_SEPARATORS))


def order_manager_names(structured_data: Any, fallback: Any = None) -> list[str]:
    """주문의 담당자를 모두 돌려준다. 대표가 맨 앞이다.

    :param structured_data: 주문의 structured_data(None 이나 dict 가 아닌 값도 된다).
    :param fallback: 담당자가 없을 때 쓸 이름(보통 ``orders.manager_name``).
    :return: 담당자 이름 목록. 없으면 빈 목록.
    """
    sd = structured_data if isinstance(structured_data, dict) else {}
    parties = sd.get("parties") if isinstance(sd.get("parties"), dict) else {}
    manager = parties.get("manager")
    if isinstance(manager, dict):
        primary_list = _legacy_names(manager.get("name"))
        names = normalize_name_list(manager.get("names"))
    else:
        primary_list = _legacy_names(manager)
        names = []
    if primary_list:
        primary = primary_list[0]
        if len(primary_list) == 1 and primary in names:
            names.remove(primary)
            names.insert(0, primary)
        else:
            names = primary_list
    if not names:
        names = _legacy_names(fallback)
    return names


def order_manager_label(structured_data: Any, fallback: Any = None) -> str:
    """화면·메시지에 쓸 담당자 표시 문자열(``"홍길동, 김철수"``)."""
    return MANAGER_NAMES_SEPARATOR.join(order_manager_names(structured_data, fallback))


def order_manager_match_names(structured_data: Any, fallback: Any = None) -> set[str]:
    """권한·"내 주문" 대조용 담당자 이름(소문자, 완전 일치용)."""
    return {name.lower() for name in order_manager_names(structured_data, fallback)}


def normalize_manager_party(structured_data: Any) -> None:
    """저장하기 전에 ``parties.manager`` 를 ``name``(대표)과 ``names``(모두)로 맞춘다.

    늘 ``name`` 을 믿는다. 새 폼은 ``name = names[0]`` 을 함께 보내지만, 옛 저장 길은 ``name`` 만 바꿔 예전 ``names`` 가
    남는다. :func:`order_manager_names` 는 명단에 대표가 없으면 명단을 버리므로 둘 다 맞게 정리된다. ``name`` 을
    비우면 명단도 비운다.

    :param structured_data: 저장할 structured_data 사본. 이 dict 를 바로 고친다.
    """
    if not isinstance(structured_data, dict):
        return
    parties = structured_data.get("parties")
    if not isinstance(parties, dict):
        return
    manager = parties.get("manager")
    if not isinstance(manager, dict):
        return
    names = order_manager_names(structured_data) if str(manager.get("name") or "").strip() else []
    manager["name"] = names[0] if names else ""
    if len(names) > 1:
        manager["names"] = names
    else:
        manager.pop("names", None)


def manager_label_from_parties(parties: Any) -> str:
    """``structured_data["parties"]`` 만 들고 있는 빌더용 :func:`order_manager_label`."""
    return order_manager_label({"parties": parties} if isinstance(parties, dict) else {})


def manager_label_filter(row: Any) -> str:
    """Jinja ``|manager_label`` — 행(ORM 주문·DTO·dict)의 담당자 전체 표시 문자열.

    ``structured_data`` 를 가진 행은 명단을 읽고, 없는 DTO 는 ``manager_name`` 을 그대로 쓴다
    (DTO 빌더가 이미 전체 표시 문자열을 넣는다). 값이 없으면 빈 문자열이라
    ``{{ r|manager_label or '-' }}`` 로 쓴다.
    """
    if row is None:
        return ""
    if isinstance(row, dict):
        sd = row.get("structured_data")
        fallback = row.get("manager_name")
    else:
        sd = getattr(row, "structured_data", None)
        fallback = getattr(row, "manager_name", None)
    if isinstance(sd, dict) and sd:
        label = order_manager_label(sd)
        if label:
            return label
    return str(fallback or "").strip()
