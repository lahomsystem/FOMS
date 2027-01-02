"""폰 잠금 화면에 뜨는 알림 글(제목 · 본문) 만들기 — 설계서 2026-12-17-notification-text-and-link §4.

- 제목은 무슨 일인지만 짧게(고객 이름은 붙이지 않는다). 본문은 ``고객이름 #주문번호 · 사실 한 줄``.
- 사실은 알림의 ``facts`` 칸(``facts.read_facts``)에서 읽는다. 알림 row 의 title/message(현장 주소 · 사유 · 메모가
  들어 있다)는 싣지 않는다. 예외는 ``PRODUCTION_ORDER_CHANGED`` 의 제목 앞머리 ``[생산] <종류> — ``(종류만 읽는다)와
  도면 전달 · 지방 도면 묻기 제목의 정해진 앞머리뿐이다.
- 직원 이름은 긴급 미확인 · 긴급 호출에서만 싣는다. 주소 · 전화 · 메모 · 사유 · 금액은 싣지 않는다.
- 현장 알람(``PRODUCTION_FLOOR_*``)과 그 밖의 일반 긴급 글은 지금 그대로다(``긴급 알림 · 이름`` / ``주문 #N (이름) …``).
- 관리자가 보내는 공지(``ANNOUNCEMENT`` · ``URGENT_ANNOUNCEMENT``)는 알림 줄의 제목(공지 제목)과 보낸 사람 이름만 싣는다
  (``announcement_text`` — 사장님 결정 2026-12-18). 공지 본문(message)은 싣지 않는다.
- 사내 공지(``FOMS_NOTICE``) · 물어보기 · AI 제안 · 협력사 직원용 · 공장 요청 · 도면 마감 글은 각자 모듈이 만든다(여기서 안 만든다).
"""

from __future__ import annotations

import re
from typing import Any, Dict, Mapping, Optional, Sequence, Tuple

from foms.services.notifications.cs_draft_link import NOTIFY_DRAFT_READY
from foms.services.notifications.drawing_deadline_push import NOTIFICATION_TYPE as DRAWING_DEADLINE_DUE
from foms.services.notifications.drawing_factory_request_push import (
    REJECTED_TYPE as DRAWING_FACTORY_REQUEST_REJECTED,
    REQUEST_TYPE as DRAWING_FACTORY_REQUEST,
)
from foms.services.notifications.type_catalog import HOTFIX_TITLE_HEAD, production_change_kind

#: 잠금 화면에 싣는 고객 이름 최대 글자 수(넘으면 잘라 "…" 를 붙인다).
CUSTOMER_NAME_MAX = 20

#: 워커 건강(멎음 · 복구) — 주문이 없는 인프라 알림이라 이름 · 번호를 붙이지 않는다.
WORKER_HEALTH_TYPES = ("WORKER_STALLED", "WORKER_RECOVERED")

#: 관리자가 보내는 공지 — 일반 · 긴급 두 종류(``foms/api/notifications/__init__.py`` ``api_notifications_send``).
ANNOUNCEMENT_TYPE = "ANNOUNCEMENT"
URGENT_ANNOUNCEMENT_TYPE = "URGENT_ANNOUNCEMENT"
ANNOUNCEMENT_TYPES = (ANNOUNCEMENT_TYPE, URGENT_ANNOUNCEMENT_TYPE)

#: 잠금 화면 공지 제목(본문) 최대 글자 수 — 넘으면 잘라 "…" 를 붙인다. 주문에 걸린 공지는 앞에 ``고객 #번호 · `` 가 더 붙는다.
ANNOUNCEMENT_TITLE_MAX = 40

#: 긴급 표시가 붙어도 일반 긴급 글이 아니라 자기 글이 있는 종류.
_URGENT_WITH_OWN_TEXT = frozenset({"URGENT_MENTION", "NAVER_ORDER_CLAIMED", "NAVER_APP_EXPIRY", *ANNOUNCEMENT_TYPES})

_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_NAME_MAX = 20

#: 종류마다 (제목, 본문 꼬리). 꼬리 앞에 ``이름 #번호 · `` 가 붙는다. 사실이 필요한 종류는 ``_resolve`` 가 따로 만든다.
_STATIC: Dict[str, Tuple[str, str]] = {
    "DRAWING_REVISION": ("도면 수정 요청", "수정 요청이 들어왔습니다"),
    "DRAWING_TRANSFER_CANCELLED": ("도면 전달 취소", "도면팀이 전달을 취소했습니다. 받은 도면은 쓰지 마세요"),
    "DRAWING_CUSTOMER_CONFIRMED": ("고객컨펌 완료", "최종 도면을 올리고 생산으로 넘겨 주세요"),
    "DRAWING_HANDED_TO_PRODUCTION": ("생산으로 넘어감", "최종 도면이 올라가 생산으로 넘어갔습니다"),
    "NAVER_ORDER_CLAIMED": ("네이버 취소 · 반품", "네이버에서 취소 · 반품 상태가 바뀌었습니다. 눌러서 확인해 주세요"),
    "AS_DRAWING_REQUEST": ("AS 도면 부탁", "AS 도면을 부탁했습니다"),
    "AS_DRAWING_TRANSFERRED": ("AS 도면 도착", "AS 도면이 왔습니다. 확인해 주세요"),
    "AS_DRAWING_REVISION": ("AS 도면 수정 요청", "AS 도면 수정 요청이 들어왔습니다"),
    "DRAFT_SENT_NOT_REGISTERED": ("주문 등록 안 됨", "쓰던 주문이 등록되지 않았습니다. 이어서 등록해 주세요"),
    "DRAFT_NOT_REGISTERED": ("주문 등록 안 됨", "쓰던 주문이 등록되지 않았습니다. 이어서 등록해 주세요"),
    "MEASURE_SAME_DAY_ADDED": ("긴급 실측 추가", "오늘 실측이 긴급 추가됐습니다"),
    "SALES_COMMISSION_DEDUCTION": ("수수료 차감", "수수료 차감이 바뀌었습니다. 눌러서 확인해 주세요"),
    "SALES_ORDER_ASSIGNED": ("새 주문 배정", "새 주문이 배정됐습니다. 눌러서 확인해 주세요"),
    "ORDER_HOLD_ON": ("주문 보류", "주문을 보류했습니다. 눌러서 까닭을 확인해 주세요"),
    "ORDER_HOLD_OFF": ("보류 풀림", "보류를 풀었습니다. 눌러서 확인해 주세요"),
    "ORDER_HOLD_CHECK": ("보류 확인하는 날", "오늘 보류를 다시 확인하는 날입니다. 눌러서 확인해 주세요"),
    # 기사님이 [시공 완료]를 누름 — 출고 · CS · 회계 팀과 그 주문 영업 담당 폰에(설계서 2026-12-17-installer-dayoff-and-notices §3).
    "CONSTRUCTION_DONE": ("시공 완료", "기사님이 시공을 마쳤습니다"),
    "INSTALLER_DAYOFF_CANCELED": ("휴무 취소", "기사님이 휴무를 취소했습니다. 눌러서 확인해 주세요"),
    "CONSTRUCTION_UNDONE": ("시공 완료 취소", "잘못 누른 시공 완료를 취소했습니다"),
    # 회계팀이 시공비 문의에 답함 — 기사님 폰에만. 금액 · 줄 내용은 잠금 화면에 싣지 않는다(설계서 2026-12-19 §3.5).
    "INSTALLER_PAY_INQUIRY_ANSWERED": ("시공비 문의에 답이 왔습니다", "회계팀이 답을 남겼습니다. 눌러서 확인해 주세요"),
    "SHIPMENT_LOAD_CHANGED": ("상차지 변경", "상차지가 바뀌었습니다. 눌러서 출고 탭을 확인해 주세요"),
    "PRODUCTION_DEFECT_ALERT": ("생산 불량", "불량을 알렸습니다. 눌러서 확인해 주세요"),
    "HAUD_CONSULT_MESSAGE": (
        "하우드 상담 새 글",
        "지방 주문 고객이 하우드 채널톡에 글을 남겼습니다. 눌러서 확인해 주세요",
    ),
    NOTIFY_DRAFT_READY: ("상담 초안", "새 상담 초안이 떴습니다. 눌러서 보내기 화면을 여세요"),
    "PARTNER_STATEMENT_DUE": ("명세서 발행 대기", "협력사 명세서를 발행해 주세요"),
    # 주문 없이 나가면 도면 마감 · 공장 요청 모듈 글을 못 쓴다 — 그때만 쓰는 글이다.
    DRAWING_DEADLINE_DUE: ("도면 마감 알림", "도면 마감 확인이 필요합니다. 눌러서 도면 작업실을 여세요"),
    DRAWING_FACTORY_REQUEST: ("도면 수정 요청", "공장에서 도면 수정을 요청했습니다"),
    DRAWING_FACTORY_REQUEST_REJECTED: ("요청 반려", "도면팀이 요청을 반려했습니다"),
    "WORKER_STALLED": ("자동 처리가 멈췄습니다", "발주확인·발송처리 같은 자동 처리가 멈췄습니다. 앱을 열어 확인하세요."),
    "WORKER_RECOVERED": ("자동 처리가 다시 시작됐습니다", "자동 처리가 다시 시작됐습니다."),
    "AREA_RETURNED": ("옛 화면으로 되돌렸습니다", "새 화면에서 오류가 이어져 옛 화면으로 되돌렸습니다. 눌러서 확인해 주세요"),
    # 공지는 보낸 사람 · 공지 제목을 알 때 ``announcement_text`` 가 글을 만든다 — 아래는 종류만 아는 자리의 글이다.
    ANNOUNCEMENT_TYPE: ("공지", "새 공지가 있습니다. 눌러서 확인해 주세요"),
    URGENT_ANNOUNCEMENT_TYPE: ("긴급 공지", "새 긴급 공지가 있습니다. 눌러서 확인해 주세요"),
    # AI 상담 초안 메모 안전장치(``foms/services/cs_agent/drafting_post.py`` ``_ALERTS``) — 관리자만 받는다.
    "CS_MEMO_PUBLIC": ("상담 메모 확인", "AI 초안 메모가 손님에게 보였을 수 있어 초안을 껐습니다. 눌러서 확인해 주세요"),
    "CS_MEMO_UNVERIFIED": (
        "상담 메모 확인",
        "AI 초안 메모가 비공개인지 확인하지 못해 '저장만'으로 바꿨습니다. 눌러서 확인해 주세요",
    ),
    "CS_MODEL_CHANGED": ("상담 AI 모델이 바뀌었습니다", "상담 AI 가 쓰는 모델이 바뀌었습니다. 눌러서 확인해 주세요"),
}

_UNKNOWN: Tuple[str, str] = ("새 알림", "확인이 필요한 새 알림이 있습니다.")


def clean_customer_name(raw: Any) -> str:
    """고객 이름: 공백을 한 칸으로 접고 최대 ``CUSTOMER_NAME_MAX`` 자로 자른다."""
    text = " ".join(str(raw or "").split())
    if len(text) > CUSTOMER_NAME_MAX:
        text = text[: CUSTOMER_NAME_MAX - 1] + "…"
    return text


def _person(value: Any) -> str:
    """사실 칸의 직원 이름 — 읽을 때 한 번 더 접고 자른다."""
    return " ".join(str(value or "").split())[:_NAME_MAX]


def _md(value: Any) -> str:
    """``2026-12-18`` → ``12/18``. 꼴이 다르면 빈 글."""
    match = _DATE_RE.match(value) if isinstance(value, str) else None
    return f"{int(match.group(2))}/{int(match.group(3))}" if match else ""


def _int(value: Any) -> Optional[int]:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _sheets_text(facts: Mapping[str, Any]) -> str:
    """``도면 2번`` · ``도면 1 · 2번``(셋까지) · ``도면 N장``. 칸이 없으면 빈 글."""
    raw = facts.get("sheets")
    sheets = [s for s in raw if isinstance(s, int) and not isinstance(s, bool) and s > 0] if isinstance(raw, list) else []
    if not sheets:
        return ""
    if len(sheets) <= 3:
        return "도면 " + " · ".join(str(s) for s in sheets) + "번"
    return f"도면 {len(sheets)}장"


def _date_move(facts: Mapping[str, Any]) -> str:
    """``12/16 → 12/18``. 한쪽만 있으면 있는 쪽으로, 둘 다 없으면 빈 글."""
    before, after = _md(facts.get("date_from")), _md(facts.get("date_to"))
    if before and after:
        return f"{before} → {after}"
    return ""


def _date_changed_tail(facts: Mapping[str, Any]) -> str:
    moved = _date_move(facts)
    if moved:
        return moved
    after = _md(facts.get("date_to"))
    if after:
        return f"시공일이 {after}로 바뀌었습니다"
    gone, added = _md(facts.get("date_from")), _md(facts.get("date"))
    if gone:  # 이틀 → 하루: 빠진 날만
        return f"{gone} 시공일이 빠졌습니다"
    if added:  # 하루 → 이틀: 늘어난 날만
        return f"{added} 시공일이 추가됐습니다"
    return "시공일이 바뀌었습니다. 확인해 주세요"


def _is_hotfix(title: str, facts: Mapping[str, Any]) -> bool:
    return facts.get("kind") == "drawing_hotfix" or title.strip().startswith(HOTFIX_TITLE_HEAD)


def _production(title: str, facts: Mapping[str, Any]) -> Tuple[str, str]:
    kind = production_change_kind(title, facts)
    if kind == "drawing_hotfix":
        sheets = _sheets_text(facts)
        return "도면 바뀜", f"{sheets + '이' if sheets else '도면이'} 바뀌었습니다. 새 도면으로 작업해 주세요"
    if kind == "construction_date":
        return "시공일 변경", _date_changed_tail(facts)
    if kind == "drawing_resent":
        return "도면 다시 옴", "생산 중인 주문에 새 도면이 왔습니다"
    if kind == "drawing_revision_requested":
        return "도면 수정 중", "도면을 고치고 있습니다. 새 도면을 기다려 주세요"
    if kind == "item_cancelled":
        count = _int(facts.get("count"))
        return "품목 취소", f"제품 {count}개가 취소됐습니다" if count else "제품이 취소됐습니다"
    if kind == "order_cancelled":
        return "주문 취소", "주문이 취소됐습니다. 작업을 멈춰 주세요"
    return "생산 주문 변경", "생산 주문이 바뀌었습니다. 눌러서 확인해 주세요"


def production_short(title: str, facts: Mapping[str, Any]) -> str:
    """생산 변경 한 건의 짧은 말(잠금 화면에서 여러 건을 이어 붙일 때 쓴다)."""
    kind = production_change_kind(title, facts)
    if kind == "drawing_hotfix":
        sheets = _sheets_text(facts)
        return f"{sheets} 바뀜" if sheets else "도면 바뀜"
    if kind == "construction_date":
        moved = _date_move(facts)
        if moved:
            return f"시공일 {moved}"
        gone, added = _md(facts.get("date_from")), _md(facts.get("date"))
        if gone and not facts.get("date_to"):
            return f"시공일 {gone} 빠짐"
        return f"시공일 {added} 추가" if added and not facts.get("date_to") else "시공일 변경"
    if kind == "drawing_resent":
        return "도면 다시 옴"
    if kind == "drawing_revision_requested":
        return "도면 수정 중"
    if kind == "item_cancelled":
        count = _int(facts.get("count"))
        return f"제품 {count}개 취소" if count else "품목 취소"
    if kind == "order_cancelled":
        return "주문 취소"
    return "생산 주문 변경"


def merged_production_body(name: str, order_id: Optional[int], phrases: Sequence[str]) -> str:
    """같은 주문의 생산 변경 여러 건 — 가장 최근 둘까지 잇고 더 있으면 ``외 N건``."""
    shown = list(phrases)[-2:]
    rest = len(phrases) - len(shown)
    tail = " · ".join(shown) + (f" · 외 {rest}건" if rest > 0 else "")
    return _head(name, order_id) + tail


def _transferred(title: str, facts: Mapping[str, Any]) -> Tuple[str, str]:
    if _is_hotfix(title, facts):
        sheets = _sheets_text(facts)
        return "도면 바로 반영", f"{sheets or '도면'}을 고쳐 반영했습니다. 확인할 필요 없습니다"
    if str(facts.get("source_type") or "").startswith("PARTNER"):
        return "협력사에 도면 보냄", "협력사가 확인합니다"
    if facts.get("kind") == "drawing_transferred_revised":
        return "도면 도착", "고친 도면이 왔습니다. 확인해 주세요"
    return "도면 도착", "도면이 왔습니다. 확인해 주세요"


def _regional(title: str, facts: Mapping[str, Any]) -> Tuple[str, str]:
    if facts.get("kind") == "regional_share_failed" or title.startswith("고객에게 도면을 못 보냈습니다"):
        return "도면 못 보냄", "고객에게 도면을 못 보냈습니다. 다시 보내 주세요"
    return "지방 도면 확인", "고친 도면을 고객에게 다시 보낼지 정해 주세요"


def _escalation(facts: Mapping[str, Any]) -> Tuple[str, str]:
    owner, minutes = _person(facts.get("owner_name")), _int(facts.get("minutes"))
    if owner and minutes:
        return "긴급 미확인", f"{owner} 님이 긴급 알림을 {minutes}분째 확인하지 않았습니다"
    return "긴급 미확인", "확인하지 않은 긴급 알림이 있습니다"


def _mention(facts: Mapping[str, Any]) -> Tuple[str, str]:
    who = _person(facts.get("actor_name")) or _person(facts.get("owner_name"))
    return "긴급 호출", f"{who} 님이 불렀습니다" if who else "긴급 호출이 왔습니다"


def _expiry(facts: Mapping[str, Any]) -> Tuple[str, str]:
    days = _int(facts.get("count"))
    if days is None:
        return "네이버 인증 만료", "곧 만료됩니다. 다시 인증해 주세요"
    when = "오늘 만료됩니다" if days == 0 else f"{days}일 뒤 만료됩니다"
    return "네이버 인증 만료", f"{when}. 다시 인증해 주세요"


def _iga(word: str) -> str:
    """받침이 있으면 ``이``, 없으면 ``가``(한글 마지막 글자 기준)."""
    last = word[-1:]
    if "가" <= last <= "힣" and (ord(last) - 0xAC00) % 28 == 0:
        return "가"
    return "이"


def _order_changed(facts: Mapping[str, Any]) -> Tuple[str, str]:
    raw = facts.get("fields")
    words = [w for w in raw if isinstance(w, str)] if isinstance(raw, list) else []
    what = " · ".join(words) if words else "주문 내용"
    return "주문 내용 변경", f"{what}{_iga(what)} 바뀌었습니다. 도면을 확인해 주세요"


def _handoff_due(facts: Mapping[str, Any]) -> Tuple[str, str]:
    day = _md(facts.get("date"))
    when = f"시공일이 {day}인데" if day else "시공일이 얼마 안 남았는데"
    return "생산 안 넘김", f"{when} 아직 생산으로 안 넘겼습니다"


def _file_removed(facts: Mapping[str, Any]) -> Tuple[str, str]:
    sheets = _sheets_text(facts)
    return "도면 한 장 빠짐", f"{sheets}이 빠졌습니다" if sheets else "도면 한 장이 빠졌습니다"


#: 네이버 클레임 알림 제목 ``네이버 {상태} — 이름 · 실측 표식`` 에서 상태 이름만 뽑는다(claim_watch._compose).
#: 상태 이름은 mapping.CLAIM_STATUS_LABELS 의 짧은 한글(취소 요청 · 반품 완료 · 직권취소 완료 …)뿐이라 한글 · 띄어쓰기만 받는다.
_NAVER_CLAIM_TITLE_RE = re.compile(r"^네이버 ([가-힣]+(?: [가-힣]+)?)(?: — | · |$)")


def _naver_claim(title: str) -> Tuple[str, str]:
    """반품 · 교환 · 직권취소도 '취소 요청'으로 뜨던 것을 알림 제목의 실제 상태로 바꾼다(12-18 판정)."""
    m = _NAVER_CLAIM_TITLE_RE.match(title.strip())
    if not m:
        return _STATIC["NAVER_ORDER_CLAIMED"]
    label = m.group(1)
    return f"네이버 {label}", f"네이버에서 {label} 상태로 바뀌었습니다. 눌러서 확인해 주세요"


def resolve(ntype: str, title: str = "", facts: Optional[Mapping[str, Any]] = None) -> Tuple[str, str]:
    """종류 → (제목, 본문 꼬리). 사실 칸이 비어 있어도 4-1 표의 고정 부분은 나온다."""
    facts = facts if isinstance(facts, dict) else {}
    title = str(title or "")
    if ntype == "PRODUCTION_ORDER_CHANGED":
        return _production(title, facts)
    if ntype == "DRAWING_TRANSFERRED":
        return _transferred(title, facts)
    if ntype == "REGIONAL_SHARE_ASK":
        return _regional(title, facts)
    if ntype == "URGENT_ESCALATION":
        return _escalation(facts)
    if ntype == "URGENT_MENTION":
        return _mention(facts)
    if ntype == "NAVER_ORDER_CLAIMED":
        return _naver_claim(title)
    if ntype == "NAVER_APP_EXPIRY":
        return _expiry(facts)
    if ntype == "ERP_ORDER_CHANGED":
        return _order_changed(facts)
    if ntype == "SHIPMENT_ORDER_CHANGED":
        return "시공일 변경", _date_changed_tail(facts)
    if ntype == "DRAWING_FILE_REMOVED":
        return _file_removed(facts)
    if ntype == "DRAWING_HANDOFF_DUE":
        return _handoff_due(facts)
    return _STATIC.get(ntype, _UNKNOWN)


def _head(name: str, order_id: Optional[int]) -> str:
    """본문 맨 앞 ``고객이름 #주문번호 · `` (이름이나 번호가 없으면 있는 것만)."""
    if name and order_id:
        return f"{name} #{order_id} · "
    if order_id:
        return f"주문 #{order_id} · "
    if name:
        return f"{name} · "
    return ""


def announcement_text(
    ntype: str, sender: Any, title: Any, order_id: Optional[int] = None, name: str = ""
) -> Tuple[str, str]:
    """관리자 공지의 (제목, 본문) — 제목 ``공지 · 보낸 사람``(긴급은 ``긴급 공지 · …``), 본문 = 공지 제목.

    보낸 사람이 없으면 제목은 ``공지`` / ``긴급 공지``. 공지 제목은 공백을 접고 ``ANNOUNCEMENT_TITLE_MAX`` 자에서 자른다.
    주문이 걸린 공지는 본문 앞에 ``고객 #번호 · `` 를 붙인다. 공지 본문(message)은 받지도 않는다.
    """
    head = "긴급 공지" if str(ntype or "").strip().upper() == URGENT_ANNOUNCEMENT_TYPE else "공지"
    who = _person(sender)
    subject = " ".join(str(title or "").split())
    if len(subject) > ANNOUNCEMENT_TITLE_MAX:
        subject = subject[: ANNOUNCEMENT_TITLE_MAX - 1] + "…"
    subject = subject or "새 공지가 있습니다"
    return (f"{head} · {who}" if who else head), _head(name, order_id) + subject


def generic_title(urgent: bool, ntype: str) -> str:
    """종류만 아는 제목(주문 · 사실 칸을 모를 때)."""
    if urgent and ntype not in _URGENT_WITH_OWN_TEXT:
        return "긴급 알림"
    return resolve(ntype)[0]


def generic_body(urgent: bool, ntype: str) -> str:
    """종류만 아는 본문(이름 · 번호 없음)."""
    if urgent and ntype not in _URGENT_WITH_OWN_TEXT:
        return "긴급 확인이 필요한 알림이 있습니다."
    return resolve(ntype)[1]


def order_bound_text(
    urgent: bool,
    ntype: str,
    order_id: Optional[int],
    name: str,
    title: str = "",
    facts: Optional[Mapping[str, Any]] = None,
    sender: Any = "",
) -> Tuple[str, str]:
    """주문에 걸린 알림의 (제목, 본문). 사실 칸이 없어도 나온다. ``sender`` 는 공지를 보낸 사람 이름(공지에서만 읽는다)."""
    if ntype in ANNOUNCEMENT_TYPES:
        return announcement_text(ntype, sender, title, order_id, name)
    if urgent and ntype not in _URGENT_WITH_OWN_TEXT:
        # 현장 알람과 그 밖의 일반 긴급 글은 그대로다.
        if name and order_id:
            return f"긴급 알림 · {name}", f"주문 #{order_id} ({name}) 긴급 확인이 필요한 알림이 있습니다."
        return generic_title(True, ntype), generic_body(True, ntype)
    head_title, tail = resolve(ntype, title, facts)
    head = "" if ntype in WORKER_HEALTH_TYPES else _head(name, order_id)
    return head_title, head + tail
