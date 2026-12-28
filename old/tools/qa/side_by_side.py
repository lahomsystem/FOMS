"""옛 화면과 새 화면을 장면마다 찍어 나란히 붙이고, 점 하나까지 같은지 센다. 준비물 자료만 쓴다.

    python -X utf8 tools/qa/side_by_side.py completion <그림 폴더> [--sizes pc,tablet,phone] [--as admin]

장면은 `tools/qa/profiles/<구역>.py` 의 `shots` 다. 서버 하나를 띄우고 구역 스위치만 바꿔 가며, 장면마다 보이는 만큼 한 장과
창을 길게 늘여 한 장을 찍어 견준다. 붙인 그림은 <그림 폴더>/나란히_<구역>_<크기>_<장면>.png 다.
색이 한두 단계만 다른 점은 브라우저가 둥근 모서리를 그릴 때 생기는 반올림이라, 다르다고 하지 않고 따로 센다.
종료 코드: 0 모두 같음 · 1 다른 장면이 있음 · 2 찍지 못함.
"""
from __future__ import annotations

import argparse
import os
import sys
from functools import reduce
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.qa.area_profiles import DAY, SIZES, AreaProfile, Shot, profile_of  # noqa: E402
from tools.qa.compare_server import CLOCK_ENV  # noqa: E402
from tools.qa.fixture_browser import AreaSwitch, open_context, signed_in, still_page  # noqa: E402
from tools.qa.fixtures import FixtureServer  # noqa: E402
from tools.qa.page_steps import perform  # noqa: E402

KOREAN = {"pc": "PC", "tablet": "태블릿", "phone": "휴대폰"}
#: 두 색의 차이가 이만큼까지면 눈에 띄지 않는다(0~255).
SAME_COLOR = 2
#: 길게 늘인 창의 높이. 화면 아래쪽까지 한 장에 담긴다.
LONG = 4200
GAP, TOP = 24, 64
FONT = "malgun.ttf" if os.name == "nt" else "/usr/share/fonts/truetype/nanum/NanumGothic.ttf"


def reach(page: Any, shot: Shot) -> bool:
    """장면까지 누른다. 없어도 되는 장면인데 누를 것이 없으면 False, 있어야 하는 장면이면 RuntimeError."""
    why = next(filter(None, (perform(page, step) for step in shot.steps)), "")
    if why and not shot.optional:
        raise RuntimeError(f"'{shot.title}' 장면까지 가지 못함: {why}")
    return not why


def picture(page: Any, near: Path, far: Path) -> None:
    """지금 화면을 보이는 만큼과 길게 늘인 것으로 찍고, 창을 되돌린다."""
    view = page.viewport_size
    page.mouse.move(2, 2)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(1500)
    page.evaluate("document.activeElement.blur()")
    page.screenshot(path=str(near), animations="disabled")
    page.set_viewport_size({**view, "height": LONG})
    page.wait_for_timeout(900)
    page.screenshot(path=str(far), animations="disabled")
    page.set_viewport_size(view)
    page.wait_for_timeout(500)


def shoot(context: Any, address: str, shots: tuple[Shot, ...], name: str, folder: Path) -> dict[Shot, tuple[Path, Path]]:
    """장면을 차례로 찍는다. {장면: (보이는 만큼, 길게)}"""
    page, out = still_page(context, DAY), {}
    for _ in range(2):  # 처음 열 때는 글꼴이 늦게 와서 칸의 높이가 몇 점 어긋난 채 찍힌다. 한 번 데우고 다시 연다
        page.goto(address, wait_until="load")
        page.wait_for_timeout(2500)
    for shot in shots:
        if reach(page, shot):
            out[shot] = (folder / f"{name}_{shot.key}.png", folder / f"{name}_{shot.key}_long.png")
            picture(page, *out[shot])
    return out


def shoot_all(area: str, profile: AreaProfile, who: str, sizes: list[str], folder: Path) -> dict[tuple[str, str], dict[Shot, tuple[Path, Path]]]:
    """옛 화면과 새 화면을 크기마다 찍는다. {(old | all, 크기): 찍은 것}"""
    from playwright.sync_api import sync_playwright

    out = {}
    with FixtureServer(profile.fixture, env={CLOCK_ENV: DAY}) as server, sync_playwright() as pw:
        switch = AreaSwitch(signed_in(server, "admin"), area, profile.page, profile.new_mark)
        for mode in ("old", "all"):
            switch.turn(mode)
            for size in sizes:
                context = open_context(pw, server, who, size)
                out[mode, size] = shoot(context, server.base_url + profile.page, profile.shots_for(size), f"{size}_{mode}", folder)
                context.browser.close()
    return out


def differ(left: Path, right: Path) -> tuple[str, int]:
    """(눈에 띄게 다른 까닭, 색이 한두 단계만 다른 점의 수). 눈에 띄게 다르면 뒤의 수는 세지 않는다."""
    old, new = (Image.open(path).convert("RGB") for path in (left, right))
    if old.size != new.size:
        return f"크기가 다름 {old.size} · {new.size}", 0
    most = reduce(ImageChops.lighter, ImageChops.difference(old, new).split())
    counts = most.histogram()
    clear = sum(counts[SAME_COLOR + 1:])
    if clear:
        return f"다른 점 {clear:,}개 {most.point(lambda level: 255 if level > SAME_COLOR else 0).getbbox()}", 0
    return "", sum(counts[1:])


def paste(left: Path, right: Path, title: str, out: Path) -> None:
    """두 그림을 나란히 붙이고 위에 이름을 적는다."""
    old, new = (Image.open(path).convert("RGB") for path in (left, right))
    sheet = Image.new("RGB", (old.width + new.width + GAP * 3, max(old.height, new.height) + TOP + GAP), "#dfe3ea")
    draw, font = ImageDraw.Draw(sheet), ImageFont.truetype(FONT, 26)
    for one, x, name in ((old, GAP, "지금 화면(옛 코드)"), (new, old.width + GAP * 2, "새 코드로 만든 화면")):
        draw.text((x, 16), f"{name} · {title}", fill="#1c2430", font=font)
        sheet.paste(one, (x, TOP))
    sheet.save(out)


def report(area: str, size: str, old: dict[Shot, tuple[Path, Path]], new: dict[Shot, tuple[Path, Path]], folder: Path) -> tuple[int, int]:
    """한 크기의 장면마다 결과를 찍고 그림을 붙인다. (다른 장면, 색이 한두 단계만 다른 점)"""
    bad = faint = 0
    for shot in dict.fromkeys([*old, *new]):
        title = f"{KOREAN[size]} · {shot.title}"
        if shot not in old or shot not in new:
            bad += 1
            print(f"다름 {title} {'새' if shot in old else '옛'} 화면에는 이 장면이 없음", flush=True)
            continue
        found = [differ(left, right) for left, right in zip(old[shot], new[shot])]
        why = " / ".join(filter(None, (one for one, _ in found)))
        bad += bool(why)
        faint += sum(count for _, count in found)
        paste(old[shot][0], new[shot][0], title, folder / f"나란히_{area}_{size}_{shot.key}.png")
        print(f"{'다름' if why else '같음'} {title} {why}".rstrip(), flush=True)
    return bad, faint


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("area", metavar="구역")
    ap.add_argument("folder", type=Path, metavar="그림 폴더")
    ap.add_argument("--sizes", default=",".join(SIZES))
    ap.add_argument("--as", dest="who", default="admin")
    args = ap.parse_args(argv)
    sizes = args.sizes.split(",")
    args.folder.mkdir(parents=True, exist_ok=True)
    try:
        shots = shoot_all(args.area, profile_of(args.area), args.who, sizes, args.folder)
    except (LookupError, RuntimeError) as err:
        print(err)
        return 2
    found = [report(args.area, size, shots["old", size], shots["all", size], args.folder) for size in sizes]
    bad, faint = map(sum, zip(*found))
    print(f"\n다른 장면 {bad} · 색이 한두 단계만 다른 점 {faint}")
    return int(bad > 0)


if __name__ == "__main__":
    raise SystemExit(main())
