"""지금 생산 화면 도면의 가벼운 그림을 미리 만드는 도구 — 없는 것만 만들고, 기본은 세기만 한다."""

from __future__ import annotations

import io

from PIL import Image

from tools.ops import fill_part_pictures as tool


class _Storage:
    def __init__(self, files):
        self.files = dict(files)

    def object_exists(self, key):
        return key in self.files

    def read_file_bytes(self, key):
        return self.files.get(key)

    def put_private_bytes(self, key, data, content_type):
        self.files[key] = data
        return True


def _png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (2400, 1200), "white").save(out, "PNG")
    return out.getvalue()


def test_counts_first_then_makes_only_what_is_missing():
    storage = _Storage({"o/a.png": _png(), "o/n.png": _png(), "o/pthumb720_a.png.jpg": b"old"})
    before = set(storage.files)
    assert tool.fill(["o/a.png"], ["o/n.png"], storage, apply=False) == {"exists": 1, "missing": 2}
    assert set(storage.files) == before
    assert tool.fill(["o/a.png"], ["o/n.png"], storage, apply=True) == {"exists": 1, "stored": 2}
    assert set(storage.files) - before == {"o/pview1920_a.png.webp", "o/pview1920_n.png.webp"}
    assert storage.files["o/pthumb720_a.png.jpg"] == b"old"
    assert tool.fill(["o/a.png"], ["o/n.png"], storage, apply=True) == {"exists": 3}


def test_missing_original_is_counted_and_does_not_stop_the_rest():
    storage = _Storage({"o/b.png": _png()})
    assert tool.fill(["o/gone.png", "o/b.png"], [], storage, apply=True) == {"missing_source": 2, "stored": 2}
