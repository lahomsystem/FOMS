"""gate_log 를 읽는 길의 빈틈 4차(12-14 Fable 검토).

- 셸이 카드를 연 뒤에 이 카드 줄을 크기 그대로 바꾸고 파일 시각을 연 때보다 앞으로 돌려도 자리 줄이 남는다.
- `tamper` 글자 한 바이트만 바꾸고 파일 시각을 그대로 둬도 지름길이 깨짐을 놓치지 않는다.
- 못 읽을 때(잠금 시간 넘김)도 '카드를 연 때' 규칙이 같은 증거로 걸린다.
- 파일을 통째로 지우거나 비우고(0바이트 · 줄바꿈만) 끝 표시만 남기면 깨짐으로 본다(5차).
- 줄 시각이 날짜 꼴이 아니거나 앞날이면 자리 줄 시각으로 쓰지 않되, 손댄 흔적으로 쳐서 자리 줄은 낸다(5차).
장치는 `test_orderkeep_edits.py` 의 `env` 를 그대로 쓴다.
"""

from __future__ import annotations

import os
from datetime import datetime

from test_orderkeep_edits import env  # noqa: F401 — pytest 장치

import order_ledger as ol
import task_card_state_load as tcsl
from task_card_state_load import gate_tampers

CARD = "w-1211-aaaa0000"
OTHER = "w-1211-zzzz0000"  # 글자 수가 같은 다른 카드
BEFORE = "2026-12-10T09:00:00+09:00"
OPENED = "2026-12-11T09:00:00+09:00"
AFTER = "2026-12-11T10:00:00+09:00"


def _log():
    return ol.tasks_root() / "_log" / "gate_log.jsonl"


def _gate(monkeypatch, t: str, card: str, k: str = "tamper") -> None:
    monkeypatch.setattr(ol, "now_kst", lambda: t)
    ol.append(_log(), k, "t", card=card, file="x", why="x")


def _back_date(*paths, t: str = BEFORE) -> None:
    when = datetime.fromisoformat(t).timestamp()
    for p in paths:
        os.utime(p, (when, when))
    tcsl._GATE_CACHE.clear()  # 새 훅 프로세스처럼 캐시 없이 읽는다


def _spots(got):
    return [r for r in got if r.get("unread")]


def test_same_size_rewrite_of_this_card_row_with_rewound_times_keeps_spot(env, monkeypatch):
    """연 뒤 적힌 이 카드 줄을 같은 크기로 바꾸고 파일 · 끝 표시 시각을 연 전으로 돌려도 자리 줄이 남는다."""
    _gate(monkeypatch, BEFORE, "w-1210-other000")
    _gate(monkeypatch, AFTER, CARD)
    path = _log()
    path.write_bytes(path.read_bytes().replace(b'"why":"x"', b'"why":"y"'))
    _back_date(path, ol.head_path(path))
    assert [r["t"] for r in _spots(gate_tampers(CARD, OPENED))] == [AFTER]  # 이 카드 이름이 남아 있다
    path.write_bytes(path.read_bytes().replace(CARD.encode(), OTHER.encode()))
    _back_date(path, ol.head_path(path))
    assert [r["t"] for r in _spots(gate_tampers(CARD, OPENED))] == [AFTER]  # 이름을 바꿔도 줄 시각이 연 뒤다


def test_other_card_row_broken_before_open_gives_no_spot(env, monkeypatch):
    """연 전에 다른 카드 줄만 있는 채 깨진 기록은 새 카드에 자리 줄을 내지 않는다(새 카드마다 큰 일이 되지 않게)."""
    _gate(monkeypatch, BEFORE, OTHER)
    path = _log()
    path.write_bytes(path.read_bytes().replace(b'"why":"x"', b'"why":"y"'))
    _back_date(path, ol.head_path(path))
    assert gate_tampers(CARD, OPENED) == []
    assert _spots(gate_tampers(CARD))  # 연 때를 모르면 그대로 낸다
    _back_date(ol.head_path(path), t=AFTER)  # 연 뒤에 끝 표시가 바뀌었으면 낸다
    assert _spots(gate_tampers(CARD, OPENED))


def _keep_mtime_and_swap(path, old: bytes, new: bytes) -> None:
    st = path.stat()
    data = path.read_bytes()
    assert data.count(old) == 1
    path.write_bytes(data.replace(old, new))
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
    tcsl._GATE_CACHE.clear()


def test_one_byte_change_of_tamper_word_in_middle_row_is_caught(env, monkeypatch):
    """가운데 줄의 `tamper` 한 바이트를 바꾸고 고친 시각을 그대로 둬도 깨짐으로 잡는다."""
    _gate(monkeypatch, AFTER, CARD)
    _gate(monkeypatch, AFTER, OTHER, k="gate")
    _keep_mtime_and_swap(_log(), b'"tamper"', b'"tampex"')
    assert _spots(gate_tampers(CARD, OPENED))


def test_one_byte_change_of_tamper_word_in_last_row_is_caught(env, monkeypatch):
    """끝 줄이면 사슬은 맞고 끝 표시만 어긋난다 — 그래도 잡는다."""
    _gate(monkeypatch, AFTER, OTHER, k="gate")
    _gate(monkeypatch, AFTER, CARD)
    _keep_mtime_and_swap(_log(), b'"tamper"', b'"tampex"')
    assert _spots(gate_tampers(CARD, OPENED))


def test_intact_gate_log_without_tamper_rows_skips_lock(env, monkeypatch):
    """`tamper` 줄이 없는 온전한 기록은 잠금을 잡고 읽지 않는다(카드를 읽을 때마다 부르므로)."""
    for _ in range(3):
        _gate(monkeypatch, AFTER, CARD, k="gate")
    calls = []
    real = ol.read_checked
    monkeypatch.setattr(ol, "read_checked", lambda p: calls.append(p) or real(p))
    tcsl._GATE_CACHE.clear()
    assert gate_tampers(CARD, OPENED) == [] and calls == []


def _locked(monkeypatch) -> None:
    monkeypatch.setattr(ol, "read_checked", lambda *a, **k: (_ for _ in ()).throw(TimeoutError("잠김")))


def test_unreadable_gate_log_follows_open_time_rule(env, monkeypatch):
    """못 읽을 때도 연 전에 고친 채이고 연 뒤 흔적이 없으면 자리 줄을 내지 않는다 — 흔적이 있으면 낸다."""
    _gate(monkeypatch, BEFORE, OTHER)
    path = _log()
    _back_date(path, ol.head_path(path))
    _locked(monkeypatch)
    assert gate_tampers(CARD, OPENED) == []
    assert _spots(gate_tampers(CARD))
    _back_date(path, t=AFTER)
    assert [r["t"] for r in _spots(gate_tampers(CARD, OPENED))] == [AFTER]


def test_unreadable_gate_log_with_this_card_name_keeps_spot(env, monkeypatch):
    _gate(monkeypatch, BEFORE, CARD)
    path = _log()
    _back_date(path, ol.head_path(path))
    _locked(monkeypatch)
    assert _spots(gate_tampers(CARD, OPENED))


def test_deleted_gate_log_with_head_left_is_broken(env, monkeypatch):
    """기록 파일을 통째로 지우고 끝 표시만 남기면 빈 목록이 아니라 자리 줄을 낸다."""
    _gate(monkeypatch, AFTER, CARD)
    _log().unlink()
    tcsl._GATE_CACHE.clear()
    assert _spots(gate_tampers(CARD))
    assert _spots(gate_tampers(CARD, OPENED))  # 연 때를 알아도 — 끝 표시를 연 뒤에 고쳤다


def test_emptied_gate_log_with_head_left_is_broken(env, monkeypatch):
    """기록을 0바이트나 줄바꿈만 남기고 비운 채 끝 표시를 두면, 싼 검사도 끝 표시를 읽어 깨짐으로 본다(12-14 5차 검토)."""
    _gate(monkeypatch, AFTER, CARD)
    _gate(monkeypatch, AFTER, CARD)
    for data in (b"", b"\n\n"):
        _log().write_bytes(data)
        tcsl._GATE_CACHE.clear()
        assert ol.read_checked(_log())[1]  # 제대로 읽으면 '끝이 어긋납니다'
        assert _spots(gate_tampers(CARD))
        assert _spots(gate_tampers(CARD, OPENED))


def test_empty_gate_log_with_zero_head_or_no_head_is_intact(env, monkeypatch):
    """음성 대조 — 빈 기록에 끝 표시가 없거나 0번이면 온전하다(새 기록 첫 줄을 붙이기 전)."""
    import json
    path = _log()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"")
    tcsl._GATE_CACHE.clear()
    assert gate_tampers(CARD) == [] and gate_tampers(CARD, OPENED) == []
    ol.head_path(path).parent.mkdir(parents=True, exist_ok=True)
    ol.head_path(path).write_text(json.dumps({"n": 0, "h": "0"}), encoding="utf-8")
    tcsl._GATE_CACHE.clear()
    assert gate_tampers(CARD) == [] and gate_tampers(CARD, OPENED) == []


def _garble_t(old: str, new: str, swap_name: bool) -> None:
    path = _log()
    data = path.read_bytes()
    assert data.count(old.encode()) == 1 and len(old) == len(new)
    data = data.replace(old.encode(), new.encode())
    path.write_bytes(data.replace(CARD.encode(), OTHER.encode()) if swap_name else data)
    _back_date(path, ol.head_path(path))


def test_garbage_row_time_does_not_become_spot_time(env, monkeypatch):
    """줄 시각을 날짜 꼴이 아니게 · 앞날로 바꿔도 자리 줄 시각은 그 값이 아니다 — 승인으로 닫을 수 있다(12-14 5차 검토)."""
    from datetime import datetime as _dt
    for fake in ("zzzz-12-11T10:00:00+09:00", "2099-12-11T10:00:00+09:00"):
        tcsl._GATE_CACHE.clear()
        for p in (_log(), ol.head_path(_log())):
            p.unlink(missing_ok=True)
        _gate(monkeypatch, BEFORE, "w-1210-other000")
        _gate(monkeypatch, AFTER, CARD)
        _garble_t(AFTER, fake, swap_name=False)
        got = [r["t"] for r in _spots(gate_tampers(CARD, OPENED))]
        assert got == [BEFORE]  # 남은 날짜 꼴 시각 가운데 가장 늦은 것(파일 시각도 연 전으로 돌렸다)
        assert got[0] <= _dt.now(ol.KST).isoformat(timespec="seconds")


def test_garbage_time_on_read_row_is_not_used_either(env, monkeypatch):
    """읽힌 이 카드 줄의 시각이 엉터리 · 앞날이어도 그 값을 내지 않는다 — 내면 어떤 승인보다 늦어 닫을 수 없다."""
    from datetime import datetime as _dt
    for fake in ("zzzz-12-11T10:00:00+09:00", "2099-12-11T10:00:00+09:00"):
        tcsl._GATE_CACHE.clear()
        for p in (_log(), ol.head_path(_log())):
            p.unlink(missing_ok=True)
        _gate(monkeypatch, AFTER, CARD)
        _log().write_bytes(_log().read_bytes().replace(AFTER.encode(), fake.encode()))
        tcsl._GATE_CACHE.clear()
        got = gate_tampers(CARD, OPENED)
        now = _dt.now(ol.KST).isoformat(timespec="seconds")
        assert got and [r for r in got if not r.get("unread")]  # 읽힌 줄도 남는다(여는 쪽)
        assert all(r["t"] != fake and r["t"] <= now for r in got)


def test_garbage_row_time_with_name_swapped_still_keeps_spot(env, monkeypatch):
    """이 카드 줄의 이름을 바꾸고 시각을 같은 길이 엉터리로 바꾼 뒤 파일 시각을 돌려도 자리 줄은 남는다."""
    _gate(monkeypatch, BEFORE, "w-1210-other000")
    _gate(monkeypatch, AFTER, CARD)
    _garble_t(AFTER, "zzzz-12-11T10:00:00+09:00", swap_name=True)
    assert [r["t"] for r in _spots(gate_tampers(CARD, OPENED))] == [BEFORE]


def test_half_written_batch_head_goes_to_full_read(env, monkeypatch):
    """끝 표시에 묶음 칸(`to_n`)이 남았으면 싼 검사로 넘기지 않고 제대로 읽는다(걷어내기는 거기서 한다)."""
    import json
    _gate(monkeypatch, AFTER, CARD, k="gate")
    hp = ol.head_path(_log())
    head = json.loads(hp.read_text(encoding="utf-8"))
    hp.write_text(json.dumps({**head, "to_n": head["n"], "to_h": head["h"], "to_hs": []}), encoding="utf-8")
    calls = []
    monkeypatch.setattr(ol, "read_checked", lambda p: calls.append(p) or ([], []))
    tcsl._GATE_CACHE.clear()
    gate_tampers(CARD, OPENED)
    assert calls == [_log()]


def test_past_or_empty_row_time_not_in_hook_form_is_not_used(env, monkeypatch):
    """지금보다 앞이라도 훅이 적는 꼴이 아닌 시각(`1999/...` · 빈 글)은 줄 시각으로 쓰지 않는다 — 꼴 검사를 빼면 깨진다."""
    for fake, text in (("1999/12/11T10:00:00+09:00", None), ("", '""' + " " * len(AFTER))):
        tcsl._GATE_CACHE.clear()
        for p in (_log(), ol.head_path(_log())):
            p.unlink(missing_ok=True)
        _gate(monkeypatch, AFTER, CARD)
        _log().write_bytes(_log().read_bytes().replace(f'"{AFTER}"'.encode(), (text or f'"{fake}"').encode()))
        tcsl._GATE_CACHE.clear()
        got = gate_tampers(CARD, OPENED)
        read = [r for r in got if not r.get("unread")]
        assert read and all(r["t"] != fake and r.get("bad_t") == fake for r in read)


def test_row_time_after_hook_clock_is_judged_by_hook_clock(env, monkeypatch):
    """줄 시각이 앞날인지는 훅이 줄에 적는 시계(`ol.now_kst`)로 가른다 — 진짜 시계로 가르면 시험 시계와 어긋난다."""
    fut = "2026-12-11T11:00:00+09:00"  # 훅 시계(AFTER)보다 뒤 · 진짜 시계보다 앞
    _gate(monkeypatch, AFTER, CARD)
    _log().write_bytes(_log().read_bytes().replace(AFTER.encode(), fut.encode()))
    _back_date(_log(), ol.head_path(_log()))
    read = [r for r in gate_tampers(CARD, OPENED) if not r.get("unread")]
    assert read and all(r["t"] == BEFORE and r.get("bad_t") == fut for r in read)
