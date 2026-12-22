"""완료 탭: 알림으로 focus_order 가 붙어 들어오면 폰 · 세로 태블릿에서 그 집 사진 보기 창이 바로 열린다.

PC · 가로 태블릿은 예전처럼 focus_order 한 건만 불러와 오른쪽 '자세히' 칸에 띄운다.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_phone_focus_opens_viewer_with_same_media_query_as_css() -> None:
    desk = _read("static/js/cs/completion-desk.js")
    css = _read("static/css/components/foms-completion-field.css")
    query = "(max-width: 991.98px), ((min-width: 992px) and (pointer: coarse) and (orientation: portrait))"
    assert f"var PHONE_MQ = '{query}';" in desk
    assert "@media (max-width: 991.98px), ((min-width: 992px) and (pointer: coarse) and (orientation: portrait))" in css
    assert "ns.openPhoneFocus = function (orderId, mine)" in desk
    assert "ns.openViewer(o, o.status === 'AS_RECEIVED' && !o.completed_at ? 'as' : 'construction', 0)" in desk


def test_feed_keeps_normal_list_on_phone_and_focus_only_on_desk() -> None:
    feed = _read("static/js/cs/completion-feed.js")
    assert "ns.openPhoneFocus(focusOrderParam, mineParam)" in feed
    assert "apiParams.set('focus_order', focusOrderParam)" in feed
    # 폰은 focus_order 가 목록 요청에 없으니 기간(최근 30일)이 평소대로 붙는다.
    assert "if (!searchQ && !apiParams.has('focus_order')) p.set('period', period);" in feed


def test_completion_scripts_pins_bumped_and_feed_stays_under_ratchet() -> None:
    scripts = _read("templates/cs/partials/completion_scripts.html")
    assert "completion-desk.js') }}?v=20261222a" in scripts
    assert "completion-feed.js') }}?v=20261221d" in scripts
    assert len(_read("static/js/cs/completion-feed.js").splitlines()) < 300  # 파일 크기 래칫(300줄 이상은 새 큰 파일)
