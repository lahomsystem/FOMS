"""아이폰 사진 바꾸기와 작은 그림 맡기기: 옛 함수와 새 함수가 답 · DB · 저장소에 똑같이 남기는지 견준다."""

from __future__ import annotations

import datetime
import io
import logging
import re

import pillow_heif
import pytest
from PIL import Image
from sqlalchemy import event
from sqlalchemy.dialects import postgresql

import foms.areas.attachments.service.heic as new_heic
import foms.areas.attachments.service.thumbnail as new_thumb
import foms.services.order_attachment_heic as old_heic
import foms.services.order_attachment_thumbnail as old_thumb
from db import db_session
from foms.services.attachment_visibility import include_deleted
from models import DomainSideEffectOutbox, Order, OrderAttachment, OrderEvent

NOW = datetime.datetime(2026, 5, 4, 9, 0, 0)
HEIC = (old_heic, new_heic)
THUMB = (old_thumb, new_thumb)


def _picture() -> bytes:
    out = io.BytesIO()
    pillow_heif.from_pillow(Image.new("RGB", (64, 32), (200, 10, 10))).save(out, quality=80)
    return out.getvalue()


PICTURE = _picture()


class _Bucket:
    """버킷 흉내. 시킨 일을 차례대로 적는다."""

    def __init__(self, files=None, *, upload="ok", thumb=None):
        self.files = dict(files or {})
        self.upload = upload
        self.thumb = thumb
        self.done = []

    def read_file_bytes(self, key):
        self.done.append(("읽기", key))
        return self.files.get(key)

    def upload_file(self, file_obj, filename, folder="uploads"):
        self.done.append(("올리기", filename, folder))
        if self.upload == "boom":
            raise RuntimeError("버킷이 끊김")
        if self.upload == "none":
            return None
        key = f"{folder}/conv_{filename}"
        if self.upload == "fail":
            return {"success": False, "key": key}
        self.files[key] = file_obj.read()
        return {"success": True, "key": key}

    def delete_file(self, key):
        self.done.append(("지우기", key))
        self.files.pop(key, None)
        return True

    def generate_thumbnail_from_storage_key(self, key):
        self.done.append(("작은 그림", key))
        if isinstance(self.thumb, Exception):
            raise self.thumb
        return self.thumb


@pytest.fixture(autouse=True)
def _app(app):
    with app.app_context():
        yield


@pytest.fixture
def after_work(monkeypatch):
    """바꾼 뒤에 부르는 일(캐시 비우기 · 작은 그림 맡기기)을 적기만 한다."""
    calls = []
    for module in HEIC:
        monkeypatch.setattr(module, "_now", lambda: NOW)
        monkeypatch.setattr(module, "invalidate_dashboard_families", lambda *names: calls.append(("캐시", names)))
    monkeypatch.setattr(old_thumb, "schedule_order_attachment_thumbnail_generation",
                        lambda number, key: calls.append(("작은 그림", number, key)))
    monkeypatch.setattr(new_heic, "schedule_order_attachment_thumbnail_generation",
                        lambda number, key: calls.append(("작은 그림", number, key)))
    return calls


def _attachment(*, filename="IMG_7.HEIC", key="orders/{order}/measurement/IMG_7.HEIC", thumb=None):
    order = Order(received_date="2026-05-04", customer_name="홍길동", phone="010-0000-0000",
                  address="서울시", product="붙박이장", status="RECEIVED")
    db_session.add(order)
    db_session.commit()
    row = OrderAttachment(order_id=order.id, filename=filename, file_type="file", category="measurement",
                          file_size=1234, storage_key=key.format(order=order.id),
                          thumbnail_key=thumb and thumb.format(order=order.id))
    db_session.add(row)
    db_session.commit()
    return order.id, row.id, row.storage_key


def _hide(value, order_id, attachment_id):
    """주문마다 다른 번호를 가린다."""
    text = repr(value).replace(f"orders/{order_id}/", "orders/<주문>/")
    text = re.sub(rf"'order_id': {order_id}\b", "'order_id': <주문>", text)
    text = re.sub(rf"'attachment_id': {attachment_id}\b", "'attachment_id': <첨부>", text)
    text = re.sub(rf"attachment:{attachment_id}:", "attachment:<첨부>:", text)
    text = re.sub(rf"attachment={attachment_id}\b", "attachment=<첨부>", text)
    return re.sub(rf"'작은 그림', {attachment_id}\b", "'작은 그림', <첨부>", text)


def _left(order_id, attachment_id):
    """첨부 줄 · 주문 기록 · 지우기로 맡긴 것."""
    db_session.expire_all()
    row = include_deleted(db_session.query(OrderAttachment).filter_by(id=attachment_id)).one_or_none()
    events = db_session.query(OrderEvent).filter_by(order_id=order_id).order_by(OrderEvent.id).all()
    waiting = (db_session.query(DomainSideEffectOutbox)
               .filter(DomainSideEffectOutbox.order_event_id.in_([row.id for row in events]))
               .order_by(DomainSideEffectOutbox.id).all())
    return {
        "첨부": row and (row.storage_key, row.filename, row.file_type, row.file_size, row.thumbnail_key),
        "기록": [(e.event_type, e.payload, e.created_by_user_id, e.created_at) for e in events],
        "맡긴 것": [(w.source_domain, w.effect_type, w.payload, w.dedupe_key, w.available_at, w.created_at) for w in waiting],
    }


def _use_as_drawing(order_id, _attachment_id, key):
    db_session.get(Order, order_id).structured_data = {"drawing_current_files": [{"key": key}]}


def _delete(_order_id, attachment_id, _key):
    db_session.get(OrderAttachment, attachment_id).deleted_at = NOW


def _replace(_order_id, attachment_id, _key):
    db_session.get(OrderAttachment, attachment_id).storage_key = "other/new.jpg"


def _second_row(order_id, _attachment_id, key):
    db_session.add(OrderAttachment(order_id=order_id, filename="b.heic", file_type="image", category="measurement",
                                   file_size=1, storage_key=key))


def _remove_row(_order_id, attachment_id, _key):
    db_session.delete(db_session.get(OrderAttachment, attachment_id))


# 이름: (첨부, 그 사이 벌어진 일, 저장소에 있는 것, 올리기 결과, 기대하는 답)
CONVERT_CASES = {
    "바꿈": ({}, None, PICTURE, "ok", "converted"),
    "옛 작은 그림이 있음": ({"thumb": "orders/{order}/thumb.jpg"}, None, PICTURE, "ok", "converted"),
    "폴더 없는 열쇠": ({"key": "root.heif", "filename": "x.heif"}, None, PICTURE, "ok", "converted"),
    "이름에 점이 여럿": ({"filename": "a.b.HEIC"}, None, PICTURE, "ok", "converted"),
    "이름이 확장자뿐": ({"filename": ".heic"}, None, PICTURE, "ok", "converted"),
    "저장소에 파일이 없음": ({}, None, None, "ok", "failed"),
    "빈 파일": ({}, None, b"", "ok", "failed"),
    "깨진 사진": ({}, None, b"broken", "ok", "failed"),
    "올리기 실패": ({}, None, PICTURE, "fail", "failed"),
    "올린 답이 없음": ({}, None, PICTURE, "none", "failed"),
    "올리다 끊김": ({}, None, PICTURE, "boom", "failed"),
    "지운 첨부": ({}, _delete, PICTURE, "ok", "skipped"),
    "없어진 첨부": ({}, _remove_row, PICTURE, "ok", "skipped"),
    "파일이 바뀜": ({}, _replace, PICTURE, "ok", "skipped"),
    "도면으로 쓰는 중": ({}, _use_as_drawing, PICTURE, "ok", "skipped"),
    "다른 첨부도 쓰는 중": ({}, _second_row, PICTURE, "ok", "skipped"),
    "아이폰 사진이 아님": ({"key": "orders/{order}/a.jpg"}, None, PICTURE, "ok", "skipped"),
}


class _Watched:
    """저장과 되돌리기를 부른 차례를 적는 세션."""

    def __init__(self, real):
        self.real = real
        self.calls = []

    def __getattr__(self, name):
        if name in ("commit", "rollback"):
            self.calls.append(name)
        return getattr(self.real, name)


def _convert(module, case, after_work, caplog, *, own_session=False):
    values, meanwhile, data, upload, _result = case
    ids = _attachment(**values)
    order_id, attachment_id, key = ids
    if meanwhile:
        meanwhile(*ids)
        db_session.commit()
    bucket = _Bucket({key: data} if data is not None else {}, upload=upload)
    after_work.clear()
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="foms.services.order_attachment_heic"):
        session = _Watched(db_session())
        given = {} if own_session else {"db": session}
        result = module.convert_order_attachment_heic(attachment_id, key, storage=bucket, **given)
    logs = [(r.name, r.levelname, r.getMessage(), bool(r.exc_info)) for r in caplog.records
            if r.name == "foms.services.order_attachment_heic"]
    seen = (_left(order_id, attachment_id), bucket.done, sorted(bucket.files), list(after_work), logs, session.calls)
    return result, [_hide(part, order_id, attachment_id) for part in seen]


@pytest.mark.parametrize("name", CONVERT_CASES)
def test_converting_leaves_the_same_things(name, after_work, caplog) -> None:
    case = CONVERT_CASES[name]
    before, after = (_convert(module, case, after_work, caplog) for module in HEIC)
    assert before == after
    assert after[0] == case[-1]


@pytest.mark.parametrize("own_session", [False, True])
def test_save_failure_removes_only_the_new_picture(own_session, after_work, caplog, monkeypatch) -> None:
    def fail(*args, **kwargs):
        raise RuntimeError("맡기지 못함")

    seen = []
    for module in HEIC:
        monkeypatch.setattr(module, "enqueue_side_effect", fail)
        seen.append(_convert(module, CONVERT_CASES["바꿈"], after_work, caplog, own_session=own_session))
    assert seen[0] == seen[1]
    result, (left, done, files, later, _logs, _calls) = seen[1]
    assert result == "failed"
    assert "conv_" not in left and "'기록': []" in left
    assert "('지우기', 'orders/<주문>/measurement/conv_IMG_7.jpg')" in done
    assert files == "['orders/<주문>/measurement/IMG_7.HEIC']"
    assert later == "[]"


def test_attachment_is_locked_before_the_swap(after_work, caplog) -> None:
    seen = []
    for module in HEIC:
        sent = []

        def note(state, sent=sent):
            if state.is_select:
                sent.append(str(state.statement.compile(dialect=postgresql.dialect())))

        session = db_session()
        event.listen(session, "do_orm_execute", note)
        try:
            _convert(module, CONVERT_CASES["바꿈"], after_work, caplog)
        finally:
            event.remove(session, "do_orm_execute", note)
        seen.append(sent)
    assert seen[0] == seen[1]
    assert ["order_attachments" in text for text in seen[1] if "FOR UPDATE" in text] == [True]


def test_attachment_without_an_order_is_still_converted(after_work) -> None:
    for module in HEIC:
        _order_id, attachment_id, key = _attachment()
        db_session.get(OrderAttachment, attachment_id).order_id = 987654321
        db_session.commit()
        assert module.convert_order_attachment_heic(str(attachment_id), key, db=db_session(),
                                                    storage=_Bucket({key: PICTURE})) == "converted"
        assert after_work[-1][1] == attachment_id


class _Session:
    """되돌리기까지 실패하는 세션 흉내."""

    def __init__(self, real):
        self.real = real

    def __getattr__(self, name):
        return getattr(self.real, name)

    def commit(self):
        raise RuntimeError("DB 가 끊김")

    def rollback(self):
        raise RuntimeError("DB 가 끊김")


def test_new_picture_is_removed_even_when_rollback_fails(after_work, caplog) -> None:
    seen = []
    for module in HEIC:
        order_id, attachment_id, key = _attachment()
        bucket = _Bucket({key: PICTURE})
        caplog.clear()
        result = module.convert_order_attachment_heic(attachment_id, key, db=_Session(db_session()), storage=bucket)
        db_session.rollback()
        logs = [r.getMessage() for r in caplog.records if r.name == "foms.services.order_attachment_heic"]
        seen.append((result, _hide((bucket.done, sorted(bucket.files), logs), order_id, attachment_id)))
    assert seen[0] == seen[1]
    assert "rollback 실패" in seen[1][1] and "지우기" in seen[1][1]
    assert after_work == []


def test_own_session_and_default_storage(after_work, caplog, monkeypatch) -> None:
    """세션과 저장소를 주지 않으면 스스로 열고, 끝나면 세션을 치운다."""
    seen = []
    for module in HEIC:
        order_id, attachment_id, key = _attachment()
        bucket = _Bucket({key: PICTURE})
        after_work.clear()
        monkeypatch.setattr(module, "get_storage", lambda b=bucket: b)
        opened = db_session()
        result = module.convert_order_attachment_heic(attachment_id, key)
        assert db_session() is not opened
        seen.append((result, _hide((_left(order_id, attachment_id), bucket.done, after_work), order_id, attachment_id)))
    assert seen[0] == seen[1]
    assert seen[1][0] == "converted"


def test_given_session_stays_open(after_work, caplog) -> None:
    for module in HEIC:
        opened = db_session()
        _convert(module, CONVERT_CASES["바꿈"], after_work, caplog)
        assert db_session() is opened


def test_cache_failure_does_not_stop_the_small_picture(after_work, caplog, monkeypatch) -> None:
    def fail(*names):
        raise RuntimeError("캐시가 끊김")

    seen = []
    for module in HEIC:
        monkeypatch.setattr(module, "invalidate_dashboard_families", fail)
        seen.append(_convert(module, CONVERT_CASES["바꿈"], after_work, caplog))
    assert seen[0] == seen[1]
    assert seen[1][0] == "converted" and "작은 그림" in seen[1][1][3]


@pytest.mark.parametrize("args", [(0, "a.heic"), (None, "a.heic"), (3, ""), (3, None), (3, "a.jpg")])
def test_nothing_to_convert(args) -> None:
    for module in HEIC:
        bucket = _Bucket()
        assert module.convert_order_attachment_heic(*args, storage=bucket) == "skipped"
        assert bucket.done == []


def test_picture_names() -> None:
    for name in ("a.HEIC", "a.b.heic", "a.heif", "a.heic ", "heic", "a.jpg", "", None, 7):
        assert old_heic.is_heic_filename(name) == new_heic.is_heic_filename(name)
    for name in ("a.HEIC", "", ".heic", "사진", None):
        assert old_heic._jpeg_filename_for(name) == new_heic._jpeg_filename_for(name)


class _Line:
    """일꾼 줄 흉내. 맡은 일을 적고, 시키면 그 자리에서 한다."""

    def __init__(self, *, broken=False):
        self.broken = broken
        self.jobs = []

    def submit(self, work, *args):
        if self.broken:
            raise RuntimeError("일꾼 줄이 닫힘")
        self.jobs.append((work.__name__, args))


def _queue(answer, asked):
    def ask(*args):
        asked.append(args)
        if isinstance(answer, Exception):
            raise answer
        return answer
    return ask


QUEUE_ANSWERS = [True, False, RuntimeError("대기열이 끊김")]


@pytest.mark.parametrize("broken", [False, True])
@pytest.mark.parametrize("answer", QUEUE_ANSWERS, ids=["대기열", "대기열 없음", "대기열 고장"])
def test_picture_goes_to_the_queue_then_to_the_server(answer, broken, monkeypatch, caplog) -> None:
    seen = []
    for module in HEIC:
        asked, line = [], _Line(broken=broken)
        monkeypatch.setattr("foms.services.jobs.queue.enqueue_heic_conversion", _queue(answer, asked))
        monkeypatch.setattr(old_heic, "enqueue_heic_conversion", _queue(answer, asked))
        monkeypatch.setattr(module, "_executor", line)
        caplog.clear()
        module.schedule_order_attachment_post_upload("7", "a/b.HEIC")
        module.schedule_order_attachment_heic_conversion(0, "a/b.HEIC")
        module.schedule_order_attachment_heic_conversion(7, "")
        logs = [r.getMessage() for r in caplog.records if r.name == "foms.services.order_attachment_heic"]
        seen.append((asked, line.jobs, logs))
    assert seen[0] == seen[1]
    assert seen[1][0] == [("7", "a/b.HEIC")]
    assert bool(seen[1][1]) == (answer is not True and not broken)


def test_other_files_only_get_a_small_picture(after_work, monkeypatch) -> None:
    for module in HEIC:
        after_work.clear()
        module.schedule_order_attachment_post_upload(7, "a/b.jpg")
        assert after_work == [("작은 그림", 7, "a/b.jpg")]


def test_server_side_work_never_raises(monkeypatch, caplog) -> None:
    seen = []
    for module in HEIC:
        asked = []
        monkeypatch.setattr(module, "convert_order_attachment_heic", _queue(RuntimeError("고장"), asked))
        caplog.clear()
        module._run_in_thread(7, "a.heic")
        seen.append((asked, [r.getMessage() for r in caplog.records]))
    assert seen[0] == seen[1] == ([(7, "a.heic")], ["[heic] 백그라운드 변환 오류 attachment=7"])


def test_old_and_new_share_the_same_worker_lines() -> None:
    assert new_heic._executor is old_heic._executor
    assert new_thumb._thumbnail_executor is old_thumb._thumbnail_executor


def _told(noted, capsys) -> list:
    """서버 기록에 남은 말. 옛 코드가 화면에 찍던 것은 새 코드가 오류 기록으로 남기므로 앞말만 견준다."""
    return noted + [line.split(": ")[0] for line in capsys.readouterr().out.splitlines()]


@pytest.mark.parametrize("list_broken", [False, True])
@pytest.mark.parametrize("broken", [False, True])
@pytest.mark.parametrize("answer", QUEUE_ANSWERS, ids=["대기열", "대기열 없음", "대기열 고장"])
def test_small_picture_goes_to_the_queue_then_to_the_server(answer, broken, list_broken, monkeypatch, capsys) -> None:
    seen = []
    for module in THUMB:
        asked, lists, noted, line = [], [], [], _Line(broken=broken)
        monkeypatch.setattr("foms.services.jobs.queue.enqueue_thumbnail_generation", _queue(answer, asked))
        monkeypatch.setattr(module, "schedule_list_thumb",
                            _queue(RuntimeError("고장") if list_broken else True, lists))
        monkeypatch.setattr(module, "log_handled_exception", noted.append)
        monkeypatch.setattr(module, "_thumbnail_executor", line)
        module.schedule_order_attachment_thumbnail_generation("7", "a/b.jpg")
        module.schedule_order_attachment_thumbnail_generation(0, "a/b.jpg")
        module.schedule_order_attachment_thumbnail_generation(7, "")
        seen.append((asked, lists, _told(noted, capsys), line.jobs))
    assert seen[0] == seen[1]
    assert seen[1][0] == [("7", "a/b.jpg")]
    assert len(seen[1][1]) == (1 if list_broken else 2)


@pytest.mark.parametrize("had", [None, "", "old/small.jpg"])
@pytest.mark.parametrize("thumb", [
    {"success": True, "thumbnail_key": "made/small.jpg"}, {"success": True}, {"success": False, "thumbnail_key": "x"},
    {}, RuntimeError("그림이 깨짐"),
], ids=["만듦", "열쇠 없음", "실패", "빈 답", "오류"])
def test_small_picture_key_is_written_once(thumb, had, monkeypatch, capsys) -> None:
    seen = []
    for module in THUMB:
        order_id, attachment_id, key = _attachment(thumb=had)
        db_session.get(OrderAttachment, attachment_id).thumbnail_key = had
        db_session.commit()
        bucket, noted = _Bucket(thumb=thumb), []
        monkeypatch.setattr(module, "get_storage", lambda b=bucket: b)
        monkeypatch.setattr(module, "log_handled_exception", noted.append)
        opened = db_session()
        module._generate_order_attachment_thumbnail_background(attachment_id, key)
        closed = db_session() is not opened
        what = (_left(order_id, attachment_id), bucket.done, closed, _told(noted, capsys))
        seen.append(_hide(what, order_id, attachment_id))
    assert seen[0] == seen[1]
    made = isinstance(thumb, dict) and thumb.get("success") and thumb.get("thumbnail_key")
    assert ("made/small.jpg" in seen[1]) == bool(made and not had)


@pytest.mark.parametrize("args", [(0, "a.jpg"), (7, ""), (987654321, "a.jpg")])
def test_small_picture_without_an_attachment(args, monkeypatch, capsys) -> None:
    seen = []
    for module in THUMB:
        bucket = _Bucket(thumb={"success": True, "thumbnail_key": "k"})
        monkeypatch.setattr(module, "get_storage", lambda b=bucket: b)
        module._generate_order_attachment_thumbnail_background(*args)
        seen.append((bucket.done, capsys.readouterr().out))
    assert seen[0] == seen[1]
