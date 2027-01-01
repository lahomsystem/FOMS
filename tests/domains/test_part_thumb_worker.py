"""생산 카드 720 작은 그림 — 워커 본체 · 예약 · 도면 전달 때 미리 예약(설계서 2026-12-19-image-work-off-web §8)."""

from __future__ import annotations

import io

import pytest
from PIL import Image

from foms.services.files import part_thumb as svc
from foms.services.files import part_thumb_schedule as sched
from foms.services.files import part_view as view


def pause_target(schedule):
    """대기열 넣기를 언제까지 쉬는지 적어 두는 (자리, 이름)."""
    return schedule, "_enqueue_backoff_until"


class _Storage:
    def __init__(self, files=None):
        self.files = dict(files or {})
        self.puts: dict[str, bytes] = {}

    def object_exists(self, key):
        return key in self.puts or key in self.files

    def read_file_bytes(self, key):
        return self.puts.get(key) or self.files.get(key)

    def put_private_bytes(self, key, data, content_type):
        assert content_type == ("image/webp" if key.endswith(".webp") else "image/jpeg")
        self.puts[key] = data
        return True


def _png(size=(2000, 1000), color=(0, 0, 0, 0)) -> bytes:
    out = io.BytesIO()
    Image.new("RGBA", size, color).save(out, "PNG")
    return out.getvalue()


def test_task_stores_white_720_jpeg_once():
    storage = _Storage({"o/a.png": _png()})
    assert svc.create_part_thumb("o/a.png", storage) == svc.RESULT_STORED
    data = storage.puts["o/pthumb720_a.png.jpg"]
    with Image.open(io.BytesIO(data)) as img:
        assert img.format == "JPEG" and img.size == (720, 360)
        assert all(v >= 250 for v in img.convert("RGB").getpixel((0, 0)))  # 투명 칸 = 흰색
    assert svc.create_part_thumb("o/a.png", storage) == svc.RESULT_EXISTS  # 두 번째는 건너뜀
    assert list(storage.puts) == ["o/pthumb720_a.png.jpg"]


def test_big_task_stores_white_1920_webp_once_and_never_enlarges():
    """크게 보기 그림(2027-01-01 '가로 1,920') — 원본은 손대지 않고 원본 옆에 한 번만 만든다."""
    source = _png((3508, 2480))
    storage = _Storage({"o/a.png": source, "o/small.png": _png((800, 500))})
    assert view.create_part_view("o/a.png", storage) == svc.RESULT_STORED
    with Image.open(io.BytesIO(storage.puts["o/pview1920_a.png.webp"])) as img:
        assert img.format == "WEBP" and img.size == (1920, 1357)
        assert all(v >= 250 for v in img.convert("RGB").getpixel((0, 0)))  # 투명 칸 = 흰색
    assert view.create_part_view("o/a.png", storage) == svc.RESULT_EXISTS
    assert view.create_part_view("o/small.png", storage) == svc.RESULT_STORED
    assert Image.open(io.BytesIO(storage.puts["o/pview1920_small.png.webp"])).size == (800, 500)
    assert storage.files["o/a.png"] == source and len(storage.puts) == 2


def test_big_picture_follows_the_phone_turn_and_skips_what_it_cannot_make(monkeypatch):
    turned = io.BytesIO()
    exif = Image.Exif()
    exif[0x0112] = 6  # 오른쪽으로 90도 돌려 보는 사진
    Image.new("RGB", (400, 200), "white").save(turned, "JPEG", exif=exif)
    assert Image.open(io.BytesIO(view.render_part_view(turned.getvalue()))).size == (200, 400)
    storage = _Storage({"o/bad.png": b"not an image", "o/b.png": _png()})
    assert view.create_part_view("o/bad.png", storage) == svc.RESULT_UNREADABLE
    assert view.create_part_view("o/none.png", storage) == svc.RESULT_MISSING
    for made in ("o/pview1920_a.png.webp", "o/pthumb720_a.png.jpg"):  # 줄인 그림을 또 줄이지 않는다
        assert view.create_part_view(made, storage) == svc.create_part_thumb(made, storage) == svc.RESULT_NOT_IMAGE
    monkeypatch.setattr(view, "PART_THUMB_MAX_PIXELS", 1000)
    assert view.create_part_view("o/b.png", storage) == svc.RESULT_TOO_LARGE
    assert storage.puts == {}


def test_task_skips_over_pixel_cap_missing_unreadable_and_derived(monkeypatch):
    monkeypatch.setattr(svc, "PART_THUMB_MAX_PIXELS", 1000)
    storage = _Storage({"o/big.png": _png((100, 100)), "o/bad.png": b"not an image"})
    assert svc.create_part_thumb("o/big.png", storage) == svc.RESULT_TOO_LARGE
    monkeypatch.setattr(svc, "PART_THUMB_MAX_PIXELS", 40_000_000)
    assert svc.create_part_thumb("o/bad.png", storage) == svc.RESULT_UNREADABLE
    assert svc.create_part_thumb("o/none.png", storage) == svc.RESULT_MISSING
    assert svc.create_part_thumb("o/pthumb720_a.png.jpg", storage) == svc.RESULT_NOT_IMAGE
    assert svc.create_part_thumb("", storage) == svc.RESULT_NOT_IMAGE
    assert storage.puts == {}


def test_pixel_cap_default_is_forty_million():
    assert svc.PART_THUMB_MAX_PIXELS == 40_000_000


def test_job_task_is_registered_and_web_names_are_reexported():
    from foms.services.jobs import tasks
    from foms.web.production import part_thumb as web

    assert callable(tasks.create_part_thumb_for_key) and tasks.create_part_thumb_for_key("") is None
    assert web.part_thumb_key("a/b.png") == svc.part_thumb_key("a/b.png") == "a/pthumb720_b.png.jpg"
    assert web.render_part_thumb is svc.render_part_thumb


def test_switch_default_off_and_truthy_values(monkeypatch):
    monkeypatch.delenv("FOMS_PART_THUMB_WORKER", raising=False)
    assert sched.part_thumb_worker_enabled() is False
    for value in ("1", "true", "ON"):
        monkeypatch.setenv("FOMS_PART_THUMB_WORKER", value)
        assert sched.part_thumb_worker_enabled() is True
    monkeypatch.setenv("FOMS_PART_THUMB_WORKER", "0")
    assert sched.part_thumb_worker_enabled() is False


def test_schedule_uses_own_job_id_and_backs_off(monkeypatch):
    calls = []

    def fake(key, *, job_id, lock_seconds, task="create_part_thumb_for_key"):
        calls.append((key, job_id, lock_seconds))
        return "unavailable"

    monkeypatch.setattr(sched, "enqueue_part_thumb_generation", fake)
    monkeypatch.setattr(sched, "_enqueue_backoff_until", 0.0)
    assert sched.schedule_part_thumb("o/a.png") is False
    assert sched.schedule_part_thumb("o/b.png") is False  # 실패 뒤 60초는 다시 시도하지 않는다
    assert len(calls) == 1 and calls[0][1].startswith("part_thumb720_") and calls[0][2] == 6 * 3600
    monkeypatch.setattr(sched, "_enqueue_backoff_until", 0.0)
    assert sched.schedule_part_thumb("o/pthumb720_a.png.jpg") is False and len(calls) == 1


def test_new_drawings_schedule_both_pictures(monkeypatch):
    """새 확정 도면이 오면 카드 그림과 크게 보기 그림을 함께 예약한다."""
    calls = []
    monkeypatch.setenv("FOMS_PART_THUMB_WORKER", "1")
    monkeypatch.setattr(sched, "enqueue_part_thumb_generation",
                        lambda key, **kw: calls.append((key, kw["job_id"].split("_")[1], kw.get("task"))) or "queued")
    monkeypatch.setattr(*pause_target(sched), 0.0)
    sched.schedule_part_thumbs(["o/a.png", "o/b.png", "o/pview1920_a.png.webp"])
    assert [(key, name) for key, name, _ in calls] == [
        ("o/a.png", "thumb720"), ("o/b.png", "thumb720"), ("o/a.png", "view1920"), ("o/b.png", "view1920")]
    assert calls[2][2] == "create_part_view_for_key"


def test_enqueue_fails_open_without_redis(monkeypatch):
    from foms.services.jobs import queue

    monkeypatch.delenv("REDIS_URL", raising=False)
    assert queue.enqueue_part_thumb_generation("o/a.png", job_id="part_thumb720_x", lock_seconds=60) == "unavailable"


def test_enqueue_dedupes_and_names_task(monkeypatch):
    from foms.services.jobs import queue

    class _Conn:
        def __init__(self):
            self.locked = set()

        def set(self, key, value, nx, ex):
            if key in self.locked:
                return None
            self.locked.add(key)
            return True

        def delete(self, key):
            self.locked.discard(key)

    class _Q:
        connection = _Conn()
        jobs: list = []

        def enqueue(self, path, *args, **kw):
            self.jobs.append((path, args, kw))

    q = _Q()
    monkeypatch.setattr(queue, "get_rq_queue", lambda: q)
    assert queue.enqueue_part_thumb_generation("o/a.png", job_id="j1", lock_seconds=60) == "queued"
    assert queue.enqueue_part_thumb_generation("o/a.png", job_id="j1", lock_seconds=60) == "duplicate"
    assert queue.enqueue_part_thumb_generation("o/a.png", job_id="j2", lock_seconds=60, task="create_part_view_for_key") == "queued"
    assert q.jobs[1][0] == "foms.services.jobs.tasks.create_part_view_for_key"
    path, args, kw = q.jobs[0]
    assert path == "foms.services.jobs.tasks.create_part_thumb_for_key" and args == ("o/a.png",)
    assert kw["job_id"] == "j1" and "retry" not in kw


class _LockConn:
    def __init__(self, fail=False):
        self.deleted: list[str] = []
        self.fail = fail

    def delete(self, key):
        if self.fail:
            raise ConnectionError("redis down")
        self.deleted.append(key)


class _LockQ:
    def __init__(self, fail=False):
        self.connection = _LockConn(fail)


def _run_task(monkeypatch, result=None, error=None, queue_obj=None):
    from foms.services.jobs import queue, tasks

    def fake_create(key):
        if error is not None:
            raise error
        return result

    monkeypatch.setattr(tasks, "create_part_thumb", fake_create)
    monkeypatch.setattr(queue, "get_rq_queue", lambda: queue_obj)
    return tasks


@pytest.mark.parametrize("result", [svc.RESULT_MISSING, svc.RESULT_STORE_FAILED])
def test_task_releases_lock_when_retry_is_worthwhile(monkeypatch, result):
    q = _LockQ()
    tasks = _run_task(monkeypatch, result=result, queue_obj=q)
    assert tasks.create_part_thumb_for_key("o/a.png") == result
    assert q.connection.deleted == [f"foms:{svc.part_thumb_job_id('o/a.png')}:lock"]


@pytest.mark.parametrize("result", [svc.RESULT_STORED, svc.RESULT_EXISTS, svc.RESULT_TOO_LARGE,
                                    svc.RESULT_UNREADABLE, svc.RESULT_NOT_IMAGE])
def test_task_keeps_lock_when_retry_would_not_help(monkeypatch, result):
    q = _LockQ()
    tasks = _run_task(monkeypatch, result=result, queue_obj=q)
    assert tasks.create_part_thumb_for_key("o/a.png") == result
    assert q.connection.deleted == []


def test_task_releases_lock_on_exception_and_reraises(monkeypatch):
    q = _LockQ()
    tasks = _run_task(monkeypatch, error=RuntimeError("저장소 끊김"), queue_obj=q)
    with pytest.raises(RuntimeError, match="저장소 끊김"):
        tasks.create_part_thumb_for_key("o/a.png")
    assert q.connection.deleted == [f"foms:{svc.part_thumb_job_id('o/a.png')}:lock"]


def test_lock_release_failure_is_silent(monkeypatch):
    tasks = _run_task(monkeypatch, result=svc.RESULT_MISSING, queue_obj=_LockQ(fail=True))
    assert tasks.create_part_thumb_for_key("o/a.png") == svc.RESULT_MISSING  # 풀기가 실패해도 결과는 그대로
    tasks = _run_task(monkeypatch, result=svc.RESULT_MISSING, queue_obj=None)  # Redis 를 못 씀
    assert tasks.create_part_thumb_for_key("o/a.png") == svc.RESULT_MISSING


def test_big_task_releases_its_own_lock(monkeypatch):
    from foms.services.jobs import queue, tasks

    q = _LockQ()
    monkeypatch.setattr(queue, "get_rq_queue", lambda: q)
    for result, freed in ((svc.RESULT_STORED, 0), (svc.RESULT_STORE_FAILED, 1)):
        monkeypatch.setattr(tasks, "create_part_view", lambda key: result)
        assert tasks.create_part_view_for_key("o/a.png") == result and len(q.connection.deleted) == freed
    assert q.connection.deleted == [f"foms:{view.part_view_job_id('o/a.png')}:lock"]
    assert tasks.create_part_view_for_key("") is None


def test_drawing_transfer_prebuild_code_is_gated_by_switch():
    """도면 전달 끝에서 720 예약은 스위치가 켜졌을 때만, 그림 항목만 부른다."""
    import inspect

    from foms.api.drawing import erp_orders_drawing as mod

    src = inspect.getsource(mod)
    assert "if part_thumb_worker_enabled():" in src and "schedule_part_thumbs(" in src
    assert "if is_part_thumb_image(nf or {})" in src
