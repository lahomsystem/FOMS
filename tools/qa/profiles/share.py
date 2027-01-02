"""공유 링크 구역에서 견줄 것. 보는 곳은 `area_profiles.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from dataclasses import dataclass

from tools.qa.area_profiles import ApiRun, AreaProfile, BehaveRun, ScreenRun, Shot
from tools.qa.page_steps import Step, click, go, narrow
from tools.qa.real_orders import plan

LOCAL = ("FOMS_QA_LOCAL_FILES=1",)  # 서버가 파일을 바로 내주는 저장소

SHOTS = (
    Shot("bundle", "합본", (go("/s/qa-bundle-1"),)),
    Shot("estimate", "계약서", (go("/s/qa-estimate-1"),)),
    Shot("estimate-2", "다른 주문의 계약서", (go("/s/qa-estimate-2"),)),
    Shot("drawing", "도면", (go("/s/qa-drawing-1"),)),
    Shot("photo", "도면 큰 사진", (click(".foms-share-view img"),), optional=True),
    Shot("snapshot", "직원이 보는 고객이 본 화면", (go("/api/share/history/1/page"),)))
PRESSES = (go("/s/qa-bundle-1"), click("[data-share-print]"), narrow(-240), narrow(240))
#: 직원이 주문 화면에서 링크 창을 여는 길. 고객 화면 장면이 여는 링크는 열람 횟수가 늘므로 다른 주문을 쓴다.
ORDER = go("/edit/4?open=erp-order")
PC_OPEN = (click("#erp-alimtalk-menu .dropdown-toggle"), click("#erp-share-open-btn"))
PHONE_OPEN = (click("#erp-alimtalk-picker-btn"), click("#erp-share-open-btn-sheet"))


def _send_shots(opening: tuple[Step, ...]) -> tuple[Shot, ...]:
    """링크 창 장면 셋. 옛것과 새것이 자료를 함께 쓰므로 링크를 만드는 장면은 `behave/share.py` 가 본다.

    주문 화면은 처음 열 때 글꼴이 늦게 와 칸이 몇 점 밀리므로 두 번 연다.
    """
    return (
        Shot("send", "링크 창", (ORDER, ORDER, *opening)),
        Shot("kind", "보낼 것 고르기", (click('label[for="erp-share-kind-estimate"]'),)),
        Shot("seen", "고객이 본 기록", (click("[data-share-history]"),)))


@dataclass(frozen=True)
class _ShareProfile(AreaProfile):
    """태블릿에서는 링크 창을 찍지 않는다. 길게 찍느라 창이 세로가 되면 주문 화면이 스스로 다시 열려 창이 닫힌다."""

    def shots_for(self, size: str) -> tuple[Shot, ...]:
        return SHOTS if size == "tablet" else super().shots_for(size)


PROFILE = _ShareProfile(
    page="/edit/4",  # 열어 둔 채 스위치를 바꿔 볼 만한 화면은 직원의 주문 화면이다. 고객 화면은 장면에서 연다
    root=".foms-share-view, #erpShareModal",
    new_mark="dist/share-send.js",
    fixture="files_share",
    tests="share.txt",
    api=(
        ApiRun("read", "share_read.txt"),
        ApiRun("read-pg", "share_read.txt", pg=True),
        ApiRun("write", "share_write.txt"),
        ApiRun("write-pg", "share_write.txt", pg=True),
        ApiRun("people", "share_people.txt"),
        ApiRun("local", "share_local.txt", env=LOCAL)),
    screens=(ScreenRun("all", "share_screens.txt"),),
    behave=(BehaveRun("all", "share"),),
    shots=(*SHOTS, *_send_shots(PC_OPEN)),
    phone_shots=(*SHOTS, *_send_shots(PHONE_OPEN)),
    presses=(*PC_OPEN, *PRESSES),
    phone_presses=(*PHONE_OPEN, *PRESSES),
    stage_addresses=plan(
        "/api/share/list/{order}", "/api/share/history/{order}", "/api/share/history/{order}/page"))
