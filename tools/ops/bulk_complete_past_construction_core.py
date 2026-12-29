"""BACKLOG-COMPLETE-01 핵심 — 판정·plan 조립·행 단위 apply/rollback (CLI 는 bulk_complete_past_construction.py).

설계·안전 규율·사용법은 CLI 모듈 docstring 과 스펙
``docs/plans/2026-09-22-past-construction-bulk-complete-spec.md`` 참조. 이 모듈은 psycopg 커서와
순수 함수만 담고 argparse·파일 입출력을 모른다(순수 계약 테스트가 DB 없이 붙는 자리).
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Iterable

__all__ = [
    "BATCH_ID", "DEFAULT_REASON", "DEFAULT_CUTOFF_DAYS", "CHUNK_SIZE", "MAIN_STAGE_CODES",
    "AS_OVERLAY_STATUSES", "OPEN_CLAIM_STATUSES", "OLD_CONSTRUCTION_BEFORE", "dict_row",
    "_connect", "_rows", "today_kst", "cutoff_iso", "assert_env_fingerprint",
    "fetch_candidates", "fetch_no_construction", "classify_row", "build_plan",
    "text_dates", "later_construction_date", "items_construction_open", "ITEMS_CONSTRUCTION_OPEN_REASON",
    "completed_workflow", "_snapshot_rows", "apply_one", "rollback_one",
]

try:
    import psycopg
    from psycopg.rows import dict_row
    from psycopg.types.json import Jsonb
except ImportError:  # pragma: no cover - 실행 환경 안내용
    psycopg = None  # type: ignore[assignment]

# 같은 폴더 모듈 — CLI(bulk_complete_past_construction.py)가 이 폴더를 sys.path 에 넣는다.
from bulk_complete_past_construction_remaining import (  # noqa: E402
    ITEMS_CONSTRUCTION_OPEN_REASON,
    is_on_hold,
    items_construction_open,
    later_construction_date,
    text_dates,
)

BATCH_ID = "2026-09-22-backlog"
DEFAULT_REASON = "2026-09 실측·도면 적체 정리(시공일 경과)"
DEFAULT_CUTOFF_DAYS = 7
CHUNK_SIZE = 500

#: 본공정 코드(한글 라벨 포함). 이 밖의 stage(AS_*·COMPLETED·레거시)는 대상 밖.
MAIN_STAGE_CODES = frozenset({
    "RECEIVED", "MEASURE", "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "CS",
    "주문접수", "실측", "도면", "고객컨펌", "생산", "시공",
})
AS_OVERLAY_STATUSES = frozenset({"AS", "AS_RECEIVED", "AS_COMPLETED"})
#: 재시공이 열린 주문을 건너뛴 까닭 글자.
REMAKE_OPEN_REASON = "remake_open"
HOLD_STATUSES = frozenset({"ON_HOLD"})
LOGISTICS_IN_FLIGHT_STATUSES = frozenset({"SCHEDULED", "SHIPPED_PENDING"})
#: 네이버 클레임 "열림" = 요청·처리중(``mapping.CLAIM_PHASES`` 의 REQUESTED·PROGRESS 와 동일).
OPEN_CLAIM_STATUSES = (
    "CANCEL_REQUEST", "CANCEL_REQUESTED", "RETURN_REQUEST", "RETURN_REQUESTED",
    "EXCHANGE_REQUEST", "CANCELING", "COLLECTING", "COLLECT_DONE",
)
#: 이 날짜보다 앞선 시공일은 입력 오류 가능성이 커 사람 확인 표식을 단다.
OLD_CONSTRUCTION_BEFORE = "2026-07-01"
CLOSED_QUEST_STATUSES = ("COMPLETED", "SUPERSEDED", "CANCELLED", "DONE")

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KST = timezone(timedelta(hours=9))


# --------------------------------------------------------------------------- #
# 접속·조회
# --------------------------------------------------------------------------- #
def _connect(dsn: str, *, readonly: bool):
    """DSN 으로 접속한다(plan 은 read-only 세션).

    Args:
        dsn: PostgreSQL 접속 문자열.
        readonly: True 면 세션을 읽기 전용으로 고정한다.

    Returns:
        psycopg connection.

    Raises:
        SystemExit: psycopg 미설치.
    """
    if psycopg is None:
        raise SystemExit("psycopg 가 필요합니다: pip install 'psycopg[binary]'")
    # ClientCursor = 옛 드라이버(psycopg2)와 같은 클라이언트 쪽 바인딩 — 이 도구의 SQL 은 그 기준으로 쓰였다.
    conn = psycopg.connect(dsn, cursor_factory=psycopg.ClientCursor)
    if readonly:
        conn.read_only = True
    return conn


def _rows(conn, sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """딕셔너리 커서로 조회한다."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params or {})
        return [dict(row) for row in cur.fetchall()]


def today_kst() -> date:
    """KST 달력 오늘."""
    return datetime.now(KST).date()


def cutoff_iso(today: date, cutoff_days: int) -> str:
    """``today - cutoff_days`` 의 ISO 날짜. 시공일이 이 값 **미만**이면 후보."""
    return (today - timedelta(days=cutoff_days)).isoformat()


def assert_env_fingerprint(conn, expect_env: str | None) -> None:
    """데이터 지문으로 dev/staging/production 을 가른다(DSN 링크 오염 사고 방어).

    운영 DB 에는 ``TESTCLR%`` 고객이 0건, 스테이징에는 1건 이상이다(메모리 실측).

    Args:
        conn: 접속.
        expect_env: ``production`` | ``staging`` | None(검사 생략).

    Raises:
        SystemExit: 지문 불일치.
    """
    if not expect_env:
        return
    row = _rows(conn, "SELECT count(*) AS n FROM orders WHERE customer_name LIKE 'TESTCLR%%'")[0]
    n = int(row["n"])
    if expect_env == "production" and n != 0:
        raise SystemExit(f"지문 불일치: TESTCLR 고객 {n}건 — 운영 DB 가 아니다. 중단.")
    if expect_env == "staging" and n == 0:
        raise SystemExit("지문 불일치: TESTCLR 고객 0건 — 스테이징 DB 가 아니다. 중단.")


_CANDIDATE_SQL = """
SELECT o.id, o.customer_name, o.status, o.is_erp_order, o.erp_stage_code,
       o.erp_construction_date, o.erp_measurement_date, o.as_axis_status, o.remake_status,
       o.erp_stage_updated_at,
       o.structured_data->'workflow' AS workflow,
       coalesce((o.structured_data->'meta'->>'draft') = 'true', false) AS meta_draft,
       (SELECT count(*) FROM jsonb_array_elements(
            CASE WHEN jsonb_typeof(o.structured_data->'quests') = 'array'
                 THEN o.structured_data->'quests' ELSE '[]'::jsonb END) q
         WHERE upper(coalesce(q->>'status','')) <> ALL(%(closed_quest)s)) AS open_quests,
       EXISTS (SELECT 1 FROM external_order_links l
                WHERE l.order_id = o.id
                  AND upper(coalesce(l.triage_state->'claim_sync'->>'last_status','')) = ANY(%(open_claim)s)
              ) AS naver_claim_open,
       (SELECT min(d.date) FROM order_schedule_dates d
         WHERE d.order_id = o.id AND d.kind = 'construction'
           AND d.date ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
           AND d.date >= %(cutoff)s) AS later_construction_date,
       o.structured_data->'schedule'->'construction'->>'date' AS construction_text,
       o.structured_data->'items' AS items,
       o.structured_data->'item_construction_done' AS item_construction_done
  FROM orders o
 WHERE o.deleted_at IS NULL
   AND o.status <> 'DELETED'
   AND o.erp_construction_date IS NOT NULL
   AND o.erp_construction_date <> ''
   AND o.erp_construction_date < %(cutoff)s
   AND coalesce(o.erp_stage_code, '') NOT IN ('COMPLETED','완료','AS_COMPLETED','AS완료')
 ORDER BY o.id
"""


def fetch_candidates(conn, *, cutoff: str) -> list[dict[str, Any]]:
    """시공일이 ``cutoff`` 미만인 미종결 주문을 넓게 가져온다(분류는 :func:`classify_row`).

    제외 사유를 plan 에 전부 남기려고 SQL 에서는 최소만 거른다(삭제·종결 stage·시공일 없음).

    Args:
        conn: 접속(read-only).
        cutoff: ISO 날짜. 시공일이 이 값 미만이면 후보.

    Returns:
        행 dict 목록(id 오름차순).
    """
    # psycopg 는 튜플을 ``IN (...)`` 목록으로 풀지 않는다 — 리스트(text[]) + ``ANY``/``ALL`` 로 넘긴다.
    return _rows(conn, _CANDIDATE_SQL, {
        "cutoff": cutoff,
        "closed_quest": list(CLOSED_QUEST_STATUSES),
        "open_claim": list(OPEN_CLAIM_STATUSES),
    })


_NO_CONSTRUCTION_SQL = """
SELECT o.id, o.customer_name, o.status, o.erp_stage_code, o.erp_measurement_date,
       o.as_axis_status, o.manager_name, o.created_at
  FROM orders o
 WHERE o.deleted_at IS NULL AND o.status <> 'DELETED' AND o.is_erp_order = true
   AND NOT (o.status = 'DRAFT' OR coalesce(o.structured_data->'meta'->>'draft','') = 'true')
   AND coalesce(o.erp_stage_code,'') IN ('MEASURE','실측','DRAWING','도면')
   AND (o.erp_construction_date IS NULL OR o.erp_construction_date = '')
 ORDER BY o.erp_stage_code, o.erp_measurement_date NULLS FIRST, o.id
"""


def fetch_no_construction(conn) -> list[dict[str, Any]]:
    """시공일 없는 실측·도면 주문(자동 판정 불가 — 영업팀 검토 목록)."""
    return _rows(conn, _NO_CONSTRUCTION_SQL)


# --------------------------------------------------------------------------- #
# 순수 판정 (남은 시공 판정 두 가지는 bulk_complete_past_construction_remaining.py)
# --------------------------------------------------------------------------- #
#: 적용 직전 재확인용 — 후보 질의의 ``later_construction_date`` 하위 질의와 같은 조건.
_LATER_DATE_SQL = """
SELECT min(d.date) AS later FROM order_schedule_dates d
 WHERE d.order_id = %(oid)s AND d.kind = 'construction'
   AND d.date ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' AND d.date >= %(cutoff)s
"""


def classify_row(row: dict[str, Any], *, cutoff: str | None = None
                 ) -> tuple[str | None, str | None, list[str]]:
    """행 하나를 ``(mode, skip_reason, flags)`` 로 판정한다.

    ``mode`` 는 ``main`` | ``as_stage_only`` | None(제외). 제외면 ``skip_reason`` 이 채워진다.
    ``flags`` 는 처리하되 사람이 한 번 봐야 하는 표식(옛 시공일·열린 quest).

    Args:
        row: :func:`fetch_candidates` 행(또는 같은 키를 가진 dict).
        cutoff: 후보 판정에 쓴 ISO 날짜. 주면 주문 칸 글도 다시 읽어 남은 시공일을 찾는다.

    Returns:
        (mode, skip_reason, flags).
    """
    status = str(row.get("status") or "").strip()
    stage = str(row.get("erp_stage_code") or "").strip()
    cons = str(row.get("erp_construction_date") or "").strip()
    as_axis = row.get("as_axis_status")

    if not row.get("is_erp_order"):
        return None, "non_erp", []
    if status == "DRAFT" or bool(row.get("meta_draft")):
        return None, "draft", []
    if not _DATE_RE.match(cons):
        return None, "construction_date_malformed", []
    if stage not in MAIN_STAGE_CODES:
        return None, "stage_not_main", []
    if status in HOLD_STATUSES or is_on_hold(row):
        return None, "on_hold", []
    if status in LOGISTICS_IN_FLIGHT_STATUSES:
        return None, "logistics_in_flight", []
    if bool(row.get("naver_claim_open")):
        return None, "naver_claim_open", []
    # 재시공(장 하나만 다시 만들기)이 열린 주문 — 재방문 [시공 완료]만 닫는다(설계서 2026-12-16 §5).
    if row.get("remake_status"):
        return None, REMAKE_OPEN_REASON, []
    # 시공일이 여럿인 주문 — 첫 날만 지났고 뒤 시공이 남았으면 닫지 않는다(main · as_stage_only 모두).
    if later_construction_date(row, cutoff):
        return None, "later_construction_date", []
    # 제품마다 '시공 끝'(2단계 N7) — 먼저 끝낸 제품이 있고 남은 제품도 있으면 스위치와 상관없이 닫지 않는다.
    if items_construction_open(row):
        return None, ITEMS_CONSTRUCTION_OPEN_REASON, []

    flags: list[str] = []
    if cons < OLD_CONSTRUCTION_BEFORE:
        flags.append("old_construction_date")
    if int(row.get("open_quests") or 0) > 0:
        flags.append("open_quests")

    is_as = bool(as_axis) or status in AS_OVERLAY_STATUSES
    return ("as_stage_only" if is_as else "main"), None, flags


def build_plan(rows: Iterable[dict[str, Any]], *, cutoff: str, today: str,
               cutoff_days: int) -> dict[str, Any]:
    """후보 행을 plan JSON 구조로 접는다(쓰기 없음).

    Args:
        rows: :func:`fetch_candidates` 결과.
        cutoff: 후보 판정에 쓴 ISO 날짜.
        today: KST 오늘 ISO.
        cutoff_days: 여유일.

    Returns:
        ``{batch, today, cutoff, cutoff_days, items, skipped, summary}``.
    """
    items: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for row in rows:
        mode, reason, flags = classify_row(row, cutoff=cutoff)
        base = {
            "order_id": int(row["id"]),
            "customer_name": row.get("customer_name") or "",
            "observed_status": str(row.get("status") or ""),
            "observed_stage": str(row.get("erp_stage_code") or ""),
            "observed_as_axis": row.get("as_axis_status"),
            "construction_date": row.get("erp_construction_date"),
        }
        if mode is None:
            entry = {**base, "reason": reason}
            if reason == "later_construction_date":
                entry["later_construction_date"] = later_construction_date(row, cutoff)
            skipped.append(entry)
            continue
        items.append({
            **base,
            "mode": mode,
            "flags": flags,
            "open_quests": int(row.get("open_quests") or 0),
            "to_stage": "COMPLETED",
            "to_status": "COMPLETED" if mode == "main" else base["observed_status"],
        })
    summary = {
        "items": len(items),
        "main": sum(1 for i in items if i["mode"] == "main"),
        "as_stage_only": sum(1 for i in items if i["mode"] == "as_stage_only"),
        "flag_old_construction_date": sum(1 for i in items if "old_construction_date" in i["flags"]),
        "flag_open_quests": sum(1 for i in items if "open_quests" in i["flags"]),
        "skipped": {},
        "by_stage": {},
    }
    for s in skipped:
        summary["skipped"][s["reason"]] = summary["skipped"].get(s["reason"], 0) + 1
    for i in items:
        key = f"{i['observed_stage']}/{i['mode']}"
        summary["by_stage"][key] = summary["by_stage"].get(key, 0) + 1
    return {
        "batch": BATCH_ID, "today": today, "cutoff": cutoff, "cutoff_days": cutoff_days,
        "items": items, "skipped": skipped, "summary": summary,
    }


def completed_workflow(workflow: Any, *, now: datetime, batch: str = BATCH_ID) -> dict[str, Any]:
    """``workflow`` dict 를 COMPLETED 로 옮긴 새 dict(원본 불변).

    ``stage_override`` 표식은 기존 강제 변경과 같은 이유로 남긴다 — 이후 폼 저장의
    "실측일 있으면 RECEIVED→MEASURE 자동 전진" 이 이 변경을 되돌리지 못하게.

    Args:
        workflow: 기존 ``structured_data.workflow``(dict 가 아니면 빈 것으로 본다).
        now: 기록 시각(naive UTC).
        batch: 표식에 남길 배치 이름(매일 자동 실행은 ``auto-YYYY-MM-DD``).

    Returns:
        새 workflow dict.
    """
    wf = dict(workflow) if isinstance(workflow, dict) else {}
    stamp = now.isoformat()
    wf["stage"] = "COMPLETED"
    wf["stage_updated_at"] = stamp
    wf["stage_override"] = {
        "at": stamp, "stage": "COMPLETED", "batch": batch,
        "measurement_date": wf.get("measurement_date"),
    }
    return wf

def _snapshot_rows(conn, ids: list[int]) -> list[dict[str, Any]]:
    """되돌리기용 현재값(workflow dict 원본 포함)."""
    if not ids:
        return []
    rows = _rows(conn, """
        SELECT id, status, erp_stage_code, erp_stage_updated_at, as_axis_status,
               structured_data->'workflow' AS workflow
          FROM orders WHERE id = ANY(%(ids)s) ORDER BY id
    """, {"ids": ids})
    for r in rows:
        if r.get("erp_stage_updated_at") is not None:
            r["erp_stage_updated_at"] = r["erp_stage_updated_at"].isoformat()
    return rows


def apply_one(cur, item: dict[str, Any], *, actor_user_id: int, now: datetime,
              reason: str, cutoff: str | None = None, batch: str = BATCH_ID,
              keep_before: bool = False) -> str:
    """항목 1건을 적용한다(호출부가 트랜잭션 소유).

    Args:
        cur: dict_row 커서.
        item: plan 항목.
        actor_user_id: 이벤트·감사행 행위자.
        now: 기록 시각(naive UTC).
        reason: 사유 문자열.
        cutoff: plan 의 기준일. 주면 잠근 뒤 남은 시공일을 다시 확인한다(plan 뒤에 더해진 날짜).
        batch: 이벤트·감사행·표식의 배치 이름.
        keep_before: True 면 이전값(스냅샷 행 모양)을 이벤트 payload ``before`` 에 싣는다 —
            스냅샷 파일이 남지 않는 매일 자동 실행이 ``rollback --from-events`` 로 되돌릴 근거.

    Returns:
        ``applied`` 또는 ``skipped:<사유>``.
    """
    oid = int(item["order_id"])
    cur.execute("""SELECT status, erp_stage_code, erp_stage_updated_at, as_axis_status, remake_status,
                          structured_data
                     FROM orders WHERE id = %s FOR UPDATE""", (oid,))
    row = cur.fetchone()
    if row is None:
        return "skipped:주문 없음"
    if (str(row["status"] or "") != item["observed_status"]
            or str(row["erp_stage_code"] or "") != item["observed_stage"]
            or (row["as_axis_status"] or None) != (item.get("observed_as_axis") or None)):
        return (f"skipped:stale(status={row['status']} stage={row['erp_stage_code']} "
                f"as={row['as_axis_status']})")
    if row.get("remake_status"):  # plan 뒤에 재시공이 접수됐어도 잠근 뒤 다시 본다
        return f"skipped:{REMAKE_OPEN_REASON}"
    structured = dict(row["structured_data"] or {})
    if cutoff:
        cur.execute(_LATER_DATE_SQL, {"oid": oid, "cutoff": cutoff})
        schedule = structured.get("schedule")
        cons = schedule.get("construction") if isinstance(schedule, dict) else None
        later = later_construction_date({
            "later_construction_date": (cur.fetchone() or {}).get("later"),
            "construction_text": cons.get("date") if isinstance(cons, dict) else None,
            "items": structured.get("items"),
        }, cutoff)
        if later:
            return f"skipped:later_construction_date({later})"
    if is_on_hold(structured):  # plan 뒤에 보류했어도 잠근 뒤 다시 본다
        return "skipped:on_hold"
    if items_construction_open(structured):  # plan 뒤에 '시공 끝'이 찍혔어도 잠근 뒤 다시 본다
        return f"skipped:{ITEMS_CONSTRUCTION_OPEN_REASON}"
    before = ({"id": oid, "status": row["status"], "erp_stage_code": row["erp_stage_code"],
               "erp_stage_updated_at": (row["erp_stage_updated_at"].isoformat()
                                        if row["erp_stage_updated_at"] is not None else None),
               "as_axis_status": row["as_axis_status"], "workflow": structured.get("workflow")}
              if keep_before else None)
    structured["workflow"] = completed_workflow(structured.get("workflow"), now=now, batch=batch)
    mode = item["mode"]
    if mode == "main":
        cur.execute("""
            UPDATE orders SET status = 'COMPLETED', erp_stage_code = 'COMPLETED',
                   erp_stage_updated_at = %s, erp_drawing_updated_at = %s,
                   structured_data = %s,
                   mutation_version = mutation_version + 1
             WHERE id = %s
        """, (now, now, Jsonb(structured), oid))
    else:  # as_stage_only — status·AS 축은 손대지 않는다
        cur.execute("""
            UPDATE orders SET erp_stage_code = 'COMPLETED',
                   erp_stage_updated_at = %s, erp_drawing_updated_at = %s,
                   structured_data = %s,
                   mutation_version = mutation_version + 1
             WHERE id = %s
        """, (now, now, Jsonb(structured), oid))
    to_status = "COMPLETED" if mode == "main" else item["observed_status"]
    cur.execute("""
        INSERT INTO order_events(order_id, event_type, payload, created_by_user_id, created_at)
        VALUES (%s, 'STAGE_OVERRIDE', %s, %s, %s)
    """, (oid, Jsonb({
        "from": item["observed_stage"], "to": "COMPLETED", "mode": "skip",
        "manual": False, "batch": batch, "reason": reason, "apply_mode": mode,
        "from_status": item["observed_status"], "to_status": to_status,
        "as_axis_status": item.get("observed_as_axis"), "flags": item.get("flags") or [],
        **({"before": before} if before is not None else {}),
    }), actor_user_id, now))
    cur.execute("""
        INSERT INTO security_logs(timestamp, user_id, message, action, target_type, target_id, detail)
        VALUES (%s, %s, %s, 'ORDER_STATUS_CHANGED', 'order', %s, %s)
    """, (now, actor_user_id,
          f"주문 #{oid} ({item.get('customer_name') or ''}) — 일괄 완료: "
          f"{item['observed_stage']} → COMPLETED / status {item['observed_status']} → {to_status}"
          f" ({reason})", oid,
          Jsonb({
              "field": "status", "before": item["observed_status"], "after": to_status,
              "stage_before": item["observed_stage"], "stage_after": "COMPLETED",
              "batch": batch, "apply_mode": mode, "reason": reason,
          })))
    return "applied"


def rollback_one(cur, row: dict[str, Any], *, actor_user_id: int, now: datetime,
                 batch: str = BATCH_ID) -> str:
    """스냅샷 행 1건을 되돌린다(workflow dict 통째 + status + 평면 컬럼)."""
    oid = int(row["id"])
    cur.execute("SELECT status, erp_stage_code, structured_data FROM orders WHERE id = %s FOR UPDATE",
                (oid,))
    cur_row = cur.fetchone()
    if cur_row is None:
        return "skipped:주문 없음"
    if str(cur_row["erp_stage_code"] or "") != "COMPLETED":
        return f"skipped:현재 stage {cur_row['erp_stage_code']} (이 배치 결과가 아님)"
    structured = dict(cur_row["structured_data"] or {})
    workflow = row.get("workflow")
    if isinstance(workflow, dict):
        structured["workflow"] = workflow
    else:
        structured.pop("workflow", None)
    stage_updated = row.get("erp_stage_updated_at")
    cur.execute("""
        UPDATE orders SET status = %s, erp_stage_code = %s, erp_stage_updated_at = %s,
               erp_drawing_updated_at = %s,
               structured_data = %s, mutation_version = mutation_version + 1
         WHERE id = %s
    """, (row["status"], row.get("erp_stage_code"), stage_updated, stage_updated,
          Jsonb(structured), oid))
    cur.execute("""
        INSERT INTO order_events(order_id, event_type, payload, created_by_user_id, created_at)
        VALUES (%s, 'STAGE_OVERRIDE', %s, %s, %s)
    """, (oid, Jsonb({
        "from": "COMPLETED", "to": row.get("erp_stage_code"), "mode": "restore",
        "manual": True, "batch": batch, "reason": f"{batch} 되돌리기",
        "from_status": cur_row["status"], "restored_status": row["status"],
    }), actor_user_id, now))
    return "applied"
