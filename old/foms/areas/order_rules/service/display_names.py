"""담당 이름과 날짜 글을 화면에 보일 꼴로 다듬는다."""

import logging
import ast
import datetime
import unicodedata

from foms.areas.order_rules.queries.user_names import find_user
from foms.services.error_logging import log_handled_exception

logger = logging.getLogger(__name__)


def _normalize_for_search(s):
    """검색 매칭용 문자열 정규화 (유니코드 NFC, 공백 정리)."""
    if s is None:
        return ""
    s = str(s).strip()
    if not s:
        return ""
    return unicodedata.normalize("NFC", s)


def self_measurement_four_checks_done(order):
    """자가실측 주문의 4개 필수 체크(실측완료·영업발주 업로드·도면 발송·발주 업로드)가 모두 완료되었는지 반환.
    비자가실측 주문은 False. 실측 대시보드 제외/시공 대시보드 포함 판단에 사용."""
    if not getattr(order, 'is_self_measurement', False):
        return False
    return (
        getattr(order, 'measurement_completed', False)
        and getattr(order, 'regional_sales_order_upload', False)
        and getattr(order, 'regional_blueprint_sent', False)
        and getattr(order, 'regional_order_upload', False)
    )


def _extract_name_candidate(value):
    """이름/ID 후보를 문자열로 정규화한다."""
    if value is None:
        return ''
    if isinstance(value, dict):
        for key in ('name', 'user_name', 'display_name', 'username', 'user_id', 'id'):
            candidate = value.get(key)
            if candidate not in (None, ''):
                return _extract_name_candidate(candidate)
        return ''
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return ''
        if s.startswith('{') and 'name' in s:
            try:
                parsed = ast.literal_eval(s)
                return _extract_name_candidate(parsed)
            except Exception:  # noqa: BLE001 — dict 꼴이 아닌 이름 글은 그대로 보인다
                logger.info("이름 글을 풀지 못해 그대로 보인다", exc_info=True)  # 깨진 채 저장된 이름 글은 목록 줄마다 올 수 있어 info 로만 적는다
                return s
        return s
    return str(value).strip()


def _manager_candidates(value):
    """담당자 입력에서 표시명/ID 후보 목록을 수집한다."""
    if value is None:
        return []
    if isinstance(value, dict):
        candidates = []
        for key in ('name', 'user_id', 'id', 'user_name', 'display_name', 'username'):
            cleaned = _extract_name_candidate(value.get(key))
            if cleaned and cleaned not in candidates:
                candidates.append(cleaned)
        return candidates
    cleaned = _extract_name_candidate(value)
    return [cleaned] if cleaned else []


def _lookup_user_name_from_candidate(candidate_text):
    """숫자형 담당자 ID 후보를 User.name으로 복구한다."""
    if not candidate_text or not str(candidate_text).isdigit():
        return ''
    try:
        user = find_user(int(candidate_text))
        if user and getattr(user, 'name', None):
            return str(user.name).strip()
    except Exception:  # noqa: BLE001 — 직원을 못 찾아도 화면은 떠야 한다
        log_handled_exception("담당자 번호로 직원 이름을 찾다가 실패했다")
        return ''
    return ''


def manager_display_name(parties) -> str:
    """``structured_data["parties"]["manager"]`` 에서 보일 이름을 꺼낸다.

    manager 는 보통 dict(``{"name": ...}``)지만 이름이나 사람 번호만 든 주문도 있다. dict 라고만 여기고 읽으면 그런
    주문 하나 때문에 대시보드 전체가 멈춘다.

    :param parties: structured_data 의 parties(None 이나 dict 가 아닌 값도 된다).
    :return: 보일 이름. 없으면 빈 글.
    """
    if not isinstance(parties, dict):
        return ''
    manager = parties.get('manager')
    if isinstance(manager, dict):
        return str(manager.get('name') or '').strip()
    return str(manager or '').strip()


def normalize_manager_name(value, fallback=''):
    """담당자 이름을 문자열 표시명으로 정규화한다."""
    candidates = []
    for raw in (value, fallback):
        for cleaned in _manager_candidates(raw):
            if cleaned not in candidates:
                candidates.append(cleaned)

    for candidate in candidates:
        resolved = _lookup_user_name_from_candidate(candidate)
        if resolved:
            return resolved
        if not candidate.isdigit():
            return candidate

    return candidates[0] if candidates else ''


def clean_dict_like_name(value):
    """dict 문자열/숫자형 ID를 담당자 표시명으로 정규화한다."""
    return normalize_manager_name(value)


def _day_from_text(s):
    """날짜 글(앞뒤 빈칸 없음)을 YYYY-MM-DD 로. 날짜로 못 읽으면 None."""
    # 이미 YYYY-MM-DD 형태면 그대로 (앞 10자만 사용해 ISO 시간 제거)
    if len(s) >= 10 and s[4] == '-' and s[7] == '-':
        try:
            datetime.datetime.strptime(s[:10], '%Y-%m-%d')
            return s[:10]
        except ValueError:
            pass
    try:
        dt = datetime.datetime.strptime(s[:10], '%Y-%m-%d')
        return dt.strftime('%Y-%m-%d')
    except ValueError:
        pass
    try:
        dt = datetime.datetime.strptime(s, '%Y-%m-%dT%H:%M:%S')
        return dt.strftime('%Y-%m-%d')
    except ValueError:
        pass
    return None


def _day_from_parts(value):
    """{year, month, day} 꼴 날짜를 YYYY-MM-DD 로. 날짜로 못 읽으면 None."""
    y, m, d = value.get('year'), value.get('month'), value.get('day')
    if y is not None and m is not None and d is not None:
        try:
            dt = datetime.date(int(y), int(m), int(d))
            return dt.strftime('%Y-%m-%d')
        except (TypeError, ValueError):
            pass
    return None


def normalize_date_to_yyyymmdd(value):
    """실측일/시공일 등 날짜 값을 YYYY-MM-DD 문자열로 통일. 표시 오류(월/일 뒤바뀜 등) 방지."""
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        return value.date().strftime('%Y-%m-%d')
    if isinstance(value, datetime.date):
        return value.strftime('%Y-%m-%d')
    if isinstance(value, str):
        s = value.strip()
        return _day_from_text(s) if s else None
    if isinstance(value, dict):
        return _day_from_parts(value)
    return None
