"""AS 기록을 화면에 보일 차례와 글로 만든다."""

from __future__ import annotations

from typing import Any

from foms.areas.as_visits.service.log import (
    AS_VERDICT_LABELS,
    AS_VERDICT_UNRESOLVED,
    _TYPE_LABELS,
    _legacy_entries_from_content,
)
from foms.services.datetime_kst import format_datetime_kst, now_utc_naive, parse_datetime_utc


def format_relative_kst(ts: str | None) -> str:
    """UTC naive ISO → 상대 표기('N분 전'/'어제' 등). 없으면 빈 문자열."""
    dt = parse_datetime_utc(ts) if ts else None
    if dt is None:
        return ""
    now = parse_datetime_utc(now_utc_naive())
    delta = (now - dt).total_seconds()
    if delta < 60:
        return "방금"
    if delta < 3600:
        return f"{int(delta // 60)}분 전"
    if delta < 86400:
        return f"{int(delta // 3600)}시간 전"
    if delta < 172800:
        return "어제"
    return f"{int(delta // 86400)}일 전"


def decorate_entry(entry: dict) -> dict:
    """렌더용 파생 필드 추가(원본 불변, 얕은 복사). API 단건 렌더도 재사용(public)."""
    out = dict(entry)
    ts = entry.get("ts")
    out["ts_abs"] = (format_datetime_kst(ts, "%Y-%m-%d %H:%M") or "") if ts else ""
    out["ts_rel"] = format_relative_kst(ts)
    out["type_label"] = _TYPE_LABELS.get(entry.get("type"), "메모")
    if entry.get("type") == "completion" and entry.get("visit_verdict") == AS_VERDICT_UNRESOLVED:
        out["type_label"] = "AS 방문"  # 기사님 폰 [미결] 기록은 'AS 완료'가 아니라 다녀온 기록이다
    out["is_system"] = entry.get("type") == "system"
    out["is_legacy"] = entry.get("legacy") is True
    out["is_edited"] = bool(entry.get("edited_at"))
    # round 없는 구항목은 1회차로 간주(회차가 생기기 전 기록에는 번호를 거슬러 찍지 않았다).
    raw_round = entry.get("round")
    out["round"] = raw_round if isinstance(raw_round, int) and raw_round >= 1 else 1
    out["is_verdict"] = entry.get("type") == "verdict"
    out["verdict_label"] = AS_VERDICT_LABELS.get(entry.get("verdict"), "") if out["is_verdict"] else ""
    return out


def latest_client_log_text(
    sd: dict | None, *, log_type: str, cycle_ids: tuple[str | None, ...] | None = None,
) -> str:
    """as_log에서 soft-delete·legacy 제외, 지정 유형의 최신 항목 text를 반환한다.

    Args:
        sd: 주문 structured_data (None 허용).
        log_type: as_log 항목 type (예: 'material').
        cycle_ids: 조회할 AS 건 ID. 튜플 안의 None은 건 ID가 없는 기록을 포함한다.
            인자를 생략하면 모든 건을 조회한다.

    Returns:
        최신 항목의 text. 해당 항목이 없으면 빈 문자열. legacy 항목(as_content
        마이그레이션 산물, type='memo')은 build_as_timeline_view가 스트림
        최신 판정에서 분리하는 규칙과 정합하도록 여기서도 제외한다.
    """
    shipment = (sd or {}).get("shipment") or {}
    entries = shipment.get("as_log")
    if not isinstance(entries, list):
        return ""
    best: tuple[str, int] | None = None
    best_text = ""
    for idx, e in enumerate(entries):
        if not isinstance(e, dict):
            continue
        if e.get("deleted") is True:
            continue
        if e.get("legacy") is True:
            continue
        if e.get("type") != log_type:
            continue
        if cycle_ids is not None and e.get("cycle_id") not in cycle_ids:
            continue
        key = (e.get("ts") or "", idx)
        if best is None or key > best:
            best = key
            best_text = str(e.get("text") or "")
    return best_text


def _sort_entries(entries: list) -> tuple[dict | None, list[dict], list[tuple[str, int, dict]]]:
    """기록을 첫 접수 · 옛 글에서 옮긴 줄 · 나머지(시각, 자리, 기록)로 가른다."""
    reception: dict | None = None
    legacy: list[dict] = []
    ranked: list[tuple[str, int, dict]] = []
    for idx, e in enumerate(entries):
        # 소프트 삭제: 화면·집계에서만 감추고 원문은 sd에 남긴다(as_log는 append-only —
        # AS 분쟁 시 "언제 뭘 했는지"의 증거라 물리 삭제하지 않는다).
        # 여기 한 곳이 앵커·legacy·스트림·count를 모두 덮는다 — 표면마다 거르면
        # 배지 수와 실제 노출이 갈린다.
        if not isinstance(e, dict) or e.get("deleted") is True:
            continue
        if e.get("legacy") is True:
            legacy.append(decorate_entry(e))
        elif e.get("type") == "reception" and reception is None:
            reception = decorate_entry(e)
        else:
            ranked.append((e.get("ts") or "", idx, e))  # 두 번째 접수부터는 여기로 온다
    return reception, legacy, ranked


def build_as_timeline_view(
    sd: dict | None,
    *,
    recent_limit: int = 8,
    sanitized: tuple[str | None, str | None] | None = None,
) -> dict[str, Any]:
    """앵커(접수/legacy) + 역시간순 스트림 뷰. lazy 마이그레이션은 표시 시점 비파괴.

    Args:
        sd: 주문 structured_data.
        recent_limit: 스트림 노출 개수 상한.
        sanitized: 이미 정리한 ``(as_content, as_content_2)`` HTML(중복 sanitize 방지).
            `_legacy_entries_from_content`로 그대로 전달된다.

    Returns:
        ``{reception, legacy, stream, stream_total, has_more, count}``.
    """
    shipment = (sd or {}).get("shipment") or {}
    entries = shipment.get("as_log")
    if isinstance(entries, list) and entries:
        reception, legacy, ranked = _sort_entries(entries)
    else:
        reception, ranked = None, []
        legacy = [decorate_entry(x) for x in _legacy_entries_from_content(shipment, sanitized)]
    # ts 동률이면 삽입 인덱스로 tie-break. stable sort에 맡기면 동률 그룹이
    # 삽입 순서(오래된 것 우선)로 남아 recent_limit 절단 시 최신 항목이 탈락한다.
    ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
    total = len(ranked)
    # decorate는 절단 후에만 — 항목당 ts 파싱 3회를 전체가 아닌 노출분에만 지불한다.
    stream = [decorate_entry(item[2]) for item in ranked[:recent_limit]]
    return {
        "reception": reception,
        "legacy": legacy,
        "stream": stream,
        "stream_total": total,
        "has_more": total > recent_limit,
        "count": total + (1 if reception else 0) + len(legacy),
    }
