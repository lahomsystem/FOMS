"""첨부 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import ApiRun, AreaProfile, BehaveRun, Get
from tools.qa.real_orders import READ_ORDERS, Row, json_at, order_numbers, plan

LOCAL = ("FOMS_QA_LOCAL_FILES=1",)  # 서버가 파일을 바로 내주는 저장소


def _as_logs(get: Get) -> list[Row]:
    """AS 방문마다 따로 붙은 사진. 방문 번호는 그 주문의 AS 첨부에만 적혀 있다."""
    rows = []
    for number in order_numbers(get, READ_ORDERS):
        found = json_at(get, f"/api/orders/{number}/attachments?category=as", "attachments")
        rows += [{"as_order": number, "log": log} for log in {one.get("as_log_id") for one in found} if log][:2]
    return [*({"order": number} for number in order_numbers(get)), *rows]


PROFILE = AreaProfile(
    page="/api/orders/1/attachments",
    root="body",
    new_mark=None,  # 제 화면이 없어 답과, 주문 화면에서 올리고 지우는 일만 견준다
    fixture="files_share",
    tests="attachments.txt",
    api=(
        ApiRun("read", "attachments_read.txt"),
        ApiRun("read-pg", "attachments_read.txt", pg=True),
        ApiRun("write", "attachments_write.txt"),
        ApiRun("write-pg", "attachments_write.txt", pg=True),
        ApiRun("people", "attachments_people.txt"),
        ApiRun("local", "attachments_local.txt", env=LOCAL)),
    behave=(BehaveRun("all", "attachments"),),
    stage_addresses=plan(
        "/api/search", "/api/orders/{as_order}/attachments?as_log_id={log}",
        "/api/search?q=png", "/api/search?q=&category=drawing&file_type=image", "/api/search?q=%EC%97%86%EB%8A%94%ED%8C%8C%EC%9D%BC",
        "/api/search?page=x&per_page=50", "/api/orders/{order}/attachments", "/api/orders/{order}/attachments?category=drawing",
        "/api/orders/{order}/attachments?category=as", "/api/orders/{order}/attachments?category=measurement&item_index=0",
        "/api/orders/{order}/attachments?include_deleted=1",
        "/api/orders/{order}/attachments?category=drawing&include_superseded=1",
        "/api/orders/{as_order}/attachments?category=as&as_log_id={log}", "/api/search?order_id={order}&page=1&per_page=3",
        more=_as_logs))
