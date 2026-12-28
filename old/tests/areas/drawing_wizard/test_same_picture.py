"""그림 여백 자르기와 빈 시트 가려내기가 옛 코드와 같은지 견준다."""

from __future__ import annotations

import io
from typing import Any

import pytest
from PIL import Image

from foms.api.drawing import wizard as old
from foms.services import image_margin_trim as old_trim
from tests.areas.drawing_wizard import world
from tests.areas.drawing_wizard.test_same_assets import _picture

from foms.areas.drawing_wizard.routes import assets as new  # isort: skip
from foms.areas.drawing_wizard.service import blank_sheet as new_blank  # isort: skip
from foms.areas.drawing_wizard.service import image_margin_trim as new_trim  # isort: skip
from foms.services.orders import drawing_blank_sheet as old_blank  # isort: skip


@pytest.mark.parametrize("off", [-1, 0, 1])
@pytest.mark.parametrize("kind", ["투명도", "모서리"])
def test_margin_at_the_limit(kind: str, off: int) -> None:
    """어디까지를 투명하다 · 같은 색이라고 볼지는 경계에서도 같다."""
    image = Image.new("RGBA", (120, 80), (255, 255, 255, 0 if kind == "투명도" else 255))
    if kind == "투명도":
        image.paste((9, 9, 9, new_trim.ALPHA_TOLERANCE + off), (10, 10, 100, 70))
    else:
        image.putpixel((0, 0), (255 - new_trim.CORNER_TOLERANCE - off, 255, 255, 255))
    image.paste((9, 9, 9, 255), (20, 20, 80, 60))
    out = io.BytesIO()
    image.save(out, format="PNG")
    was, now = (one.trim_uniform_margins(out.getvalue(), ext=".png") for one in (old_trim, new_trim))
    size = {("투명도", 1): (90, 60), ("모서리", 1): None}.get((kind, off), (60, 40))
    assert (now and (now.width, now.height)) == size
    assert (was and (was.data, was.width, was.height)) == (now and (now.data, now.width, now.height))


@pytest.mark.parametrize("save", [{}, {"transparency": 0}])
def test_margin_of_indexed_colors(save: dict[str, Any]) -> None:
    """색 번호로 적은 PNG 도 자른다. 투명한 색을 정해 두었는지와 상관없다."""
    image = Image.new("P", (120, 80), 0)
    image.putpalette([255, 255, 255, 9, 9, 9])
    image.paste(1, (20, 20, 80, 60))
    out = io.BytesIO()
    image.save(out, format="PNG", **save)
    was, now = (one.trim_uniform_margins(out.getvalue(), ext=".png") for one in (old_trim, new_trim))
    assert (now.width, now.height) == (60, 40) and was.data == now.data


# ---- 여백 자르기 · 빈 시트 -------------------------------------------------------------------------

CLEAR = (0, 0, 0, 0)
PICTURES = {
    "여백": (_picture(), ".png", True), "확장자 대문자": (_picture(), ".PNG", True), "확장자 없음": (_picture(), None, False),
    "움직이는 그림": (_picture(), ".gif", False), "빈 내용": (b"", ".png", False), "깨진 그림": (b"xx", ".png", False),
    "JPEG": (_picture(kind="JPEG", quality=95), ".jpg", True), "WEBP": (_picture(kind="WEBP", lossless=True), ".webp", True),
    "해상도": (_picture(dpi=(300, 300)), ".png", True), "흑백": (_picture(mode="L", ground=255), ".png", True),
    "모두 바탕": (_picture(block=None), ".png", False), "여백 없음": (_picture(block=(0, 0, 120, 80)), ".png", False),
    "투명 여백": (_picture(mode="RGBA", ground=CLEAR), ".png", True), "모두 투명": (_picture(mode="RGBA", ground=CLEAR, block=None), ".png", False),
    "투명 없음": (_picture(mode="RGBA", ground=(255, 255, 255, 255)), ".png", True),
    "모서리 하나 다름": (_picture(block=(0, 0, 60, 40)), ".png", False),
    "좁음 31": (_picture(block=(20, 20, 51, 60)), ".png", False), "좁음 32": (_picture(block=(20, 20, 52, 60)), ".png", True),
    "낮음 31": (_picture(block=(20, 20, 80, 51)), ".png", False), "낮음 32": (_picture(block=(20, 20, 80, 52)), ".png", True),
    "거의 꽉 참": (_picture((200, 100), (0, 0, 200, 98)), ".png", False), "조금 남음": (_picture((200, 100), (1, 0, 199, 98)), ".png", True),
    "한 점": (_picture((1, 1), None), ".png", False),
}


@pytest.mark.parametrize("name", PICTURES)
def test_trim(caplog: pytest.LogCaptureFixture, name: str) -> None:
    data, ext, cut = PICTURES[name]
    seen = []
    for code in (old_trim, new_trim):
        caplog.clear()
        found = code.trim_uniform_margins(data, ext=ext)
        seen.append((found and found._asdict(), [(r.levelname, r.getMessage(), bool(r.exc_info)) for r in caplog.records]))
    assert seen[1] == seen[0]
    assert cut is None or (seen[0][0] is not None) is cut


@pytest.mark.parametrize("share", [0.5, 0.25, 0.2500001])
def test_trim_edge_of_share(monkeypatch: pytest.MonkeyPatch, share: float) -> None:
    """남는 넓이가 정해 둔 비율과 꼭 같으면 자르지 않는다."""
    for code in (old_trim, new_trim):
        monkeypatch.setattr(code, "MAX_KEEP_RATIO", share)
    found = [code.trim_uniform_margins(_picture(), ext=".png") for code in (old_trim, new_trim)]
    assert found[0] == found[1] and (found[0] is None) is (share == 0.25)


def test_trim_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("MAX_TRIM_PIXELS", "MIN_SIDE", "MAX_KEEP_RATIO", "CORNER_TOLERANCE", "BACKGROUND_TOLERANCE", "ALPHA_TOLERANCE",
                 "TRIMMABLE_EXTENSIONS", "_FORMAT_BY_EXT"):
        assert getattr(new_trim, name) == getattr(old_trim, name)
    for limit, cut in ((120 * 80, True), (120 * 80 - 1, False)):
        for code in (old_trim, new_trim):
            monkeypatch.setattr(code, "MAX_TRIM_PIXELS", limit)
            assert (code.trim_uniform_margins(_picture(), ext=".png") is not None) is cut


def _text(words: Any, **more: Any) -> dict[str, Any]:
    return {"type": "text", "text": words, **more}


@pytest.mark.parametrize("sheet", [None, [], "글", {}, {"objects": None}, {"objects": "글"}, {"objects": []}, {"objects": [None]},
                                   {"objects": [_text("[SR]")]}, {"objects": [_text(" [EP]\ufeff\u3000")]}, {"objects": [_text("[SR] 1")]},
                                   {"objects": [_text(None)]}, {"objects": [_text("[SR]"), {"type": "rect"}]}, {"objects": [{"type": "rect"}]}])
def test_blank_sheet(sheet: Any) -> None:
    found = [world.tried(lambda code=code: code.is_blank_sheet(sheet)) for code in (old_blank, new_blank)]
    assert found[0] == found[1]
    sd = {"drawing_wizard": {"sheets": [None, {"id": "s-2", "objects": [{"type": "line"}]}, {"id": "s-1", **sheet}]}} \
        if isinstance(sheet, dict) else {"drawing_wizard": sheet}
    for ids in (["s-1", "s-2", "없음"], ["s-2"], []):
        both = [world.tried(lambda code=code, ids=ids: sorted(code.blank_sheet_ids(sd, ids))) for code in (old_blank, new_blank)]
        assert both[0] == both[1]


def test_words_are_kept() -> None:
    for name in ("PRESET_TEXTS", "_EDGE_CHARS", "NO_SHEET_TO_SEND_MESSAGE"):
        assert getattr(new_blank, name) == getattr(old_blank, name)
    for name in ("DRAWING_WIZARD_SHEET_PNG_POLICY_ID", "_MAX_ASSET_BYTES", "_ALLOWED_ASSET_EXTENSIONS", "_ASSET_RAW_MIMETYPES"):
        assert getattr(new, name) == getattr(old, name)
