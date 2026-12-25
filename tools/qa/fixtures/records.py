"""기록 보기 구역(보안 로그 · 파일 열람 기록 · 변경 로그 · 변경 사유 집계) 준비물.

이름 · 주소 · 파일 이름은 모두 지어낸 것이다. 시각은 우리 시각으로 적고 DB 에 넣을 때만 바꾼다.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import text

from tools.qa.fixtures import people

LOGINS = people.LOGINS
KST = timezone(timedelta(hours=9))
#: 이미 지워진 사람이 남긴 기록의 번호.
GONE_USER = 990001
CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36"
AGENTS = (
    CHROME,
    f"{CHROME} Edg/149.0.0.0",
    f"{CHROME} OPR/120.0.0.0",
    "Mozilla/5.0 (Linux; Android 15; SM-S928N) AppleWebKit/537.36 SamsungBrowser/28.0 Chrome/130.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Version/18.0 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Safari/604.1",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0",
    "curl/8.5.0",
    "시험-로봇 <b>아주 긴 이름의 처음 보는 프로그램이라 마흔 글자를 훌쩍 넘긴다</b> 끝",
    None,
)


def utc(moment: str) -> datetime:
    """우리 시각 글(`2026-12-16T09:00`)을 DB 가 쓰는 시각으로 바꾼다."""
    return datetime.fromisoformat(moment).replace(tzinfo=KST).astimezone(timezone.utc).replace(tzinfo=None)


def make_order(ctx: Any, name: str, assignees: list[int] | None = None) -> int:
    """주문 하나를 넣고 번호를 돌려준다."""
    import models

    order = models.Order(
        received_date="2026-12-01", customer_name=name, phone="010-0000-0000", address="서울 어딘가 1",
        product="붙박이장", status="RECEIVED", is_erp_order=True, erp_stage_code="RECEIVED",
        structured_data={"parties": {"customer": {"name": name}}, "workflow": {"stage": "RECEIVED"},
                         "assignments": {"drawing_assignee_user_ids": assignees or []}})
    ctx.db_session.add(order)
    ctx.db_session.commit()
    return order.id


def saved_changes(kind: str, count: int, cut: int = 0) -> dict[str, Any]:
    """저장 한 번에 바뀐 칸 여럿을 담은 부가정보."""
    changes: list[Any] = [
        {"path": "schedule.measurement.date", "op": "set", "before": "2026-12-18", "after": "2026-12-20"},
        {"path": "items[0].width", "op": "set", "before": "2400", "after": "2700", "item": "안방 붙박이장"},
        {"path": "parties.customer.phone", "op": "set", "before": None, "after": "010-0000-1111"},
        {"path": "없는.경로", "op": "set", "before": "<i>옛</i>", "after": None}, "글로 남은 줄"][:count]
    detail: dict[str, Any] = {"change_set": f"set-{kind}", "changes": changes, "change_count": count + cut}
    return {**detail, "truncated": cut} if cut else detail


def security_rows(ctx: Any, orders: list[int]) -> list[tuple]:
    """보안 로그 줄: (시각, 사람, 글, 행위, 대상 종류, 대상 번호, 부가정보)."""
    admin, sales, manager = ctx.user.id, ctx.users["sales"].id, ctx.users["cs_manager"].id
    first, second = orders[:2]
    return [
        ("2026-12-15T23:59:59", sales, "자정 바로 앞에 남긴 기록", "LOGIN_OK", "user", sales, None),
        ("2026-12-16T00:00:00", sales, "자정에 남긴 기록", "LOGIN_OK", "user", sales, None),
        ("2026-12-31T23:59:59", sales, "해 바뀌기 바로 앞 기록", "LOGIN_OK", "user", sales, None),
        ("2027-01-01T00:00:00", sales, "새해 첫 기록", "LOGIN_OK", "user", sales, None),
        ("2026-12-16T09:00", admin, "관리자가 계정 전환: qa_cmp → qa_sales", "IMPERSONATE", "user", sales,
         {"impersonator_id": admin, "target_username": "qa_sales"}),
        ("2026-12-16T09:05", admin, f"관리자 복귀: qa_cmp (ID:{admin}) — 전환 계정 ID:{sales}에서 복귀", None, None, None, None),
        ("2026-12-16T09:10", None, "로그인 실패: 없는계정", "LOGIN_FAIL", None, None, {"username": "없는계정"}),
        ("2026-12-16T09:20", sales, "권한 없는 접근", "ACCESS_DENIED", "path", None, {"path": "/trash"}),
        ("2026-12-16T09:21", None, "요청 확인 실패", "CSRF_BLOCKED", "path", None, {"path": "/api/orders"}),
        ("2026-12-16T09:22", sales, "권한 없는 접근 시도: /trash", None, None, None, None),
        ("2026-12-16T09:30", GONE_USER, f"주문 #{first} 수정", None, None, None, None),
        ("2026-12-16T09:40", sales, "수납장 색 변경", "ORDER_FIELD_UPDATED", "order", first,
         {"field": "status", "before": "RECEIVED", "after": "MEASURE", "customer_name": "시험손님적힘"}),
        ("2026-12-16T09:41", sales, "주소 변경", "ORDER_FIELD_UPDATED", "order", second,
         {"field": "address", "after": "<b>서울 다른 곳 2</b>"}),
        ("2026-12-16T09:42", sales, f"주문 #{first} 전화 변경", "ORDER_FIELD_UPDATED", "order", first, {"field": "phone"}),
        ("2026-12-16T09:43", sales, "대상 번호 없는 변경", "ORDER_FIELD_UPDATED", "order", None, {"field": "phone", "after": None}),
        ("2026-12-16T10:00", manager, f"주문 #{first} 저장", "ORDER_STRUCTURED_SAVED", "order", first,
         {**saved_changes("하나", 1), "reason_required": True}),
        ("2026-12-16T10:01", manager, f"주문 #{second} 저장", "ORDER_STRUCTURED_SAVED", "order", second,
         {**saved_changes("여럿", 5, cut=7), "reason_required": True, "field": "status", "after": "MEASURE"}),
        ("2026-12-16T10:02", manager, "변경 목록이 목록이 아닌 저장", "ORDER_STRUCTURED_SAVED", "order", 0,
         {"changes": "글", "change_set": "set-깨짐", "reason_required": True}),
        ("2026-12-16T10:03", admin, "<script>alert(1)</script> 주문 #999999 글", "USER_UPDATE", "user", 0, {"이름": "가나다", "b": [1, 2]}),
        ("2026-12-16T10:04", admin, "", "", None, 7, {}),
        ("2026-12-16T10:05", admin, "부가정보가 목록인 기록", "TEAM_MENU_UPDATE", "team", None, ["CS", "SALES"]),
        ("2026-12-16T10:06", admin, "처음 보는 행위", "SOMETHING_NEW_AND_VERY_LONG_ACTION_NAME", "thing", 3, None),
    ]


def add_security_logs(ctx: Any, orders: list[int]) -> None:
    """보안 로그와, 두 쪽을 넘기는 로그인 기록을 넣는다."""
    import models

    rows = security_rows(ctx, orders)
    who = [ctx.users["sales"].id, ctx.users["production"].id, ctx.user.id]
    rows += [(f"2026-12-{1 + n % 14:02d}T{8 + n % 9:02d}:{n % 60:02d}", who[n % 3], f"로그인 성공 {n}", "LOGIN_OK", "user", who[n % 3],
              None) for n in range(95)]
    for moment, user_id, message, action, kind, target, detail in rows:
        ctx.db_session.add(models.SecurityLog(timestamp=utc(moment), user_id=user_id, message=message, action=action,
                                              target_type=kind, target_id=target, detail=detail))
        ctx.db_session.flush()


def add_changes(ctx: Any, orders: list[int]) -> None:
    """바뀐 칸 원장과 변경 사유."""
    import models

    first, second = orders[:2]
    ledger = (
        ("set-하나", first, "schedule.measurement.date", "2026-12-18", "2026-12-20", None),
        ("set-여럿", second, "schedule.measurement.date", "2026-12-19", "2026-12-20", None),
        ("set-여럿", second, "items[].width", "2400", "2700", "안방 붙박이장"),
        ("set-여럿", second, "없는.경로", "<i>옛</i>", None, None),
        ("set-헤더없음", second, "parties.customer.phone", None, "010-0000-1111", None))
    for change_set, order_id, path, before, after, item in ledger:
        ctx.db_session.add(models.OrderFieldChange(
            change_set_id=change_set, order_id=order_id, path=path.replace("[]", "[0]"), path_template=path, op="set",
            item_index=0 if item else None, item_name=item, before_value=before, after_value=after,
            actor_user_id=ctx.users["cs_manager"].id, created_at=utc("2026-12-16T10:00")))
        ctx.db_session.flush()
    reasons = (("하나", "customer_request", "2026-12-16T10:10"), ("여럿", "input_correction", "2026-12-14T10:10"),
               ("지난달", "customer_request", "2026-11-25T10:10"), ("오래", "other", "2026-10-05T10:10"))
    for name, code, moment in reasons:
        ctx.db_session.add(models.OrderChangeReason(
            change_set_id=f"set-{name}", order_id=first, reason_code=code, reason_note="메모" if code == "other" else None,
            actor_user_id=ctx.users["sales"].id, created_at=utc(moment)))


def file_rows(ctx: Any, orders: list[int]) -> list[tuple]:
    """파일 열람 줄: (시각, 사람, 행위, 읽힌 부가정보, 원문)."""
    sales, first = ctx.users["sales"].id, orders[0]
    key = f"orders/{first}/attachments/시험도면.pdf"
    plain = {"storage_key": key, "order_id": first}
    extra = {**plain, "from": "drawing <b>"}
    return [
        ("2026-12-15T23:59:59", sales, "FILE_VIEW", plain, json.dumps(plain)),
        ("2026-12-16T00:00:00", sales, "FILE_VIEW", {**plain, "suppressed": 4}, json.dumps({**plain, "suppressed": 4})),
        ("2026-12-31T23:59:59", sales, "FILE_DOWNLOAD", plain, json.dumps(plain)),
        ("2027-01-01T00:00:00", sales, "FILE_DOWNLOAD", plain, json.dumps(plain)),
        ("2026-12-16T09:00", ctx.user.id, "FILE_PRESIGNED", plain, json.dumps(plain)),
        ("2026-12-16T09:01", None, "FILE_DOWNLOAD", {**plain, "suppressed": 0}, None),
        ("2026-12-16T09:02", GONE_USER, "FILE_VIEW", None, json.dumps(plain)),
        ("2026-12-16T09:03", sales, "FILE_VIEW", extra, json.dumps(extra)),
        ("2026-12-16T09:04", sales, "FILE_VIEW", None, "{깨진 글"),
        ("2026-12-16T09:05", sales, "FILE_VIEW", None, None),
        ("2026-12-16T09:06", sales, "FILE_VIEW", None,
         json.dumps({"storage_key": "회사/<b>로고</b>.png", "order_id": "글번호"}, ensure_ascii=False)),
        ("2026-12-16T09:07", sales, "FILE_VIEW", {"storage_key": f"orders/{first}9/a.png", "order_id": int(f"{first}9")}, "{}"),
        ("2026-12-10T09:00", sales, f"주문 #{first} 수정 - 고객명: 시험손님가 → 시험손님나", None, json.dumps({"changes": {"이름": "나"}}, ensure_ascii=False)),
        ("2026-12-10T09:01", sales, "주문 목록 조회", None, '["목록"]'),
    ]


def add_file_logs(ctx: Any, orders: list[int]) -> None:
    """파일 열람 기록. 브라우저 글은 차례로 돌려 가며 단다."""
    import models

    rows = file_rows(ctx, orders)
    for n in range(60):
        detail = {"storage_key": f"orders/{orders[n % 3]}/attachments/사진{n}.jpg", "order_id": orders[n % 3]}
        rows.append((f"2026-12-{1 + n % 14:02d}T{8 + n % 9:02d}:{n % 60:02d}", ctx.users["production"].id,
                     ("FILE_VIEW", "FILE_PRESIGNED", "FILE_DOWNLOAD")[n % 3], detail, json.dumps(detail, ensure_ascii=False)))
    for n, (moment, user_id, action, detail, raw) in enumerate(rows):
        ctx.db_session.add(models.AccessLog(
            timestamp=utc(moment), user_id=user_id, action=action, detail=detail, additional_data=raw,
            ip_address=f"203.0.113.{n}" if n % 5 else None, user_agent=AGENTS[n % len(AGENTS)]))
        ctx.db_session.flush()


def add_events(ctx: Any, orders: list[int], drawn: int) -> None:
    """변경 기록. 관리자와 영업은 있고, 협력사와 상담장은 없다."""
    import models

    sales, admin = ctx.users["sales"].id, ctx.user.id
    drawing = {"target": "assignments.drawing_assignee_user_ids", "before": "", "after": "시험생산",
               "before_ids": [], "after_ids": [ctx.users["production"].id], "domain": "DRAWING"}
    status = {"target": "workflow.stage", "before": "RECEIVED", "after": "MEASURE", "reason": "고객 요청"}
    rows = (
        ("2026-12-15T23:59:59", sales, orders[0], "STAGE_CHANGED", status),
        ("2026-12-16T00:00:00", sales, orders[0], "STAGE_CHANGED", {**status, "is_override": True, "reason": "급한 <b>시공</b>"}),
        ("2026-12-16T10:00", sales, drawn, "DRAWING_ASSIGNEE_SET", drawing),
        ("2026-12-16T10:01", sales, orders[2], "SOMETHING_NEW", {"target": "x", "before": "<i>가</i>", "after": "나"}),
        ("2026-12-16T10:02", sales, orders[1], "CHANGE_REVERTED", {"target": "workflow.stage", "before": "MEASURE", "after": "RECEIVED",
                                                                   "reason": "잘못 눌렀음", "is_override": True}),
        ("2026-12-16T10:03", admin, orders[1], "STAGE_CHANGED", {}),
        ("2026-12-16T10:04", admin, drawn, "DRAWING_ASSIGNEE_SET", drawing))
    for moment, user_id, order_id, kind, payload in rows:
        ctx.db_session.add(models.OrderEvent(order_id=order_id, event_type=kind, payload=payload, created_by_user_id=user_id,
                                             created_at=utc(moment)))
        ctx.db_session.flush()


def seed(ctx: Any) -> None:
    """계정 · 주문 · 네 화면의 기록을 심는다."""
    people.finish(ctx)
    orders = [make_order(ctx, name) for name in ("시험손님가", "시험손님나", "<b>시험손님다</b>")]
    drawn = make_order(ctx, "시험손님도면", [ctx.users["production"].id])
    if ctx.db_session.get_bind().dialect.name == "postgresql":
        # 지워진 사람의 번호를 넣으려고 이 저장 동안만 사람 번호 확인을 끈다.
        ctx.db_session.execute(text("SET LOCAL session_replication_role = replica"))
    add_security_logs(ctx, orders)
    add_changes(ctx, orders)
    add_file_logs(ctx, orders)
    add_events(ctx, orders, drawn)
    ctx.db_session.commit()


if __name__ == "__main__":
    from tools.qa.fixtures import serve

    serve(seed, logins=LOGINS)
