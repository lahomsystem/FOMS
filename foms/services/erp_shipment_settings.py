"""
ERP 출고 설정: DB 기반 로드/저장 및 시공자 목록 정규화.
erp.py에서 분리 (Phase 4-2). shipment 대시보드·설정 페이지·API에서 공통 사용.
"""
from __future__ import annotations

import json
import logging
import os

from flask import g, has_request_context
from sqlalchemy import event

from foms.persistence.main.db import db_session
from foms.persistence.main.models import SystemSetting

__all__ = [
    "ERP_SHIPMENT_SETTINGS_KEY",
    "ERP_SHIPMENT_SETTINGS_PATH",
    "DEFAULT_ERP_WORKER_CAPACITY",
    "normalize_measurement_managers",
    "normalize_drawing_manager_en",
    "normalize_erp_shipment_workers",
    "normalize_as_technicians",
    "SEPARATE_KIND_PARTNER",
    "SEPARATE_KIND_OUTSOURCE",
    "SEPARATE_INSTALLER_KINDS",
    "normalize_separate_installers",
    "DEFAULT_ORDERER_OPTIONS",
    "normalize_orderer_options",
    "orderer_select_options",
    "load_erp_shipment_settings",
    "current_separate_map",
    "save_erp_shipment_settings",
]


logger = logging.getLogger(__name__)

ERP_SHIPMENT_SETTINGS_KEY = 'erp_shipment_settings'
ERP_SHIPMENT_SETTINGS_PATH = os.path.join('data', 'erp_shipment_settings.json')
DEFAULT_ERP_WORKER_CAPACITY = 10

#: 별도 시공 상자 종류(저장 · 코드용 열쇠 — 화면엔 안 나간다). 지방 상차('load')는 저절로 판정하므로 상자에 없다
#: (설계서 2026-12-03-separate-install-count §4.1 · §5).
SEPARATE_KIND_PARTNER = 'partner'
SEPARATE_KIND_OUTSOURCE = 'outsource'
SEPARATE_INSTALLER_KINDS = (SEPARATE_KIND_PARTNER, SEPARATE_KIND_OUTSOURCE)


def normalize_measurement_managers(managers):
    """실측 담당자 목록 정규화 (name, sort_order, phone).

    하위호환: 문자열 배열 ["이름"] → [{"name": "이름", "sort_order": 999, "phone": ""}]
    """
    normalized = []
    if not isinstance(managers, list):
        return normalized
    for idx, m in enumerate(managers):
        if isinstance(m, dict):
            name = str(m.get('name') or '').strip()
            phone = str(m.get('phone') or '').strip()
            try:
                sort_order = int(m.get('sort_order', 999))
            except (ValueError, TypeError):
                sort_order = 999
        else:
            name = str(m).strip()
            phone = ''
            sort_order = 999
        if name:
            normalized.append({'name': name, 'sort_order': sort_order, 'phone': phone})
    return normalized


def normalize_drawing_manager_en(
    mapping: dict[str, str] | list[dict[str, str]] | None,
) -> dict[str, str]:
    """도면담당자 한글명→영문명 매핑 정규화 (도면 마법사 DREW 셀 표기용).

    설정의 ``drawing_manager``(문자열 리스트)와 병렬로 저장되는 하위호환 키.
    한글 담당자명을 도면 마법사 DREW 셀 기본값으로 넣을 영문명으로 매핑한다.
    ``drawing_manager`` 자체는 문자열 리스트 그대로 두므로 기존 소비처
    (datalist·대시보드·quest 표시)는 영향받지 않는다.

    Args:
        mapping: 표준형은 dict ``{한글명: 영문명}``. 폼 왕복 편의를 위해
            list ``[{"name": .., "name_en": ..}]`` 형태도 허용한다. 그 외
            타입은 빈 dict로 정규화한다.

    Returns:
        빈 한글명·빈 영문명 항목을 제외한 ``dict[str, str]``.
    """
    normalized: dict[str, str] = {}
    if isinstance(mapping, dict):
        pairs = list(mapping.items())
    elif isinstance(mapping, list):
        pairs = [
            (entry.get('name'), entry.get('name_en'))
            for entry in mapping
            if isinstance(entry, dict)
        ]
    else:
        return normalized
    for raw_name, raw_en in pairs:
        name = str(raw_name or '').strip()
        name_en = str(raw_en or '').strip()
        if name and name_en:
            normalized[name] = name_en
    return normalized


def normalize_erp_shipment_workers(workers):
    """출고 설정 시공자 목록 정규화 (name, capacity, off_dates, phone 은 있을 때만)."""
    normalized = []
    if not isinstance(workers, list):
        return normalized
    for w in workers:
        if isinstance(w, dict):
            name = str(w.get('name') or w.get('text') or '').strip()
            cap_raw = w.get('capacity', w.get('daily_capacity', DEFAULT_ERP_WORKER_CAPACITY))
            try:
                capacity = int(cap_raw)
            except (ValueError, TypeError):
                capacity = DEFAULT_ERP_WORKER_CAPACITY
            if capacity < 0:
                capacity = DEFAULT_ERP_WORKER_CAPACITY
            off_raw = w.get('off_dates') or w.get('offDays') or []
            if not isinstance(off_raw, list):
                off_raw = []
            off_dates = []
            seen = set()
            for d in off_raw:
                ds = str(d).strip()
                if ds and ds not in seen:
                    seen.add(ds)
                    off_dates.append(ds)
        else:
            name = str(w).strip()
            capacity = DEFAULT_ERP_WORKER_CAPACITY
            off_dates = []
        phone = str(w.get('phone') or '').strip() if isinstance(w, dict) else ''

        if name:
            row = {
                'name': name,
                'capacity': capacity,
                'off_dates': off_dates,
            }
            if phone:  # 시공자 전화(사장님 2026-12-21) — 있을 때만 칸을 둔다(옛 저장값 그대로).
                row['phone'] = phone
            normalized.append(row)
    return normalized


def normalize_as_technicians(names):
    """출고 설정 AS 기사 목록 정규화 — 이름 문자열 목록(앞뒤 공백 제거 · 빈 값 · 중복 버림, 순서 유지).

    Args:
        names: 저장된 값(문자열 목록. ``{name}`` · ``{text}`` 사전도 받는다).

    Returns:
        이름 목록.
    """
    out: list[str] = []
    if not isinstance(names, list):
        return out
    for item in names:
        if isinstance(item, dict):
            item = item.get('name') or item.get('text') or ''
        text = str(item or '').strip()
        if text and text not in out:
            out.append(text)
    return out


#: 발주사 선택지 기본값 — 출고 설정에서 한 번도 안 고쳤거나 다 지웠을 때 쓴다(2026-12-21 사장님: 있던 것(최진호 포함) + AHWI).
DEFAULT_ORDERER_OPTIONS: tuple[str, ...] = ("라홈", "하우드", "숨고", "AHWI", "최진호")


def normalize_orderer_options(names):
    """발주사 선택지 정규화 — 이름 목록(앞뒤 공백 제거 · 빈 값 · 중복 버림, 순서 유지).

    비어 있으면(저장한 적 없음 · 다 지움) :data:`DEFAULT_ORDERER_OPTIONS` 를 돌려준다 — 발주사 칸이 빈 선택지가 되면
    새 주문의 발주사가 빈 값으로 저장되기 때문이다.
    """
    return normalize_as_technicians(names) or list(DEFAULT_ORDERER_OPTIONS)


def normalize_separate_installers(entries: object) -> list[dict[str, str]]:
    """출고 설정 '별도 시공' 상자 정규화 — ``[{name, kind}]``(설계서 2026-12-03-separate-install-count §5).

    이름은 앞뒤 공백만 빼고 글자 그대로 둔다. 종류가 ``partner`` · ``outsource`` 가 아닌 줄 · 이름이 빈 줄 · 사전이 아닌 줄은
    버린다. 같은 이름(앞뒤 공백 빼고 소문자 — 출고 화면 시공자 견주기와 같은 규칙)은 처음 줄만 남긴다.

    Args:
        entries: 저장된 값(목록). 그 밖의 꼴은 빈 목록.

    Returns:
        ``[{"name": str, "kind": "partner" | "outsource"}]``(순서 유지).
    """
    out: list[dict[str, str]] = []
    if not isinstance(entries, list):
        return out
    seen: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get('name') or '').strip()
        kind = str(entry.get('kind') or '').strip()
        norm = name.lower()
        if not name or kind not in SEPARATE_INSTALLER_KINDS or norm in seen:
            continue
        seen.add(norm)
        out.append({'name': name, 'kind': kind})
    return out


def _project_loaded_settings(data):
    """저장 blob(신 canonical/구 legacy 무관)을 loader 출력 스키마로 정규화한다.

    SHIPMENT-REFERENCE-01 이후 저장 canonical 은 ``drawing_managers``(object array)/
    ``measurement_managers`` 이나, read 소비처는 여전히 ``drawing_manager``(list)+
    ``drawing_manager_en``(dict)+``measurement_manager``+``construction_workers`` 를 읽는다.
    :func:`~foms.services.shipment_reference.project_to_legacy_shape` 로 어느 저장 형태든
    동일한 legacy 출력으로 투영한 뒤 기존 정규화(measurement/worker/en)를 적용한다.
    """
    from foms.services.shipment_reference import project_to_legacy_shape

    legacy = project_to_legacy_shape(data)
    return {
        'construction_time': legacy.get('construction_time', []),
        'drawing_manager': legacy.get('drawing_manager', []),
        'drawing_manager_en': normalize_drawing_manager_en(legacy.get('drawing_manager_en', {})),
        # 도면 담당 전화(사장님 2026-12-21) — {이름: 번호}. 시공팀 폰 세부 창 '도면 담당' 전화 걸기.
        'drawing_manager_phone': dict(legacy.get('drawing_manager_phone') or {}),
        'measurement_manager': normalize_measurement_managers(legacy.get('measurement_manager', [])),
        'construction_workers': normalize_erp_shipment_workers(legacy.get('construction_workers', [])),
        # AS 기사 — 출고 스케줄 AS 줄 이름판 · AS 탭 고르기 목록(시공자와 따로, 자수 · 인원 계산에는 안 든다).
        'as_technicians': normalize_as_technicians(legacy.get('as_technicians', [])),
        # 별도 시공 — 우리 시공팀이 안 가는 이름(협력사 지방 시공 · 외주 시공). 옛 저장값(칸 없음)은 빈 목록.
        'separate_installers': normalize_separate_installers(legacy.get('separate_installers', [])),
        # 발주사 선택지 — 주문 화면 · 태블릿 실측 발주사 칸(켜진 프리랜서 이름은 주문 화면이 따로 붙인다).
        'orderer_options': normalize_orderer_options(legacy.get('orderer_options', [])),
        'site_extra': legacy.get('site_extra', []),
    }


# --- 요청당 캐시 -------------------------------------------------------------
#
# 출고 설정은 한 요청 안에서 1~3번 읽힌다(화면 본체 + 템플릿 담당자 후보 + 견적 연락처 등,
# 원장 P3-8). 값은 요청 사이에 바뀔 수 있으므로 **요청 하나 안에서만** 기억한다(flask.g —
# 요청이 끝나면 버려진다). 요청 밖(워커·스크립트)에서는 기억하지 않는다 — 앱 컨텍스트가
# 여러 잡에 걸쳐 오래 살 수 있다.
#
# 기억하는 것은 **DB 에서 읽은 저장 값 그 자체**(``setting_value``)이고, 투영
# (:func:`_project_loaded_settings`)은 예전처럼 호출마다 한다. 예전에도 같은 요청의 두 번째
# 조회는 세션 identity map 의 같은 행 객체를 돌려줬으므로 호출부가 받는 모양·공유 관계는
# 그대로다 — 줄어드는 것은 DB 왕복뿐이고 사본 복사 비용도 새로 생기지 않는다.
#
# 같은 요청 안에서 이 행을 고치면 기억을 지운다: 값 대입·flag_modified(속성 이벤트),
# flush 된 insert/update/delete(매퍼 이벤트), 세션 롤백. 그래서 저장 직후 다시 읽으면
# 예전처럼 새 값이 나온다.
_REQUEST_CACHE_ATTR = "_foms_erp_shipment_settings_raw"
#: "저장된 설정 없음(기본값)" 을 기억하는 표식 — ``None`` 은 "아직 안 읽음" 이다.
_NO_SAVED_SETTINGS = object()


def _request_cached_raw():
    if not has_request_context():
        return None
    return getattr(g, _REQUEST_CACHE_ATTR, None)


def _remember_for_request(raw) -> None:
    if has_request_context():
        setattr(g, _REQUEST_CACHE_ATTR, raw)


def _forget_for_request() -> None:
    if has_request_context():
        g.pop(_REQUEST_CACHE_ATTR, None)


def _is_shipment_settings_row(target) -> bool:
    return getattr(target, "setting_key", None) == ERP_SHIPMENT_SETTINGS_KEY


def _on_row_written(mapper, connection, target) -> None:  # noqa: ARG001 - SQLAlchemy 서명
    if _is_shipment_settings_row(target):
        _forget_for_request()


def _on_value_changed(target, *_args) -> None:
    if _is_shipment_settings_row(target):
        _forget_for_request()


def _on_session_rollback(session, previous_transaction=None) -> None:  # noqa: ARG001
    _forget_for_request()


for _row_event in ("after_insert", "after_update", "after_delete"):
    event.listen(SystemSetting, _row_event, _on_row_written)
event.listen(SystemSetting.setting_value, "set", _on_value_changed)
event.listen(SystemSetting.setting_value, "modified", _on_value_changed)
event.listen(db_session, "after_soft_rollback", _on_session_rollback)


def load_erp_shipment_settings():
    """ERP 출고 설정(시공시간/도면담당자/시공자/현장주소) DB에서 로드. (이전 JSON 파일 대체)

    같은 요청 안의 두 번째 호출부터는 DB 를 다시 읽지 않는다(위 "요청당 캐시").
    """
    cached_raw = _request_cached_raw()
    default_settings = {
        'construction_time': [],
        'drawing_manager': [],
        'drawing_manager_en': {},
        'drawing_manager_phone': {},
        'measurement_manager': [],
        'construction_workers': [],
        'separate_installers': [],
        'orderer_options': list(DEFAULT_ORDERER_OPTIONS),
        'site_extra': []
    }
    if cached_raw is _NO_SAVED_SETTINGS:
        return default_settings
    if cached_raw is not None:
        return _project_loaded_settings(cached_raw)
    try:
        setting = db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).first()
        if setting and setting.setting_value:
            _remember_for_request(setting.setting_value)
            return _project_loaded_settings(setting.setting_value)

        # Migration from JSON if DB is empty
        if os.path.exists(ERP_SHIPMENT_SETTINGS_PATH):
            with open(ERP_SHIPMENT_SETTINGS_PATH, 'r', encoding='utf-8') as f:
                data = json.load(f)

                # Migrate to DB immediately
                new_setting = SystemSetting(
                    setting_key=ERP_SHIPMENT_SETTINGS_KEY,
                    setting_value=data,
                    description="ERP 출고/실측 등 제반 설정값"
                )
                db_session.add(new_setting)
                db_session.commit()

                _remember_for_request(data)
                return _project_loaded_settings(data)

        _remember_for_request(_NO_SAVED_SETTINGS)
        return default_settings
    except Exception as e:
        db_session.rollback()
        print(f"Error loading ERP shipment settings from DB: {e}")
        return default_settings


def current_separate_map() -> dict[str, str]:
    """이 요청의 별도 시공 상자 ``{정규화 이름: 종류}`` — 요청 밖(일꾼 · 시험 함수)이면 빈 사전.

    상차 · 패킹 같은 순수 함수가 '외주 품목'을 빼려고 쓴다(사장님 2026-12-11 '따로 표시'). 이 요청이 이미 설정을 읽었으면 그 값을 쓰고
    (출고 화면은 판정에 이미 읽어 쿼리가 늘지 않는다), 아니면 설정 줄 하나를 **읽기만** 한다 — :func:`load_erp_shipment_settings` 의
    옛 JSON 옮기기(쓰기 · 커밋)를 타지 않아 패킹 저장 같은 쓰기 트랜잭션 한가운데서 불러도 안전하다. 이름 규칙은
    ``separate_install.separate_map`` 과 같다(앞뒤 공백 빼고 소문자).
    """
    if not has_request_context():
        return {}
    raw = _request_cached_raw()
    if raw is None:
        raw = db_session.query(SystemSetting.setting_value).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).scalar()
        if raw:
            _remember_for_request(raw)
    if raw is None or raw is _NO_SAVED_SETTINGS or not isinstance(raw, dict):
        return {}
    return {str(e['name']).strip().lower(): e['kind'] for e in normalize_separate_installers(raw.get('separate_installers'))}


def save_erp_shipment_settings(settings):
    """ERP 출고 설정 DB에 저장."""
    try:
        setting = db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).first()
        if not setting:
            setting = SystemSetting(
                setting_key=ERP_SHIPMENT_SETTINGS_KEY,
                description="ERP 출고/실측 등 제반 설정값"
            )
            db_session.add(setting)

        # update setting value (copy to be safe with JSON mutations)
        import copy
        setting.setting_value = copy.deepcopy(settings)

        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(setting, "setting_value")

        db_session.commit()
        return True
    except Exception as e:
        db_session.rollback()
        print(f"Error saving ERP shipment settings to DB: {e}")
        return False


def orderer_select_options() -> list[str]:
    """발주사 칸 선택지 — 출고 설정 '발주사' 목록(없으면 기본 라홈 · 하우드 · 숨고 · AHWI · 최진호). 템플릿 전역으로 쓴다.

    Returns:
        이름 목록. 설정을 못 읽으면 기본 선택지.
    """
    try:
        settings = load_erp_shipment_settings() or {}
    except Exception:  # noqa: BLE001 - 선택지 때문에 주문 화면이 깨지면 안 된다
        logger.warning('발주사 선택지 조회 실패 — 기본 선택지로 그린다', exc_info=True)
        settings = {}
    return normalize_orderer_options(settings.get('orderer_options'))
