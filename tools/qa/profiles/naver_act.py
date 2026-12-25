"""네이버 작업대에서 누르는 일에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 네이버 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.area_profiles import FIRST, ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import Step, click, go

#: 네이버 기능 스위치를 모두 끈 판.
OFF = tuple(f"FOMS_NAVER_{name}_ENABLED=0" for name in (
    "PARTIAL_CLAIM", "BULK_DISPATCH", "RETURN_REJECT", "CANCEL_APPROVE", "RETURN_APPROVE"))
#: 다른 탭으로 넘어갈 때 잠깐 도는 표시. 찍는 때에 따라 남아 있기도 해서 견주지 않는다.
SPINNER = (".spinner-border.spinner-border-sm.text-primary",)
CLOSE = click(".modal.show [data-bs-dismiss=modal]")
BULK = (click(".wb-pick"), click("#wb-bulk button[data-bs-toggle=modal]"))


def house(link_id: int) -> Step:
    """그 집을 연 작업대로 옮긴다."""
    return go(f"/admin/naver-ingest/triage?tab=work&link_id={link_id}")


def stage_steps(_get: object, size: str) -> list[Step]:
    """진짜 자료에는 준비물의 집이 없으므로 목록에서 고른 집의 창을 열고 닫는다. 보내는 단추는 누르지 않는다."""
    return [*BULK, CLOSE] if size == "phone" else [*BULK, CLOSE, click("#wb-bulk-clear"), click(".wb-row", 1), click(".wb-row", 3)]


PROFILE = AreaProfile(
    page="/admin/naver-ingest/triage",
    root=".naver-workbench",
    fixture="naver_ingest",
    tests="naver_act.txt",
    new_mark="dist/naver-act.js",
    api=(
        ApiRun("write", "naver_act_write.txt"),
        ApiRun("write-pg", "naver_act_write.txt", pg=True),
        ApiRun("assignee-pg", "naver_act_pg.txt", pg=True),
        ApiRun("off", "naver_act_off.txt", env=OFF)),
    screens=(
        ScreenRun("desk", "naver_act_screens_pc.txt", ("pc", "tablet"), without=SPINNER),
        ScreenRun("phone", "naver_act_screens_phone.txt", ("phone",), without=SPINNER)),
    behave=(
        BehaveRun("send", "naver_act", ("empty_boxes", "reject_words", "order_steps", "money_back", "answers")),
        BehaveRun("tidy", "naver_act", ("attach", "many_at_once", "lone_orders", "old_payments")),
        BehaveRun("phone", "naver_act", ("phone_steps", "phone_money"))),
    shots=(
        FIRST,
        Shot("create", "주문 만들기 창", (house(1), click("#wb-create"))),
        Shot("plan", "있던 주문에 붙이는 카드", (CLOSE, click(".wb-attach[data-relation=ADDON]"))),
        Shot("cancel", "취소 창", (house(7), click("#wb-cancel"))),
        Shot("reject", "반품 거부 창", (house(14), click("#wb-return-reject"))),
        Shot("dispatch", "발송 창", (house(97), click("#wb-dispatch"))),
        Shot("bulk", "한꺼번에 처리하는 창", (go("/admin/naver-ingest/triage"), *BULK))),
    phone_shots=(
        FIRST,
        Shot("confirm", "아래 막대로 연 창", (house(1), click("#wb-layer-primary"))),
        Shot("dispatch", "발송 창", (house(97), click("#wb-layer-primary"))),
        Shot("bulk", "한꺼번에 처리하는 창", (go("/admin/naver-ingest/triage"), *BULK))),
    presses=(
        house(1), click("#wb-create"), CLOSE, click("#wb-confirm"), CLOSE, click(".wb-attach[data-relation=ADDON]"),
        click(".wb-fork__pick[value=DISCARD]"), click(".wb-plan-close"), house(7), click("#wb-cancel"), click("#wb-modal-cancel .wb-scope-pick"),
        CLOSE, house(14), click("#wb-return-reject"), click(".wb-reject-fill"), CLOSE, house(19), click("#wb-return"), CLOSE),
    phone_presses=(
        house(1), click("#wb-layer-primary"), CLOSE, click(".wb-attach[data-relation=ADDON]"), click(".wb-plan-close"),
        house(97), click("#wb-layer-primary"), CLOSE),
    stage_steps=stage_steps)
