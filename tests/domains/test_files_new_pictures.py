"""그림 바꾸기: 아이폰 사진(HEIC)과 작은 그림을 옛 함수와 새 함수로 만들어 바이트까지 견준다."""

from __future__ import annotations

import io

import pytest
from PIL import Image
from werkzeug.datastructures import FileStorage

import foms.areas.files.service.heic as new_heic
import foms.areas.files.service.list_thumb as new_list
import foms.areas.files.service.part_thumb as new_part
import foms.areas.files.service.part_view as new_view
import foms.services.files.heic_convert as old_heic
import foms.services.files.list_thumb as old_list
import foms.services.files.part_thumb as old_part
import foms.services.files.part_view as old_view

pillow_heif = pytest.importorskip("pillow_heif")

HEIC = [old_heic, new_heic]


def _drawn(mode="RGB", size=(2400, 1200)):
    """왼쪽 위에만 색이 있는 그림. 돌리거나 줄이면 티가 난다."""
    image = Image.new(mode, size, (0, 0, 0, 0) if mode == "RGBA" else (240, 240, 240))
    image.paste((200, 30, 30, 255)[:len(image.getbands())], (0, 0, size[0] // 3, size[1] // 4))
    return image


def _heic(size=(2400, 1200)):
    kept = io.BytesIO()
    pillow_heif.from_pillow(_drawn(size=size)).save(kept, quality=60)
    return kept.getvalue()


def _bytes(image, fmt, **more):
    kept = io.BytesIO()
    image.save(kept, fmt, **more)
    return kept.getvalue()


@pytest.fixture(scope="module")
def phone_photo():
    return _heic()


def test_phone_photo_becomes_the_same_jpeg(phone_photo):
    made = new_heic.heic_to_jpeg(phone_photo)
    assert made == old_heic.heic_to_jpeg(phone_photo)
    assert Image.open(io.BytesIO(made)).size == (1920, 960)


@pytest.mark.parametrize("work", ["jpeg_if_heic", "jpeg_if_heic_inside"])
@pytest.mark.parametrize("name", ["a.heic", "A.HEIF", "photo.jpg", "a.b.heic", "heic", "", None])
@pytest.mark.parametrize("inside", ["photo", "broken", "empty", "png"])
def test_uploaded_file_is_handled_the_same_way(app, phone_photo, work, name, inside):
    data = {"photo": phone_photo, "broken": phone_photo[:300], "empty": b"",
            "png": _bytes(_drawn(size=(20, 10)), "PNG")}[inside]
    seen = []
    with app.app_context():
        for module in HEIC:
            given = FileStorage(stream=io.BytesIO(data), filename=name)
            if work.endswith("inside"):
                given.stream.seek(5)  # 앞에서 조금 읽은 파일도 처음부터 다시 본다
            kept, message = getattr(module, work)(given)
            seen.append((kept is given, kept.filename, kept.content_type, message, kept.stream.tell(), kept.read()))
    assert seen[0] == seen[1]
    if inside == "photo" and work.endswith("inside"):
        same, _name, kind, message, at, made = seen[1]
        assert (same, kind, message, at) == (False, "image/jpeg", None, 0)
        assert Image.open(io.BytesIO(made)).size == (1920, 960)
    if inside == "png" and work.endswith("inside"):
        assert seen[1][0] and seen[1][4] == 0


def test_too_many_pixels_is_refused_with_the_same_words(monkeypatch, phone_photo):
    for module in HEIC:
        monkeypatch.setattr(module, "MAX_PIXELS", 2400 * 1200 - 1)
        with pytest.raises(ValueError, match="사진이 너무 큽니다"):
            module.heic_to_jpeg(phone_photo)
        monkeypatch.setattr(module, "MAX_PIXELS", 2400 * 1200)
        assert module.heic_to_jpeg(phone_photo)


def _pictures():
    turned = Image.Exif()
    turned[0x0112] = 6
    noisy = Image.effect_noise((1500, 900), 60).convert("RGB")
    return {
        "png": _bytes(noisy, "PNG"),
        "jpeg": _bytes(noisy.resize((3000, 2800)), "JPEG", quality=95),  # 줄여 읽을 만큼 큰 사진
        "turned": _bytes(_drawn(), "JPEG", exif=turned),
        "clear": _bytes(_drawn("RGBA"), "PNG"),
        "small": _bytes(_drawn(size=(30, 20)), "PNG"),
    }


@pytest.mark.parametrize("name, picture", _pictures().items(), ids=lambda value: value if isinstance(value, str) else "")
@pytest.mark.parametrize("edge", [320, 640])
def test_small_picture_is_the_same(name, picture, edge):
    made = new_list.render_white_jpeg_thumb(picture, edge)
    assert made == old_list.render_white_jpeg_thumb(picture, edge)
    assert new_part.render_part_thumb(picture) == old_part.render_part_thumb(picture)
    assert new_view.render_part_view(picture) == old_view.render_part_view(picture)
    opened = Image.open(io.BytesIO(made))
    assert max(opened.size) == (30 if name == "small" else edge)
    if name == "turned":
        assert opened.size[0] < opened.size[1]
    if name == "clear":
        assert min(opened.getpixel((opened.size[0] - 2, opened.size[1] - 2))) > 250


@pytest.mark.parametrize("key", ["orders/1/a.png", " orders/1/a.png ", "pthumb720_a.png.jpg", "orders/1/a.jpg", "", " ", None])
def test_part_picture_source_and_place(key):
    assert new_part.is_part_thumb_source(key) == old_part.is_part_thumb_source(key)
    if key:
        assert new_part.part_thumb_key(key) == old_part.part_thumb_key(key)
        assert new_part.part_thumb_job_id(key) == old_part.part_thumb_job_id(key)
        assert new_view.part_view_key(key) == old_view.part_view_key(key)
        assert new_view.part_view_job_id(key) == old_view.part_view_job_id(key)
