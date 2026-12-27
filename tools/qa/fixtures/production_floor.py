"""생산 화면(날짜 판 · 공정 · 도면 카드 · 작업 시트 · 자재 · 포장 · 재시공) 비교용 준비물 — 갈래마다 주문 하나.

손님 이름이 곧 붙잡는 갈래다(`시험손님보류` = 보류 중인 주문). 담당 맡기기 · 공정 체크 · 불량 · 자재 · 재시공은 그날로 시계를
옮겨 놓고 저장 API 를 불러 만들고, 단추가 없는 옛 기록만 바로 넣는다. 주문 번호는 `ORDERS` 에 적힌 차례대로 1번부터다.
날짜는 비교 시각 2026-12-16 14:00 에 맞춰 골랐다.
실행: python -m tools.qa.fixtures.production_floor --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Any

import time_machine
from sqlalchemy.orm.attributes import flag_modified

from tools.qa.fixtures import completion, people, serve

FIRST, SECOND, item_uid = completion.FIRST, completion.SECOND, completion.item_uid

#: 생산 화면을 쓰는 사람. 파트 · 반장 · 공장 · 화면 언어는 `finish_people` 이 채운다.
WORKERS: dict[str, tuple[str, dict[str, Any]]] = {
    "cutter": ("시험재단", {"production_part": "cut"}),
    "assembler": ("시험조립", {"production_part": "assemble"}),
    "helper": ("시험보조", {"production_part": "cut", "production_parts": ["cut", "assemble"]}),
    "inspector": ("시험검수", {"production_part": "inspect"}),
    "lead": ("시험반장", {"production_lead": True, "production_pen_write": True}),
    "lead2": ("시험둘째반장", {"production_lead": True, "production_factory": 2}),
    "cutter2": ("시험둘째재단", {"production_part": "cut", "production_factory": 2}),
    "english": ("Test Worker", {"production_part": "assemble", "production_lang": "en"}),
}
LOGINS = {**people.LOGINS,
          **{key: {"username": f"qa_{key}", "role": "STAFF", "team": "PRODUCTION", "name": name}
             for key, (name, _) in WORKERS.items()},
          "drawer": {"username": "qa_drawer", "role": "STAFF", "team": "DRAWING", "name": "시험도면"},
          "shipper": {"username": "qa_shipper", "role": "STAFF", "team": "SHIPMENT", "name": "시험출고"}}

#: 생산 화면의 스위치를 모두 켠다. 끈 쪽은 명령 앞에 `FOMS_PRODUCTION_MATERIALS=0` 처럼 붙여 본다.
SWITCHES = ("FOMS_REMAKE_ENABLED", "FOMS_PRODUCTION_MATERIALS", "FOMS_PRODUCTION_FLOOR_ALARM", "FOMS_PRODUCTION_PEN_RECORD",
            "FOMS_PRODUCTION_LANG", "FOMS_PRODUCTION_DEFECT_BOARD", "FOMS_PRODUCTION_DEFECT_EXTRA",
            "FOMS_PRODUCTION_DEFECT_NOTIFY", "FOMS_PRODUCTION_DEFECT_TAG")
ENV = {**completion.ENV, **{name: os.environ.get(name, "1") for name in SWITCHES},
       # 관리자는 1번, 재단 담당은 그 뒤 people.LOGINS 다음 번호다.
       "FOMS_PEN_REC_USER_IDS": f"1,{len(people.LOGINS) + 2}"}

#: 이름 → (시공일, 도면 장 수, 2공장에서 만드는 도면). 모두 생산 단계로 넣고 1번부터 차례로 번호를 받는다.
ORDERS: dict[str, tuple[str | None, int, tuple[int, ...]]] = {
    "시험손님작업중": ("2026-12-17", 3, ()),       # 1 재단 끝 · 조립 중 · 아직
    "시험손님대기": ("2026-12-17", 2, ()),         # 2 제작 시작 전
    "시험손님나눠": ("2026-12-17", 3, ()),         # 3 품목마다 시공일이 다르다
    "시험손님두공장": ("2026-12-18", 4, (3, 4)),    # 4 1 · 2공장이 나눠 만든다
    "시험손님둘째공장": ("2026-12-18", 2, (1, 2)),  # 5 2공장에서만 만든다
    "시험손님보류": ("2026-12-18", 1, ()),         # 6 보류 중
    "시험손님불량": ("2026-12-19", 2, ()),         # 7 불량 둘(하나는 처리함)
    "시험손님취소품목": ("2026-12-19", 2, ()),      # 8 품목 하나를 취소함
    "시험손님자재": ("2026-12-19", 3, ()),         # 9 자재를 적음 · 자재 없음 · 아직 안 적음
    "시험손님바뀜": ("2026-12-21", 2, ()),         # 10 시공일과 도면이 바뀜(아무도 확인 안 함)
    "시험손님확인함": ("2026-12-21", 1, ()),        # 11 바뀐 것을 반장이 확인함
    "시험손님펜": ("2026-12-22", 2, ()),           # 12 펜 기록과 도면 수정 요청
    "시험손님날짜없음": (None, 1, ()),              # 13 시공일이 없다
    "시험손님지난날": ("2026-12-14", 1, ()),        # 14 시공일이 지났는데 만드는 중
    "시험손님도면없음": ("2026-12-23", 0, ()),      # 15 도면 없이 공정만 체크한다
    "시험손님검수끝": ("2026-12-18", 1, ()),        # 16 도면 작업이 모두 끝나 제작 완료만 남음
    "시험손님완료": ("2026-12-17", 1, ()),          # 17 오늘 제작 완료 → 시공 대기
    "시험손님옛완료": ("2026-10-20", 1, ()),        # 18 완료한 지 오래됨
    "시험손님포장끝": ("2026-12-17", 1, ()),        # 19 포장을 다 하고 출발함
    "시험손님포장중": ("2026-12-17", 1, ()),        # 20 포장 줄을 일부만 체크함
    "시험손님두공장포장": ("2026-12-18", 2, (2,)),  # 21 공장마다 상차한다
    "시험손님재제작대기": ("2026-12-10", 2, ()),    # 22 재시공 접수 뒤 공장이 아직 시작 안 함
    "시험손님재제작중": ("2026-12-10", 2, ()),      # 23 재시공 제작 중
    "시험손님재제작끝": ("2026-12-09", 2, ()),      # 24 재시공 제작 끝 · 재방문 잡힘
    "시험손님재시공전": ("2026-12-16", 2, ()),      # 25 시공 단계 — 재시공을 새로 접수해 볼 주문
    "시험손님방문": ("2026-12-18", 1, ()),          # 26 AS 접수
    "시험손님방문날없음": (None, 1, ()),            # 27 AS 접수, 방문일 없음
    "시험손님지움": ("2026-12-18", 1, ()),          # 28 취소(휴지통)된 주문
    "시험손님영어": ("2026-12-17", 2, ()),          # 29 영어 화면 계정이 맡음
    "시험손님자재많음": ("2026-12-11", 1, ()),      # 30 이번 달에 판을 유난히 많이 쓴 주문
    "시험손님자재앞달": ("2026-11-20", 1, ()),      # 31 앞 달에 제작을 끝낸 주문
    "시험손님되돌림": ("2026-12-18", 2, ()),        # 32 제작 완료 — 완료 취소와 수정 제작을 해 볼 주문
    "시험손님시작전": ("2026-12-22", 1, ()),        # 33 제작 시작 전 — 시작과 시작 취소를 해 볼 주문
    "시험손님컨펌끝": ("2026-12-24", 1, ()),        # 34 고객 컨펌을 마침 — 바로 제작을 시작할 수 있다
    "시험손님컨펌전": ("2026-12-24", 1, ()),        # 35 고객 컨펌이 아직 안 끝남
    "시험손님날짜끝": ("2026-12-17", 2, ()),        # 36 시공일을 나눴고 도면 작업은 모두 끝남
    "시험손님공장끝": ("2026-12-18", 2, (2,)),      # 37 두 공장이 저마다 도면 작업을 모두 끝냄
    "시험손님시공중": ("2026-12-15", 2, ()),        # 38 시공을 시작함 — 재시공 접수 단추가 뜨는 주문
    "시험손님시공중둘": ("2026-12-13", 2, ()),      # 39 시공을 시작함 — 재시공을 접수했다 취소해 볼 주문
}
#: 제작을 아직 시작하지 않은 주문.
WAITING = ("시험손님대기", "시험손님시작전", "시험손님컨펌끝", "시험손님컨펌전")
#: 제작을 끝내 시공 단계로 넘어간 주문.
IN_CONSTRUCTION = ("시험손님완료", "시험손님옛완료", "시험손님포장끝", "시험손님포장중", "시험손님두공장포장", "시험손님재제작대기",
                   "시험손님재제작중", "시험손님재제작끝", "시험손님재시공전", "시험손님자재많음", "시험손님자재앞달", "시험손님되돌림",
                   "시험손님시공중", "시험손님시공중둘")
PARTS = ("cut", "edge", "assemble", "inspect")

#: 자재 목록. 이름 · 갈래 · 단위 · 모델 번호 · 위로 고정. 1번부터 차례로 번호를 받는다.
MATERIALS: tuple[tuple[str, str, str, list[str], bool], ...] = (
    ("흰색 판 18T", "BOARD", "장", ["W-101", "W-102"], True),
    ("나무색 판 18T", "BOARD", "장", [], False),
    ("흰색 엣지 1T", "EDGE", "m", [], False),
    ("브론즈 유리", "GLASS", "개", [], False),
    ("댐핑 경첩", "HARDWARE", "개", ["H-35"], True),
    ("목공 풀", "ETC", "통", [], False),
    ("단종된 손잡이", "HARDWARE", "개", [], False),  # 넣은 뒤 꺼 둔다
)


def finish_people(ctx: Any) -> None:
    """생산 계정의 파트 · 반장 · 공장 · 화면 언어를 채운다."""
    people.finish(ctx)
    for key, (_, columns) in WORKERS.items():
        for column, value in columns.items():
            setattr(ctx.users[key], column, value)
    ctx.db_session.commit()


def hand_token_on_redirect(flask_app: Any) -> None:
    """첫 화면(`/`)이 다른 화면으로 넘기는 답에도 그 사람의 CSRF 토큰을 싣는다.

    비교 도구는 `/` 에서 토큰을 읽는데 생산 · 시공 계정은 `/` 가 생산 화면이나 출고 화면으로 넘어가 저장을 하나도 해 볼 수 없다.
    토큰 검사는 켜 둔 채 이 비교용 서버의 그 답에만 토큰을 더한다.
    """
    from flask import request, session

    from foms.services.request_write_guard import generate_csrf_token

    @flask_app.after_request
    def add_token(resp: Any) -> Any:
        if request.path == "/" and resp.status_code == 302 and session.get("user_id"):
            resp.set_data(resp.get_data(as_text=True) + f'<meta name="csrf-token" content="{generate_csrf_token()}">')
        return resp


def draw_sheet(key: str, title: str) -> None:
    """작은 도면 그림을 저장 폴더에 바로 둔다."""
    from PIL import Image, ImageDraw

    path = Path(os.environ["UPLOAD_FOLDER"]) / key
    path.parent.mkdir(parents=True, exist_ok=True)
    picture = Image.new("RGB", (1200, 840), "white")
    pen = ImageDraw.Draw(picture)
    pen.rectangle((40, 40, 1160, 800), outline="black", width=4)
    for left in (120, 400, 680):
        pen.rectangle((left, 160, left + 280, 680), outline="black", width=3)
        pen.line((left, 420, left + 280, 420), fill="gray", width=2)
    pen.text((60, 60), title, fill="black")
    picture.save(path, "PNG")


class Factory(completion.Desk):
    """생산 주문을 넣고 생산 저장 API 를 부르는 도우미."""

    def send(self, method: str, who: str, moment: str, url: str, body: dict | None = None) -> dict:
        """`moment` 에 `who` 가 보낸 요청의 답. 200 이 아니면 멈춘다."""
        with self._client(who, moment) as client:
            resp = client.open(url, method=method, json=body)
        if resp.status_code != 200:
            raise RuntimeError(f"{method} {url} {resp.status_code} {resp.get_json(silent=True)}")
        return resp.get_json()

    def key(self, name: str, sheet: int = 1) -> str:
        """그 주문의 도면 파일 이름."""
        return f"orders/{self.ids[name]}/drawing/{sheet}.png"

    def drawn(self, name: str, day: str | None, sheets: int, second: tuple[int, ...]) -> None:
        """생산 단계 주문 하나와 확정 도면."""
        number = len(self.ids) + 1
        files = [{"key": f"orders/{number}/drawing/{n}.png", "filename": f"{name} {n}.png", "sheet_id": f"s{number}-{n}",
                  "item_uids": [item_uid(min(n, 2))]} for n in range(1, sheets + 1)]
        more: dict[str, Any] = {"drawing_current_files": files, "drawing_status": "CONFIRMED", "items": [
            {"uid": FIRST, "product_name": "붙박이장", "spec_width": "2400", "spec_height": "2300", "color": "흰색"},
            {"uid": SECOND, "product_name": "화장대", "spec_width": "900", "spec_height": "750", "color": "나무색"}]}
        if second:
            more["drawing_factory"] = {"sheets": {f"s{number}-{n}": 2 for n in second}, "files": {},
                                       "at": "2026-12-10T00:00:00+00:00", "by_name": "시험도면"}
        made = self.order(name, day, "PRODUCTION", **more)
        if made != number:
            raise RuntimeError(f"{name} 번호가 {number} 이 아니라 {made}")
        for n, file in enumerate(files, 1):
            draw_sheet(file["key"], f"ORDER {number} SHEET {n}")

    def mark(self, who: str, moment: str, name: str, part: str, action: str, seen: str, sheet: int = 1, **more: Any) -> None:
        """도면 카드에서 한 번 누른 것으로 만든다."""
        self.post(who, moment, "/api/production/part-marks", {
            "order_id": self.ids[name], "drawing_key": self.key(name, sheet), "part": part, "action": action, "seen": seen, **more})

    def finish_part(self, who: str, name: str, part: str, sheet: int = 1) -> None:
        """2026-12-15 에 한 장을 맡아서 끝낸다."""
        self.mark(who, "2026-12-15T10:00", name, part, "take", "none", sheet)
        self.mark(who, "2026-12-15T11:00", name, part, "done", "need", sheet)

    def production(self, name: str, **more: Any) -> None:
        """주문의 생산 칸을 바로 바꾼다."""
        import models

        order = self.db.get(models.Order, self.ids[name])
        data = dict(order.structured_data)
        data["production"] = {**(data.get("production") or {}), **more}
        order.structured_data = data
        flag_modified(order, "structured_data")
        self.db.commit()

    def event(self, name: str, kind: str, moment: str, payload: dict, who: str = "sales") -> None:
        """지난 일 기록 한 줄. `moment` 는 세계 표준시다."""
        import models

        self.db.add(models.OrderEvent(order_id=self.ids[name], event_type=kind, payload=payload,
                                      created_by_user_id=self.users[who][0], created_at=datetime.fromisoformat(moment)))
        self.db.commit()


def steps(*done: str) -> list[dict]:
    """주문의 공정 칸. `done` 은 끝난 공정."""
    return [{"key": key, "label": key, "done": key in done, "at": "2026-12-15T03:00:00" if key in done else None,
             "by_name": "시험반장" if key in done else None} for key in PARTS]


def seed_orders(desk: Factory) -> None:
    """주문과 도면, 제작 시작 · 완료 기록."""
    import models

    for name, (day, sheets, second) in ORDERS.items():
        desk.drawn(name, day, sheets, second)
    for name, number in desk.ids.items():
        desk.event(name, "STAGE_CHANGED", "2026-12-08T01:00:00", {"from": "CONFIRM", "to": "PRODUCTION"}, "drawer")
        if name in WAITING:
            continue
        done = name in IN_CONSTRUCTION
        desk.production(name, steps=steps(*(PARTS if done else ())))
        desk.db.add(models.ProductionRun(
            order_id=number, status="COMPLETED" if done else "IN_PROGRESS", steps=[], defects=[], is_current=True,
            started_at=datetime(2026, 12, 9, 1, 0)))
        if done:
            desk.change(number, {"status": "CONSTRUCTION", "erp_stage_code": "CONSTRUCTION"}, workflow={"stage": "CONSTRUCTION"})
    desk.db.commit()


def seed_shapes(desk: Factory) -> None:
    """날짜를 나눈 주문 · 취소한 품목 · AS · 휴지통, 그리고 제작을 끝낸 날."""
    for name in ("시험손님나눠", "시험손님날짜끝"):
        desk.change(desk.ids[name], items=completion.split_items("2026-12-17", "2026-12-21"))
    desk.change(desk.ids["시험손님취소품목"], items=[
        {"uid": FIRST, "product_name": "붙박이장"}, {"uid": SECOND, "product_name": "화장대", "cancel": {"reason": "손님 변심"}}])
    for name, visit in (("시험손님방문", "2026-12-18"), ("시험손님방문날없음", None)):
        desk.change(desk.ids[name], {"status": "AS_RECEIVED", "erp_stage_code": "", "erp_construction_date": None},
                    workflow={"stage": ""}, schedule={"as_visit": {"date": visit}} if visit else {},
                    shipment={"as_content": "문짝을 새로 만들어 갈아 주세요"})
    desk.change(desk.ids["시험손님지움"], {
        "status": "DELETED", "original_status": "PRODUCTION", "deleted_at": "2026-12-16 09:00:00"})
    for name, agreed in (("시험손님컨펌끝", True), ("시험손님컨펌전", False)):
        put_in_confirm(desk, name, agreed)
    days = {"시험손님옛완료": "2026-10-15", "시험손님자재앞달": "2026-11-17", "시험손님완료": "2026-12-16"}
    for name in IN_CONSTRUCTION:  # 자재 통계와 완료 목록이 이 기록의 날짜를 본다
        desk.event(name, "PRODUCTION_COMPLETED", f"{days.get(name, '2026-12-09')}T02:00:00",
                   {"from": "PRODUCTION", "to": "CONSTRUCTION"}, "lead")


def put_in_confirm(desk: Factory, name: str, agreed: bool) -> None:
    """주문을 고객 컨펌 단계로 되돌린다. `agreed` 면 담당자가 확인했고 최종 도면도 올렸다."""
    at = "2026-12-14T02:00:00"
    quest = {"stage": "CONFIRM", "title": "고객 컨펌", "status": "COMPLETED" if agreed else "OPEN", "approval_mode": "assignee",
             "required_approvals": ["CS", "SALES"], "team_approvals": {}, "completed_at": at if agreed else None,
             "assignee_approval": {"approved": agreed, "approved_by": desk.users["sales"][0] if agreed else None,
                                   "approved_by_name": "시험영업" if agreed else None, "approved_at": at if agreed else None}}
    sent = [{"action": "TRANSFER", "final_upload": True, "at": at, "files": [{"key": desk.key(name)}]}] if agreed else []
    desk.change(desk.ids[name], {"status": "CONFIRM", "erp_stage_code": "CONFIRM"}, workflow={"stage": "CONFIRM"},
                quests=[quest], drawing_transfer_history=sent)


def _hand(name: str, sheet: int, part: str) -> str:
    """그 도면의 그 파트를 맡을 계정. 2공장 도면은 2공장 반장이 한다."""
    if name == "시험손님공장끝" and sheet == 2:
        return "lead2"
    return {"cut": "cutter", "assemble": "assembler", "inspect": "inspector"}[part]


def seed_marks(desk: Factory) -> None:
    """도면 카드에서 맡고 끝낸 일."""
    desk.finish_part("cutter", "시험손님작업중", "cut")
    desk.mark("assembler", "2026-12-15T13:00", "시험손님작업중", "assemble", "take", "none")
    desk.mark("helper", "2026-12-15T13:10", "시험손님작업중", "cut", "take", "none", 2)
    desk.finish_part("cutter", "시험손님나눠", "cut")
    desk.finish_part("cutter", "시험손님두공장", "cut")
    desk.mark("cutter2", "2026-12-15T10:30", "시험손님두공장", "cut", "take", "none", 3)
    desk.finish_part("cutter2", "시험손님둘째공장", "cut")
    desk.mark("cutter", "2026-12-15T14:00", "시험손님지난날", "cut", "take", "none")
    desk.finish_part("cutter", "시험손님영어", "cut")
    desk.mark("english", "2026-12-15T14:10", "시험손님영어", "assemble", "take", "none")
    desk.post("lead", "2026-12-15T14:20", "/api/production/part-marks/basic", {
        "part": "cut", "seen": "none", "items": [{"order_id": desk.ids["시험손님불량"], "drawing_key": desk.key("시험손님불량")}]})
    for part in ("cut", "assemble", "inspect"):
        for name, sheet in (("시험손님검수끝", 1), ("시험손님날짜끝", 1), ("시험손님날짜끝", 2), ("시험손님공장끝", 1), ("시험손님공장끝", 2)):
            desk.finish_part(_hand(name, sheet, part), name, part, sheet)
    desk.mark("cutter", "2026-12-15T15:30", "시험손님보류", "cut", "take", "none")


def seed_steps(desk: Factory) -> None:
    """공정 체크 · 불량 · 보류."""
    url = f"/api/orders/{desk.ids['시험손님도면없음']}/production"
    desk.post("lead", "2026-12-15T15:00", f"{url}/steps", {"key": "cut", "done": True})
    url = f"/api/orders/{desk.ids['시험손님불량']}/production"
    for minute, reason in enumerate(("자재 불량", "가공 오류")):
        desk.post("lead", f"2026-12-15T15:1{minute}", f"{url}/defect", {"reason": reason, "memo": "문짝 모서리가 깨졌습니다"})
    desk.post("lead", "2026-12-15T15:20", f"{url}/defects/1/resolve", {"done": True})
    desk.post("lead", "2026-12-15T15:40", f"/api/orders/{desk.ids['시험손님보류']}/production/hold",
              {"active": True, "reason": "손님이 색을 다시 고르는 중"})


def seed_changes(desk: Factory) -> None:
    """시공일 · 도면이 바뀐 주문과 그것을 확인한 기록, 반장이 넘긴 일의 알람."""
    drawer = {"by_user_id": desk.users["drawer"][0], "by_user_name": "시험도면", "files_count": 2}
    for name in ("시험손님바뀜", "시험손님확인함"):
        desk.event(name, "CONSTRUCTION_DATE_CHANGED", "2026-12-15T06:00:00", {"from": ["2026-12-19"], "to": ["2026-12-21"]})
    desk.change(desk.ids["시험손님바뀜"], drawing_transfer_history=[
        {**drawer, "at": "2026-12-08T00:30:00"},
        {**drawer, "at": "2026-12-15T07:00:00", "note": "서랍 높이를 고쳤습니다"}])
    desk.post("lead", "2026-12-15T17:00", f"/api/orders/{desk.ids['시험손님확인함']}/production/change-ack")
    # 재단 담당이 하던 일을 반장이 다른 담당에게 넘긴다. 두 사람 모두 알람을 받는다.
    cutter, helper = desk.users["cutter"][0], desk.users["helper"][0]
    desk.mark("cutter", "2026-12-16T09:00", "시험손님바뀜", "cut", "take", "none")
    desk.mark("lead", "2026-12-16T13:30", "시험손님바뀜", "cut", "takeover", "need",
              seen_by=cutter, target_user_id=cutter, to_user_id=helper)


def seed_materials(desk: Factory) -> None:
    """자재 목록과 도면마다 적은 자재."""
    import models

    for minute, (name, category, unit, kinds, pinned) in enumerate(MATERIALS):
        desk.post("lead", f"2026-11-02T09:0{minute}", "/api/production/materials", {
            "name": name, "category": category, "unit": unit, "models": kinds, "pinned": pinned})
    desk.db.expire_all()
    desk.db.get(models.ProductionMaterial, len(MATERIALS)).active = False
    desk.db.commit()

    def use(name: str, sheet: int, moment: str, *lines: tuple[int | str, float], who: str = "lead") -> None:
        """한 장에 쓴 자재. 숫자는 목록 번호, 글은 직접 적은 이름이고, 줄이 없으면 '자재 없음'이다."""
        body = {"lines": [{"material_id": what, "qty": qty} if isinstance(what, int) else {"name": what, "unit": "개", "qty": qty}
                          for what, qty in lines], "none": not lines}
        number = desk.ids[name]
        desk.send("PUT", who, moment, f"/api/orders/{number}/production/materials/sheet:s{number}-{sheet}", body)

    use("시험손님자재", 1, "2026-12-14T10:00", (1, 3.5), (3, 12), (5, 8), ("특수 나사", 20))
    use("시험손님자재", 2, "2026-12-14T10:05")
    use("시험손님두공장", 1, "2026-12-14T11:00", (1, 2), (2, 1.5))
    use("시험손님두공장", 3, "2026-12-14T11:10", (2, 4), ("특수 나사", 5), who="lead2")
    use("시험손님나눠", 1, "2026-12-14T11:20", (4, 2))
    use("시험손님자재많음", 1, "2026-12-08T10:00", (1, 14), (2, 6), (5, 30))
    use("시험손님완료", 1, "2026-12-08T10:10", (1, 2), (6, 1))
    use("시험손님되돌림", 1, "2026-12-08T10:20", (1, 1.5))
    use("시험손님자재앞달", 1, "2026-11-16T10:00", (1, 6), (3, 30))
    use("시험손님펜", 1, "2026-12-14T11:30", (2, 2))


def seed_pen(desk: Factory) -> None:
    """도면 위 펜 기록과 도면 수정 요청, 그 뒤에 갈아 끼운 도면."""
    import models

    lead, number = desk.users["lead"][0], desk.ids["시험손님펜"]
    desk.db.add(models.ProductionDrawingNote(
        order_id=number, drawing_key=desk.key("시험손님펜"), sheet_id=f"s{number}-1", drawing_no=1,
        objects=[{"type": "pen", "points": [200, 200, 500, 300, 700, 260], "stroke": "#e11d48", "strokeWidth": 5}],
        base_w=1200, base_h=840, version=1, updated_by_user_id=lead, updated_by_name="시험반장", created_by_user_id=lead,
        owner_user_id=lead, owner_name="시험반장", updated_at=datetime(2026, 12, 15, 5, 0)))
    desk.db.commit()
    desk.post("lead", "2026-12-15T16:00", f"/api/orders/{number}/production/drawing-request",
              {"targets": [{"key": desk.key("시험손님펜", 2)}], "note": "오른쪽 옆판 길이가 실측과 다릅니다"})
    new_key = f"orders/{number}/drawing/1-new.png"
    draw_sheet(new_key, "NEW SHEET 1")
    files = desk.db.get(models.Order, number).structured_data["drawing_current_files"]
    desk.change(number, drawing_current_files=[{**files[0], "key": new_key}, files[1]])


def seed_packing(desk: Factory) -> None:
    """포장 줄을 다 체크하고 출발한 주문과 일부만 체크한 주문."""
    url = f"/api/erp/shipment/packing/{desk.ids['시험손님포장끝']}"
    rows = desk.send("GET", "lead", "2026-12-16T08:00", url)["data"]["items"]
    desk.post("lead", "2026-12-16T08:10", url, {"updates": [{"key": row["key"], "checked": True} for row in rows]})
    desk.post("lead", "2026-12-16T08:20", url, {"departed": True})
    url = f"/api/erp/shipment/packing/{desk.ids['시험손님포장중']}"
    rows = desk.send("GET", "lead", "2026-12-16T08:30", url)["data"]["items"]
    desk.post("lead", "2026-12-16T08:40", url, {"updates": [{"key": rows[0]["key"], "checked": True}],
                                                  "add": {"label": "여분 문짝", "qty": 2}})


def seed_remakes(desk: Factory) -> None:
    """재시공 접수부터 공장에서 다시 만들어 재방문을 잡은 것까지.

    공장 전달 알림은 반장들을 차례 없이 읽어 보내서 PostgreSQL 에서는 받는 차례가 돌릴 때마다 바뀐다. 심는 동안은 반장을 한 사람만 둔다.
    """
    _set_lead(desk, "lead2", False)
    for name, made in (("시험손님재제작대기", ()), ("시험손님재제작중", ("start",)), ("시험손님재제작끝", ("start", "done"))):
        number = desk.ids[name]
        url = f"/api/orders/{number}/remake"
        desk.post("installer", "2026-12-10T10:00", f"/api/orders/{number}/construction/start")
        photo = desk.photo(number, "installer", "2026-12-10T10:30", "remake_1.png")
        desk.post("installer", "2026-12-10T11:00", url, {"item_refs": [SECOND], "reason": "make", "rest_installed": True,
                                                         "note": "문짝이 휘었습니다", "photo_ids": [photo]})
        desk.post("admin", "2026-12-10T14:00", f"{url}/decide", {"route": "factory", "decided_reason": "make"})
        for minute, step in enumerate(made):
            desk.post("lead", f"2026-12-11T15:0{minute}", f"{url}/make", {"step": step})
    desk.post("admin", "2026-12-11T16:00", f"/api/orders/{desk.ids['시험손님재제작끝']}/remake/visit",
              {"date": "2026-12-18", "time": "오전", "workers": [completion.INSTALLER]})
    _set_lead(desk, "lead2", True)
    for name in ("시험손님시공중", "시험손님시공중둘"):
        desk.post("installer", "2026-12-15T10:00", f"/api/orders/{desk.ids[name]}/construction/start")


def _set_lead(desk: Factory, who: str, on: bool) -> None:
    from models import User

    desk.db.get(User, desk.users[who][0]).production_lead = on
    desk.db.commit()


def seed(ctx: Any) -> None:
    """계정을 채우고 생산 화면의 갈래마다 주문을 만든다."""
    finish_people(ctx)
    hand_token_on_redirect(ctx.flask_app)
    completion._use_temp_uploads()
    completion._match_postgres_indexes(ctx.db_session)
    desk = Factory(ctx)
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = False  # 심는 동안만
    os.environ.update(dict.fromkeys(SWITCHES, "1"))  # 끈 쪽을 볼 때도 자료는 같게 만든다
    # 저장 API 를 거치지 않고 바로 넣는 줄의 만든 때 · 고친 때도 늘 같게 한다.
    with completion._numbered_uuids(), time_machine.travel(datetime.fromisoformat("2026-12-08T10:00+09:00"), tick=False):
        for part in (seed_orders, seed_shapes, seed_marks, seed_steps, seed_changes, seed_materials, seed_pen, seed_packing,
                     seed_remakes):
            part(desk)
    os.environ.update({name: ENV[name] for name in SWITCHES})
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = True
    print("SEEDED production_floor " + " ".join(f"{name}={number}" for name, number in desk.ids.items()), flush=True)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
