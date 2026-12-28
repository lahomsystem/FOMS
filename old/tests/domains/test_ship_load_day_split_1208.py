"""출고 탭 상차지 — 12-08 사장님 신고 세 가지 중 두 가지(태블릿).

1) 제품이 여러 날로 나뉜 주문(예: 12/8 · 12/9)에서 [2]를 눌러도 [1]이 안 꺼졌다 — 저장 응답 load_places 는 다른 날 제품까지 센
   주문 전체 값인데 그대로 칠했다. 화면이 든 그날 제품 참조(data-load-refs)로 다시 셈한다.
   + 저장 중엔 단추가 눌리지 않았다(pointer-events: none) — 누른 것은 모아 두었다가 이어 보낸다.
2) 태블릿 펼친 줄 주소 자리의 "N공장에서 만듦" 대신 PC 처럼 주소만.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding='utf-8')


def test_저장_뒤_다시_칠하기는_그날_제품_참조로_센다():
    js = _read('static/js/shipment/ship-item-load.js')
    assert 'function placesOf(refs, map, fallback)' in js
    assert "places = placesOf(dayRefs, map, places);" in js
    assert "String(Object.keys(map).length)" not in js  # 줄 제품 수도 그날 제품 수로


def test_저장_중_누른_것은_버리지_않는다():
    js = _read('static/js/shipment/ship-item-load.js')
    assert 'later[id]' in js and 'if (q && d) post(id, q.from, q.changes);' in js
    css = _read('static/css/components/foms-load-pick.css')
    assert '.ship-load__btn.is-busy { opacity: 0.55; }' in css
    assert 'pointer-events: none' not in css.split('.ship-load__btn.is-busy', 1)[1].split('}', 1)[0]


def test_태블릿_펼친_줄은_주소만():
    grid = _read('templates/shipment/partials/tablet_ship_grid.html')
    assert '공장에서 만듦' not in grid and 'ship-ld__mades' not in grid
    assert "{{- r.address or '-' -}}" in grid
    assert 'ship-ld__mades' not in _read('static/css/contexts/shipment/tablet-day-sheet.css')
