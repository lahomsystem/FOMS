"""구역 화면을 떠난 뒤와 다른 탭에서 들어온 뒤를 견줄 장면을 만들고, 화면 안에서 셸로 다른 탭에 간다.

셸은 화면을 갈아 끼울 때 앞 화면의 `<head>` 를 그대로 둔다. 새 화면이 `<head>` 에 실은 CSS 는 떠난 뒤에도 남아서
다음 탭의 모양을 바꾼다. 거꾸로 다른 탭이 실은 CSS 는 구역 화면에 들어온 뒤에도 남아, 새 CSS 의 선택자가 옛것보다
약하면 거기에 진다. 구역 화면만 바로 열어 보면 둘 다 보이지 않아, 나간 뒤와 들어온 뒤를 따로 본다. 창이나 펼친 상세처럼
눌러야 나오는 것은 들어온 모습에 없으므로, 다른 탭을 모두 거쳐 들어온 뒤에 눌러 한 번 더 본다.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from foms.services.common.erp_navigation_contract import ERP_FRAGMENT_READY_PATHS  # noqa: E402

#: 주소 목록에서 셸로 가라는 말. 뒤에 주소를 붙인다.
GO = "가기:"
#: 켜면 준비물이 일부러 깨뜨린 기록을 온전하게 심는다. 그 기록 하나로 다른 탭이 오류 화면이 되면 모양을 볼 수 없다.
WHOLE_RECORDS_ENV = "FOMS_FIXTURE_WHOLE_RECORDS"
#: 셸이 화면을 갈아 끼우거나 새 문서가 다 뜨기를 기다리는 시간.
ARRIVE_LIMIT_MS = 90_000

PRESS_LINK = """path => {
  const plain = url => new URL(url, location.href).pathname.replace(/\\/+$/, "");
  window.fomsLeaving = {swapped: false};
  document.addEventListener("foms:erp-shell-fragment-swapped", event => {
    if (window.fomsLeaving && plain(event.detail.url) === plain(path)) window.fomsLeaving.swapped = true;
  });
  const link = document.createElement("a");
  link.href = path;
  document.body.append(link);
  link.click();
  link.remove();
}"""

# 새 문서에는 앞 문서의 window 에 적어 둔 것이 없다
ARRIVED = """() => window.fomsLeaving ? window.fomsLeaving.swapped && "셸" : document.readyState === "complete" && "새 문서" """


def _plain(path: str) -> str:
    return path.split("?", 1)[0].rstrip("/")


def leaving_scenes(page: str) -> list[str]:
    """구역 화면을 떠난 뒤를 볼 장면들. 셸로 갈아 끼우지 않는 화면이면 빈 목록.

    앞의 것은 구역 화면을 주소로 연 뒤 다른 탭마다 가 보고, 뒤의 둘은 다른 탭에서 셸로 들어왔다가 또 다른 탭으로 나간다.
    """
    others = [path for path in ERP_FRAGMENT_READY_PATHS if _plain(path) != _plain(page)]
    if len(others) == len(ERP_FRAGMENT_READY_PATHS):
        return []
    first, second = others[:2]
    return [*(f"{page} >> {GO}{other}" for other in others),
            *(f"{start} >> {GO}{page} >> {GO}{end}" for start, end in ((first, second), (second, first)))]


def entering_scenes(page: str) -> list[str]:
    """다른 탭에서 셸로 구역 화면에 들어온 모습을 볼 장면들. 셸로 갈아 끼우지 않는 화면이면 빈 목록.

    앞의 것은 다른 탭을 주소로 연 뒤 들어오고, 뒤의 것은 구역 화면에서 나갔다가 돌아온다. 돌아올 때는 다른 탭의 CSS 가
    구역 화면의 CSS 보다 뒤에 실려 있어, 세기가 같은 규칙끼리는 이기는 쪽이 바뀐다.
    """
    others = [path for path in ERP_FRAGMENT_READY_PATHS if _plain(path) != _plain(page)]
    if len(others) == len(ERP_FRAGMENT_READY_PATHS):
        return []
    return [*(f"{other} >> {GO}{page}" for other in others), *(f"{page} >> {GO}{other} >> {GO}{page}" for other in others)]


def through_scenes(listed: list[str]) -> list[str]:
    """다른 탭을 모두 거쳐 구역 화면에 들어온 뒤 누르는 장면들. ``listed`` 는 구역의 장면 목록이다.

    눌러야 나오는 줄만 고른다. 탭마다 따로 거치면 너무 오래 걸려서, 다른 탭을 모두 지나온 뒤 한 번씩 누른다.
    사람을 골라 적은 줄은 뺀다. 그 사람에게는 열리지 않는 탭이 있다. 스스로 다른 탭에 가는 줄도 뺀다.
    """
    out = []
    for line in listed:
        page, _, presses = line.partition(" >> ")
        others = [path for path in ERP_FRAGMENT_READY_PATHS if _plain(path) != _plain(page)]
        if presses and GO not in presses and len(others) < len(ERP_FRAGMENT_READY_PATHS):
            out.append(" >> ".join([others[0], *(f"{GO}{other}" for other in others[1:]), f"{GO}{page}", presses]))
    return out


def go_by_shell(page: Any, path: str) -> tuple[str, bool]:
    """화면 안에 링크를 만들어 눌러 그 주소로 간다. (못 간 까닭, 새 문서로 열렸는가)를 돌려준다. 갔으면 까닭은 빈 글."""
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

    codes: list[int] = []
    page.on("response", lambda answer: codes.append(answer.status) if answer.request.is_navigation_request() else None)
    page.evaluate(PRESS_LINK, path)
    try:
        how = page.wait_for_function(ARRIVED, timeout=ARRIVE_LIMIT_MS).json_value()
    except PlaywrightTimeoutError:
        return f"{GO}{path} 가지 않음", False
    if how == "셸":
        return "", False
    # 오류 화면끼리는 늘 똑같다. 본 것으로 치면 보지 못한 탭이 '같음'으로 나온다
    arrived = _plain(urlsplit(page.url).path)
    if codes[-1:] != [200] or arrived != _plain(path):
        return f"{GO}{path} 열리지 않음({codes[-1] if codes else '답 없음'} {arrived})", True
    return "", True
