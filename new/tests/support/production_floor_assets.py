"""새 생산 화면이 싣는 묶음 하나가 옛 파일 무엇무엇을 대신하는지. 두 화면이 같은 것을 같은 차례로 싣는지 견줄 때 쓴다."""
from __future__ import annotations

import re

from tests.support.asset_urls import hashed_asset_ref

_JS = "js/production/foms-production-"
#: 새 묶음 → 옛 스크립트(옛 화면이 싣던 차례).
_SCRIPTS = {
    "days": ("home-days",), "steps": ("home-steppane", "home-steps"), "lang": ("lang",),
    "home": ("lang", "stylus-tap", "home", "row-return"),
    "board": ("parts-viewer", "parts-zoom", "parts-swipe", "parts-claim", "parts-modal", "parts-cancel", "parts-crew", "parts-give",
              "parts-finish", "inspect-upload", "inspect-photos", "parts-near", "parts", "parts-sync", "parts-live", "parts-fresh"),
    "flow": ("flow",), "request-image": ("rq-image",), "step-confirm": ("sheet-parts",), "pc-sheet": ("sheet-parts", "pc-sheet"),
    "pc-sheet-edit": ("sheet-parts", "pc-sheet", "pc-sheet-write"), "defects": ("defects",), "edit": ("edit",), "as-done": ("as-done",),
    "sheet": ("sheet-parts", "sheet-page", "row-return", "lang", "stylus-tap", "sheet-swipe"), "sheet-page": ("sheet-page",),
    "sheet-rework": ("sheet-rework",), "sheet-factory": ("sheet-factory",), "sheet-date": ("sheet-date",),
    "defect-report": ("defect-report",), "request": ("drawing-request",), "pen-owners": ("pen-owners",),
    "pen": ("pen-live", "pen-erase", "pen-white", "pen-ink", "pen-touch", "pen-mag", "pen-mag-fwd", "pen"),
    "pen-native": ("pen-native", "pen-rec"),
}
#: 첫 화면에 함께 실리는 다른 구역의 묶음.
_NEIGHBORS = {
    "dist/production-materials-sheet.js": ("materials-view", "materials-picker", "materials"),
    "dist/production-materials-sheet.css": ("materials",),
    "dist/remake-factory.js": ("remake",), "dist/remake-factory.css": ("remake",),
}
#: 부르는 쪽이 누를 때 찾으므로 언제 실려도 되는 스크립트.
_ANY_TIME = {"js/common/inspect-photo-viewer.js"}
_CSS = "css/contexts/production/"
_STYLES = {
    "home": ("home",), "board": ("parts",), "pc": ("pc",), "sheet": ("sheet",), "defects": ("defects",),
    "defect-report": ("defect-report",), "my-steps": ("my-steps",), "pen": ("pen-record",), "alarm": ("floor-alarm",),
}
_TAG = re.compile(r"<script\b[^>]*\bsrc=\"[^\"]*\"[^>]*></script>|<link\b[^>]*\brel=\"stylesheet\"[^>]*>")
_ADDRESS = re.compile(r'(?:src|href)="(?:/static/)?([^"?]*)')
_NEW = re.compile(r"dist/production-floor-([a-z-]+)\.(js|css)")


#: [내 기록 쓰기] 단추가 들고 있는 펜 묶음의 주소. 처음 누를 때 받는다.
_PEN_ADDRESS = re.compile(r'data-pp-pen-(?:js|native)="/static/dist/production-floor-(pen(?:-native)?)\.js[^"]*"')


def _old_pen_addresses(match: re.Match[str]) -> str:
    """단추 하나에 묶음마다 적힌 주소를 옛 파일마다의 주소로 펼친다."""
    olds = _SCRIPTS[match[1]]
    return " ".join(f'data-pp-{old if old != "pen" else "pen-js"}="/static/{hashed_asset_ref(f"{_JS}{old}.js")}"' for old in olds)


def _old_names(address: str) -> list[str]:
    if address in _NEIGHBORS:
        olds, kind = _NEIGHBORS[address], address.rpartition(".")[2]
    elif new := _NEW.fullmatch(address):
        name, kind = new.groups()
        olds = (_SCRIPTS if kind == "js" else _STYLES)[name]
    else:
        return [address]
    return [f"{_JS}{old}.js" if kind == "js" else f"{_CSS}{old}.css" for old in olds]


def split_assets(html: str) -> tuple[list[str], list[str], set[str]]:
    """화면을 (보이는 줄, 옛 이름으로 바꾼 스크립트의 차례, 차례를 안 보는 파일)로 나눈다.

    한 파일을 두 번 적은 것은 처음 것만 센다. 브라우저도 한 번만 돌리도록 짜여 있다. 스타일은 머리에 실었는지도 적는다.
    셸이 화면을 갈면 본문의 것은 사라지고 머리의 것은 남기 때문이다.
    """
    head_end = html.find("</head>")
    found = [(name, tag.start() < head_end) for tag in _TAG.finditer(html) for name in _old_names(_ADDRESS.search(tag[0])[1])]
    scripts = list(dict.fromkeys(name for name, _ in found if name.endswith(".js") and name not in _ANY_TIME))
    lines = [line for raw in _TAG.sub("", html).splitlines() if (line := raw.strip())]
    others = {f"머리 {name}" if in_head and name.endswith(".css") else name for name, in_head in found}
    return lines, scripts, others - set(scripts)


def with_old_tags(html: str) -> str:
    """새 묶음을 싣는 줄을 그 묶음이 대신하는 옛 파일들의 줄로 펼친다. 옛 화면은 그대로 돌려준다.

    무엇을 어디에 싣는지 옛 파일 이름으로 보는 시험이 두 화면을 같은 말로 볼 때 쓴다. 묶음 둘에 함께 든 파일은
    화면에서 한 번만 도니 처음 것만 적는다.
    """
    seen: set[str] = set()

    def spread(match: re.Match[str]) -> str:
        tag = match[0]
        address = _ADDRESS.search(tag)[1]
        olds = _old_names(address)
        if olds == [address]:
            return tag
        fresh = [old for old in olds if old not in seen]
        seen.update(fresh)
        return "\n".join(re.sub(r'(src|href)="[^"]*"', rf'\1="/static/{hashed_asset_ref(old)}"', tag) for old in fresh)

    return _PEN_ADDRESS.sub(_old_pen_addresses, _TAG.sub(spread, html))
