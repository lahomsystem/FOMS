"""생산 도면 펜 기록 — 쓰던 것이 사라지거나 쓰기 화면이 잠긴 채 남지 않는지 본다(Node 가짜 화면, 준비물은 test_production_pen_record_screen.py)."""
from __future__ import annotations

from tests.domains.test_production_pen_record_screen import LINE_A, _page, _payload, _run
from tests.support.production_open_home import cohort  # noqa: F401


def _writing(client, monkeypatch, tmp_path, *more: dict, **want) -> list[dict]:
    """도면 1 을 열어 한 획 쓴 뒤의 모습부터 돌려준다."""
    steps = [{"do": "open", "no": 1}, {"do": "write"}, {"do": "pointer", "path": LINE_A}, *more]
    return _run(_page(client, monkeypatch, tmp_path), steps, **want)[2:]


def test_쓴_것이_있을_때만_저장_안_한_것이_있다고_알린다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    out = _run(page, [{"do": "open", "no": 1}, {"do": "write"}, {"do": "pointer", "path": LINE_A}, {"do": "btn", "v": "undo"}, {"do": "btn", "v": "redo"}, {"do": "btn", "v": "save"}])
    assert [step["unsaved"] for step in out] == [False, False, True, False, True, False]


def test_기록을_저장하면_문서에_알리고_거절되면_알리지_않는다(client, cohort, monkeypatch, tmp_path) -> None:
    refused = {"ok": False, "kind": "409", "status": 409, "data": {"success": False, "data": {"code": "NOTE_CHANGED"}, "error": None}}
    drawn, no, yes = _writing(client, monkeypatch, tmp_path, {"do": "btn", "v": "save"}, {"do": "btn", "v": "save"}, writes=[refused])
    assert (drawn["told"], no["told"]) == ([], [])
    assert [(told["type"], told["detail"]["action"]) for told in yes["told"]] == [("foms:prod-parts-written", "note-save")]
    assert yes["told"][0]["detail"]["key"] == _payload(yes["writes"][-1])["drawing_key"]


def test_저장_답이_없으면_쓴_것을_두고_응답이_없다고_말한다(client, cohort, monkeypatch, tmp_path) -> None:
    lost = {"ok": False, "kind": "timeout", "status": 0, "data": {}}
    _, late = _writing(client, monkeypatch, tmp_path, {"do": "btn", "v": "save"}, writes=[lost])
    assert (late["toast"], late["save"]["disabled"], len(late["objs"])) == ("응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.", False, 1)


def test_바뀐_도면에_쓰기를_누르면_연결이_아니라_도면이_바뀌었다고_말한다(client, cohort, monkeypatch, tmp_path) -> None:
    gone = {"success": False, "data": {"code": "DRAWING_NOT_CURRENT"}, "error": None}
    out = _run(_page(client, monkeypatch, tmp_path), [{"do": "open", "no": 1}, {"do": "write"}], get_reply=gone)[-1]
    assert (out["editing"], out["hidden"]) == (False, True)  # 옛 그림을 닫고 새 도면을 받으러 간다
    broken = _run(_page(client, monkeypatch, tmp_path), [{"do": "open", "no": 1}, {"do": "write"}], get_reply={"success": False, "data": None, "error": None})[-1]
    assert (broken["editing"], broken["toast"]) == (False, "생산 기록을 불러오지 못했어요. 잠시 뒤 다시 눌러 주세요.")


def test_그림을_못_받거나_너무_늦으면_쓰기_화면이_잠긴_채_남지_않는다(client, cohort, monkeypatch, tmp_path) -> None:
    page = _page(client, monkeypatch, tmp_path)
    never = {"w": 0, "h": 0}
    steps = [{"do": "open", "no": 1}, {"do": "write"}]
    *_, waiting, broken = _run(page, [*steps, {"do": "img_error"}], natural=never)
    assert (waiting["editing"], waiting["undo"]) == (True, True)
    assert (broken["editing"], broken["view_hidden"], broken["toast"]) == (False, False, "그림을 불러오지 못했어요. 잠시 뒤 다시 눌러 주세요.")
    late = _run(page, [*steps, {"do": "late"}], natural=never)[-1]
    assert (late["editing"], late["view_hidden"], late["toast"]) == (False, False, "응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.")
