"""설치 시공비 설정 — 단가표 · 추가 항목 · 운임 규칙 · AS 항목 · 분류 규칙 · 기사님별 지급 방식(설계서 §5.2.2).

저장소가 공개라 단가 숫자는 코드에 두지 않는다. 설정은 SystemSetting 한 줄(:data:`SETTINGS_KEY`)에 두고, 첫 단가표는
배포 뒤 화면에서 넣는다. 그래서 처음 값(:func:`default_settings`)의 ``price_versions`` 는 비어 있다. 모양::

    {"price_versions": [{"effective_date": "YYYY-MM-DD", "min_day_units": 자수(0.5 단위, 비면 5),
                         "rates": {분류: 원}, "extras": [{"key", "label", "unit_price", "unit", "free_amount"}],
                         "freight": {...}, "as_items": [{"key", "label", "amount"}], "by_user_id": int, "at": iso}],
     "category_rules": [{"contains": 글자, "category": 분류}],      # 차례가 곧 먼저 맞는 차례
     "height_rules": [{"from": 분류, "to": 분류, "max_height": mm}],  # 이름 분류가 from 이고 높이 ≤ max_height 면 to
     "workers": [{"name", "aliases": [...], "tax_type": "WITHHOLD_3_3" | "VAT_10" | "NONE" | None, "user_id": int | None,
                  "freight_regions": [{"region": 지역 이름, "amount": 원}],   # 선택 — 비면 칸을 내보내지 않는다
                  "branch": {...}}],   # 지사 정산도 선택(:mod:`branch_rules`)
     "origin": {"address": str, "lat": float | None, "lng": float | None}}

저장 틀은 영업 수수료 설정과 같다 — 줄을 ``FOR UPDATE`` 로 잠그고, 화면이 본 ``version`` 이 다르면 409. 커밋은 부르는 쪽.
같은 계정(``user_id``)을 두 기사님에게 붙이면 거절한다(남의 명세서가 보이는 일을 막는다).
"""
from __future__ import annotations

import copy
import re
from datetime import date
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.services.datetime_kst import now_kst
from foms.services.installer_pay.branch_rules import clean_branch
from foms.services.installer_pay.classify import DEFAULT_CATEGORY_RULES, DEFAULT_HEIGHT_RULES, HEIGHT_MAX_MM, match_key
from foms.services.installer_pay.days import DEFAULT_MIN_DAY_UNITS
from foms.services.installer_pay.freight import normalize_freight_rule
from foms.services.installer_pay.freight_region import compact
from foms.services.installer_pay.settings_phone import (PHONE_DAILY, clean_phone_fields, saved_worker_pairs,
                                                        worker_account_team_error)
from models import SystemSetting, User

__all__ = [
    "InstallerPaySettingsError",
    "SETTINGS_KEY",
    "TAX_TYPES",
    "default_settings",
    "load_settings",
    "load_settings_locked",
    "normalize_settings",
    "save_settings",
]

SETTINGS_KEY = "installer_pay_settings"
#: 지급 방식 값 이름은 영업 수수료와 같다(``sales_commission.settings.TAX_TYPES``).
TAX_TYPES: tuple[str, ...] = ("WITHHOLD_3_3", "VAT_10", "NONE")
NAME_MAX = 40
KEY_MAX = 40
MONEY_MAX = 100_000_000
REGION_MAX = 50   # 기사님 한 분의 지역 운임표 줄 수 상한
UNIT_MAX = 10
#: 추가 항목 단위가 비었을 때 쓰는 글자("{단위}당").
DEFAULT_EXTRA_UNIT = "건"
#: 하루 최소 자수 — 비면 :data:`DEFAULT_MIN_DAY_UNITS`(5), 0 초과 이 값 이하, 0.5 단위.
MIN_DAY_UNITS_MAX = 20
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class InstallerPaySettingsError(ValueError):
    """화면에 그대로 보일 수 있는 거부 이유. ``status`` 는 HTTP 코드(409 = 그사이 다른 사람이 저장함)."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


# --------------------------------------------------------------------------
# 처음 값
# --------------------------------------------------------------------------
def default_settings() -> dict[str, Any]:
    """설정 줄이 없을 때 쓰는 처음 값 — 단가표는 비어 있고(숫자는 화면에서), 분류 규칙은 첫 분류표(하부장 = 하프장)다."""
    return {
        "price_versions": [],
        "category_rules": [dict(rule) for rule in DEFAULT_CATEGORY_RULES],
        "height_rules": [dict(rule) for rule in DEFAULT_HEIGHT_RULES],
        "workers": [],
        "origin": {"address": "", "lat": None, "lng": None},
        "phone_level": PHONE_DAILY,
        "office_phone": "",
        "pay_day": None,
    }


# --------------------------------------------------------------------------
# 검사 · 정리
# --------------------------------------------------------------------------
def _text(value: Any, label: str, *, max_len: int = NAME_MAX, required: bool = True) -> str:
    text = str(value if value is not None else "").strip()
    if required and not text:
        raise InstallerPaySettingsError(f"{label}을 적어 주세요.")
    if len(text) > max_len:
        raise InstallerPaySettingsError(f"{label}은 {max_len}자까지 적을 수 있습니다.")
    return text


def _money(value: Any, label: str) -> int:
    """0 이상의 정수(원). 글자 · 음수 · 소수 · 너무 큰 값은 거절한다."""
    if isinstance(value, bool):
        raise InstallerPaySettingsError(f"{label}을 숫자로 적어 주세요.")
    number: Any = value
    if isinstance(number, str):
        number = number.strip().replace(",", "")
        if not re.fullmatch(r"-?\d+(\.0+)?", number):
            raise InstallerPaySettingsError(f"{label}을 숫자로 적어 주세요.")
        number = int(float(number))
    elif isinstance(number, float):
        if not number.is_integer():
            raise InstallerPaySettingsError(f"{label}은 원 단위 정수로 적어 주세요.")
        number = int(number)
    if not isinstance(number, int):
        raise InstallerPaySettingsError(f"{label}을 숫자로 적어 주세요.")
    if number < 0:
        raise InstallerPaySettingsError(f"{label}은 0원 이상으로 적어 주세요.")
    if number > MONEY_MAX:
        raise InstallerPaySettingsError(f"{label}이 너무 커요.")
    return number


def _int_or_none(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _date(value: Any) -> str:
    text = str(value or "").strip()[:10]
    try:
        if not _DATE_RE.match(text):
            raise ValueError(text)
        date.fromisoformat(text)
    except ValueError:
        raise InstallerPaySettingsError("적용 시작일은 2026-12-01 처럼 연-월-일로 적어 주세요.") from None
    return text


def _min_day_units(value: Any) -> float | int:
    """하루 최소 자수 — 비면 5. 0 보다 크고 20 이하, 0.5 단위만 받는다. 참 · 거짓 값과 글자는 거절한다."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return DEFAULT_MIN_DAY_UNITS
    message = f"하루 최소 자수는 0.5자부터 {MIN_DAY_UNITS_MAX}자까지, 0.5자 단위로 적어 주세요."
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise InstallerPaySettingsError(message)
    try:
        number = float(str(value).strip())
    except ValueError:
        raise InstallerPaySettingsError(message) from None
    if not 0 < number <= MIN_DAY_UNITS_MAX or not (number * 2).is_integer():
        raise InstallerPaySettingsError(message)
    return int(number) if number.is_integer() else number


def _clean_rates(raw: Any) -> dict[str, int]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise InstallerPaySettingsError("단가표 모양이 맞지 않아요.")
    out: dict[str, int] = {}
    for key, value in raw.items():
        name = _text(key, "분류 이름", max_len=KEY_MAX)
        if name in out:
            raise InstallerPaySettingsError(f"단가표에 '{name}' 분류가 두 번 있습니다.")
        out[name] = _money(value, f"'{name}' 단가")
    return out


def _clean_extras(raw: Any) -> list[dict[str, Any]]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise InstallerPaySettingsError("추가 항목 모양이 맞지 않아요.")
    out, seen = [], set()
    for item in raw:
        if not isinstance(item, dict):
            raise InstallerPaySettingsError("추가 항목 모양이 맞지 않아요.")
        key = _text(item.get("key"), "추가 항목 열쇠", max_len=KEY_MAX)
        if key in seen:
            raise InstallerPaySettingsError(f"추가 항목 '{key}' 가 두 번 있습니다.")
        seen.add(key)
        label = _text(item.get("label"), "추가 항목 이름")
        unit = str(item.get("unit") if item.get("unit") is not None else "").strip() or DEFAULT_EXTRA_UNIT
        if len(unit) > UNIT_MAX:
            raise InstallerPaySettingsError(f"'{label}' 의 단위는 {UNIT_MAX}자까지 적을 수 있습니다.")
        free = bool(item.get("free_amount"))
        price = 0 if free and item.get("unit_price") in (None, "") else _money(item.get("unit_price"), f"'{label}' 단가")
        out.append({"key": key, "label": label, "unit_price": price, "unit": unit, "free_amount": free})
    return out


def _clean_as_items(raw: Any) -> list[dict[str, Any]]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise InstallerPaySettingsError("AS 항목 모양이 맞지 않아요.")
    out, seen = [], set()
    for item in raw:
        if not isinstance(item, dict):
            raise InstallerPaySettingsError("AS 항목 모양이 맞지 않아요.")
        key = _text(item.get("key"), "AS 항목 열쇠", max_len=KEY_MAX)
        if key in seen:
            raise InstallerPaySettingsError(f"AS 항목 '{key}' 가 두 번 있습니다.")
        seen.add(key)
        label = _text(item.get("label"), "AS 항목 이름")
        out.append({"key": key, "label": label, "amount": _money(item.get("amount"), f"'{label}' 금액")})
    return out


def _clean_version(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise InstallerPaySettingsError("단가 묶음 모양이 맞지 않아요.")
    out: dict[str, Any] = {
        "effective_date": _date(raw.get("effective_date")),
        "min_day_units": _min_day_units(raw.get("min_day_units")),
        "rates": _clean_rates(raw.get("rates")),
        "extras": _clean_extras(raw.get("extras")),
        "as_items": _clean_as_items(raw.get("as_items")),
    }
    if raw.get("freight") is not None:
        if not isinstance(raw["freight"], dict):
            raise InstallerPaySettingsError("운임 규칙 모양이 맞지 않아요.")
        try:
            rule = normalize_freight_rule(raw["freight"])
        except (TypeError, ValueError) as exc:
            raise InstallerPaySettingsError(f"운임 규칙을 확인해 주세요. ({exc})") from None
        if any(v < 0 for v in rule.values()):
            raise InstallerPaySettingsError("운임 규칙은 0 이상으로 적어 주세요.")
        out["freight"] = rule
    out["by_user_id"] = _int_or_none(raw.get("by_user_id"))
    out["at"] = str(raw.get("at") or "")
    return out


def _clean_rules(raw: Any) -> list[dict[str, str]]:
    if not isinstance(raw, list):
        raise InstallerPaySettingsError("분류 규칙 모양이 맞지 않아요.")
    out, seen = [], set()
    for item in raw:
        if not isinstance(item, dict):
            raise InstallerPaySettingsError("분류 규칙 모양이 맞지 않아요.")
        contains = _text(item.get("contains"), "분류 규칙의 글자")
        category = _text(item.get("category"), "분류 규칙의 분류")
        key = match_key(contains)
        if not key:
            raise InstallerPaySettingsError("분류 규칙의 글자를 적어 주세요.")
        if key in seen:  # 앞 규칙이 늘 먼저 이기므로 뒤의 같은 글자는 쓰이지 않는다 — 실수로 보고 거절
            raise InstallerPaySettingsError(f"분류 규칙에 '{contains}' 가 두 번 있습니다.")
        seen.add(key)
        out.append({"contains": contains, "category": category})
    return out


def _clean_height_rules(raw: Any) -> list[dict[str, Any]]:
    """높이 조건 — ``from`` 분류가 높이 ``max_height``(mm, 1~5000 정수) 이하면 ``to`` 분류로 바꾼다."""
    if not isinstance(raw, list):
        raise InstallerPaySettingsError("높이 조건 모양이 맞지 않아요.")
    out, seen = [], set()
    for item in raw:
        if not isinstance(item, dict):
            raise InstallerPaySettingsError("높이 조건 모양이 맞지 않아요.")
        source = _text(item.get("from"), "높이 조건의 바꿀 분류")
        target = _text(item.get("to"), "높이 조건의 바뀔 분류")
        limit = item.get("max_height")
        if isinstance(limit, str) and limit.strip().isdigit():
            limit = int(limit.strip())
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= HEIGHT_MAX_MM:
            raise InstallerPaySettingsError(f"높이 조건의 높이는 1~{HEIGHT_MAX_MM}mm 사이 정수로 적어 주세요.")
        if source == target:
            raise InstallerPaySettingsError(f"높이 조건의 '{source}' 가 같은 분류로 바뀝니다.")
        if source in seen:   # 앞 조건만 쓰이므로 뒤의 같은 분류는 실수로 보고 거절
            raise InstallerPaySettingsError(f"높이 조건에 '{source}' 가 두 번 있습니다.")
        seen.add(source)
        out.append({"from": source, "to": target, "max_height": limit})
    return out


def _clean_freight_regions(raw: Any, name: str) -> list[dict[str, Any]]:
    """기사님의 지역 운임표 — 지역 이름은 앞뒤 공백을 떼고 빈 줄은 버린다. 같은 지역(공백 뺀 글 기준)이 두 줄이면 거절한다."""
    if raw in (None, ""):
        return []
    if not isinstance(raw, list):
        raise InstallerPaySettingsError(f"'{name}' 의 지역 운임표 모양이 맞지 않아요.")
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in raw:
        if not isinstance(row, dict):
            raise InstallerPaySettingsError(f"'{name}' 의 지역 운임표 모양이 맞지 않아요.")
        region = _text(row.get("region"), "지역 이름", required=False)
        if not region:
            continue
        if compact(region) in seen:
            raise InstallerPaySettingsError(f"'{name}' 의 지역 운임표에 '{region}' 이 두 번 있습니다.")
        seen.add(compact(region))
        out.append({"region": region, "amount": _money(row.get("amount"), f"'{region}' 지역 운임")})
    if len(out) > REGION_MAX:
        raise InstallerPaySettingsError(f"'{name}' 의 지역 운임표는 {REGION_MAX}줄까지 적을 수 있습니다.")
    return out


def _clean_workers(db, raw: Any, previous: Any = None) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        raise InstallerPaySettingsError("기사님 목록 모양이 맞지 않아요.")
    out: list[dict[str, Any]] = []
    names: dict[str, str] = {}
    owners: dict[int, str] = {}
    for item in raw:
        if not isinstance(item, dict):
            raise InstallerPaySettingsError("기사님 목록 모양이 맞지 않아요.")
        name = _text(item.get("name"), "기사님 이름")
        aliases_raw = item.get("aliases") or []
        if not isinstance(aliases_raw, list):
            raise InstallerPaySettingsError(f"'{name}' 의 옛 이름 모양이 맞지 않아요.")
        aliases: list[str] = []
        for alias in aliases_raw:
            text = _text(alias, "옛 이름", required=False)
            if text and match_key(text) != match_key(name) and text not in aliases:
                aliases.append(text)
        for label in [name, *aliases]:
            key = match_key(label)
            if key in names and names[key] != name:
                raise InstallerPaySettingsError(f"'{label}' 이름을 '{names[key]}' 기사님과 '{name}' 기사님이 같이 쓰고 있습니다.")
            if key in names and label == name:
                raise InstallerPaySettingsError(f"기사님 '{name}' 이 두 번 있습니다.")
            names[key] = name
        tax_raw = item.get("tax_type")
        tax_type = str(tax_raw).strip().upper() if tax_raw not in (None, "") else None
        if tax_type is not None and tax_type not in TAX_TYPES:
            raise InstallerPaySettingsError(f"'{name}' 의 지급 방식을 다시 골라 주세요.")
        user_id = None
        if item.get("user_id") not in (None, ""):
            user_id = _int_or_none(item.get("user_id"))
            if user_id is None:
                raise InstallerPaySettingsError(f"'{name}' 에 붙인 계정을 다시 골라 주세요.")
            if user_id in owners:
                raise InstallerPaySettingsError(
                    f"같은 계정을 '{owners[user_id]}' 기사님과 '{name}' 기사님에게 함께 붙일 수 없습니다.")
            account = db.get(User, user_id)
            if account is None:
                raise InstallerPaySettingsError(f"'{name}' 에 붙인 계정을 찾을 수 없습니다.")
            if (name, user_id) not in saved_worker_pairs(previous) and (team_error := worker_account_team_error(account, name)):
                raise InstallerPaySettingsError(team_error)
            owners[user_id] = name
        worker = {"name": name, "aliases": aliases, "tax_type": tax_type, "user_id": user_id}
        if regions := _clean_freight_regions(item.get("freight_regions"), name):
            worker["freight_regions"] = regions
        if branch := clean_branch(item.get("branch"), name, _clean_origin, InstallerPaySettingsError):
            worker["branch"] = branch
        out.append(worker)
    return out


def _clean_origin(raw: Any) -> dict[str, Any]:
    raw = raw if isinstance(raw, dict) else {}
    out: dict[str, Any] = {"address": _text(raw.get("address"), "출발지 주소", max_len=200, required=False)}
    for axis, low, high in (("lat", -90.0, 90.0), ("lng", -180.0, 180.0)):
        value = raw.get(axis)
        if value in (None, ""):
            out[axis] = None
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise InstallerPaySettingsError("출발지 좌표를 숫자로 적어 주세요.") from None
        if isinstance(value, bool) or not low <= number <= high:
            raise InstallerPaySettingsError("출발지 좌표 범위가 맞지 않아요.")
        out[axis] = number
    return out


def _phone_fields(payload: dict[str, Any], previous: dict[str, Any]) -> dict[str, Any]:
    try:
        return clean_phone_fields(payload, previous)
    except ValueError as exc:
        raise InstallerPaySettingsError(str(exc)) from None


def _with_defaults(old: dict[str, Any]) -> dict[str, Any]:
    """저장돼 있던 묶음에 나중에 생긴 칸(하루 최소 자수 · 추가 항목 단위)의 처음 값을 채운 사본 — 판 바뀜 견주기용.

    그 칸이 생기기 전에 저장한 묶음을 그대로 다시 저장해도 '바뀐 묶음'으로 보지 않게 한다.
    """
    out = dict(old)
    if out.get("min_day_units") in (None, ""):
        out["min_day_units"] = DEFAULT_MIN_DAY_UNITS
    if isinstance(out.get("extras"), list):
        out["extras"] = [{**x, "unit": x.get("unit") or DEFAULT_EXTRA_UNIT} if isinstance(x, dict) else x
                         for x in out["extras"]]
    return out


def normalize_settings(db, payload: Any, *, previous: Optional[dict[str, Any]] = None,
                       actor_user_id: Any = None) -> dict[str, Any]:
    """화면에서 온 설정 전체를 검사하고 정리한다. 틀리면 :class:`InstallerPaySettingsError`.

    ``previous`` 는 저장돼 있던 설정이다. 단가 묶음이 그대로면 앞의 ``by_user_id`` · ``at`` 을 지키고, 새로 생기거나
    바뀐 묶음에만 ``actor_user_id`` 와 지금 시각을 적는다.
    """
    if not isinstance(payload, dict):
        raise InstallerPaySettingsError("설정 모양이 맞지 않아요.")
    raw_versions = payload.get("price_versions")
    if raw_versions is None:
        raw_versions = []
    if not isinstance(raw_versions, list):
        raise InstallerPaySettingsError("단가 묶음 목록 모양이 맞지 않아요.")
    versions = [_clean_version(v) for v in raw_versions]
    dates = [v["effective_date"] for v in versions]
    if len(set(dates)) != len(dates):
        raise InstallerPaySettingsError("같은 적용 시작일의 단가 묶음이 두 개 있습니다.")
    versions.sort(key=lambda v: v["effective_date"])

    old_by_date = {}
    for old in (previous or {}).get("price_versions") or []:
        if isinstance(old, dict) and old.get("effective_date"):
            old_by_date[str(old["effective_date"])[:10]] = old
    stamp_at = now_kst().isoformat()
    for version in versions:
        old = old_by_date.get(version["effective_date"])
        same = old is not None and all(_with_defaults(old).get(k) == version.get(k)
                                       for k in ("min_day_units", "rates", "extras", "as_items", "freight"))
        if same:
            version["by_user_id"], version["at"] = _int_or_none(old.get("by_user_id")), str(old.get("at") or "")
        else:
            version["by_user_id"], version["at"] = _int_or_none(actor_user_id), stamp_at

    return {
        "price_versions": versions,
        "category_rules": _clean_rules(payload.get("category_rules") if "category_rules" in payload
                                       else default_settings()["category_rules"]),
        "height_rules": _clean_height_rules(payload.get("height_rules") if "height_rules" in payload
                                            else default_settings()["height_rules"]),
        "workers": _clean_workers(db, payload.get("workers") if payload.get("workers") is not None else [], previous),
        "origin": _clean_origin(payload.get("origin")),
        **_phone_fields(payload, previous or {}),
    }


# --------------------------------------------------------------------------
# 읽기
# --------------------------------------------------------------------------
def _row(db, *, lock: bool = False) -> Optional[SystemSetting]:
    query = db.query(SystemSetting).filter(SystemSetting.setting_key == SETTINGS_KEY)
    return (query.with_for_update() if lock else query).first()


def _version(row: Optional[SystemSetting]) -> int:
    return int(row.version or 1) if row is not None else 0


def _value_from_row(row: Optional[SystemSetting]) -> dict[str, Any]:
    """저장된 값에 빠진 칸을 처음 값으로 채워 돌려준다(저장된 값은 건드리지 않는 사본)."""
    out = default_settings()
    stored = row.setting_value if row is not None and isinstance(row.setting_value, dict) else {}
    for key in out:
        if key in stored and stored[key] is not None:
            out[key] = copy.deepcopy(stored[key])
    return out


def load_settings(db) -> tuple[int, dict[str, Any]]:
    """``(version, 설정)``. 줄이 없으면 ``(0, 처음 값)``."""
    row = _row(db)
    return _version(row), _value_from_row(row)


def load_settings_locked(db) -> tuple[int, dict[str, Any]]:
    """설정 줄을 ``FOR UPDATE`` 로 잡고 읽는다(마감이 트랜잭션 맨 앞에서 부른다)."""
    row = _row(db, lock=True)
    return _version(row), _value_from_row(row)


# --------------------------------------------------------------------------
# 저장
# --------------------------------------------------------------------------
def save_settings(db, payload: Any, *, base_version: Any, actor_user_id: Any) -> tuple[int, dict[str, Any]]:
    """설정 전체를 저장한다 → ``(새 version, 저장한 설정)``. 커밋은 부르는 쪽.

    ``base_version`` 은 화면이 읽을 때 본 version(줄이 없던 때는 0). 지금 값과 다르면 409 를 던진다.
    """
    row = _row(db, lock=True)
    current = _version(row)
    base = _int_or_none(base_version)
    if base is None or base != current:
        raise InstallerPaySettingsError("그사이 다른 사람이 설치 시공비 설정을 저장했습니다. 화면을 새로 고친 뒤 다시 해 주세요.", 409)
    cleaned = normalize_settings(db, payload, previous=_value_from_row(row), actor_user_id=actor_user_id)
    if row is None:
        row = SystemSetting(setting_key=SETTINGS_KEY, description="설치 시공비 설정", version=1)
        db.add(row)
    else:
        row.version = current + 1
    row.setting_value = cleaned
    flag_modified(row, "setting_value")
    db.flush()
    return int(row.version), cleaned
