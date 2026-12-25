"""새 생산 화면이 싣는 묶음 하나가 옛 파일 무엇무엇을 대신하는지. 두 화면이 같은 것을 같은 차례로 싣는지 견줄 때 쓴다."""
from __future__ import annotations

import re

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
    "defect-report": ("defect-report",),
}
#: 부르는 쪽이 누를 때 찾으므로 언제 실려도 되는 스크립트.
_ANY_TIME = {"js/common/inspect-photo-viewer.js"}
_CSS = "css/contexts/production/"
_STYLES = {
    "home": ("home",), "board": ("parts",), "pc": ("pc",), "sheet": ("sheet",), "defects": ("defects",),
    "defect-report": ("defect-report",), "my-steps": ("my-steps",), "alarm": ("floor-alarm",),
}
_TAG = re.compile(r"<script\b[^>]*\bsrc=\"[^\"]*\"[^>]*></script>|<link\b[^>]*\brel=\"stylesheet\"[^>]*>")
_ADDRESS = re.compile(r'(?:src|href)="(?:/static/)?([^"?]*)')
_NEW = re.compile(r"dist/production-floor-([a-z-]+)\.(js|css)")


def _old_names(address: str) -> list[str]:
    if not (new := _NEW.fullmatch(address)):
        return [address]
    name, kind = new.groups()
    if kind == "js":
        return [f"{_JS}{old}.js" for old in _SCRIPTS[name]]
    return [f"{_CSS}{old}.css" for old in _STYLES[name]]


def split_assets(html: str) -> tuple[list[str], list[str], set[str]]:
    """화면을 (보이는 줄, 옛 이름으로 바꾼 스크립트의 차례, 차례를 안 보는 파일)로 나눈다.

    한 파일을 두 번 적은 것은 처음 것만 센다. 브라우저도 한 번만 돌리도록 짜여 있다.
    """
    found = [name for tag in _TAG.findall(html) for name in _old_names(_ADDRESS.search(tag)[1])]
    scripts = list(dict.fromkeys(name for name in found if name.endswith(".js") and name not in _ANY_TIME))
    lines = [line for raw in _TAG.sub("", html).splitlines() if (line := raw.strip())]
    return lines, scripts, set(found) - set(scripts)
