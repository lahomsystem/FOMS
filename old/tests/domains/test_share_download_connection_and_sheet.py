"""공유 내려받기 두 길(zip · 합본 사진)의 DB 연결 놓기 · 합본 메모리 · CPU · 줄 서기 · 요청 한도.

설계서 docs/specs/2026-12-21-railway-risk-three-bundles_SPEC.md 3.1(연결 놓기) · 3.2(합본).

- R2 를 부르는 순간 세션이 트랜잭션 밖이어야 한다(연결을 쥔 채 수십 MB 를 읽지 않는다).
- 합본은 원본을 한 번에 한 장만 풀어 든다.
- 결과 그림은 고치기 전과 바이트까지 같다(아래 ``_old_compose`` 가 고치기 전 코드를 그대로 옮긴 것).
- 합치기는 전용 풀(``run_cpu_dedicated``)을 거친다 · 프로세스마다 한 번에 하나 · 오래 기다리면 503.
- 요청 한도는 토큰 · 손님 주소로 센다(쿠키를 갈아 끼워도 못 빠져나간다).
"""
import datetime
import io

import pytest
from PIL import Image, ImageDraw

from db import db_session
from foms.services import audit_writer
from foms.services import rate_limit
from models import Order, OrderAttachment
from tests.support import share_paths as osvc
from tests.support import share_paths as share_routes
from tests.support.share_paths import patch_target
from tests.support.db_fixture import db  # noqa: F401
from tests.support.rate_limit_test_env import reset_limiter


@pytest.fixture(autouse=True)
def _isolation(app):
    audit_writer.reset_dedupe_cache()
    reset_limiter(app)
    yield
    reset_limiter(app)
    audit_writer.reset_dedupe_cache()


def _drawing_png(width, height, seed=0, mode='RGB'):
    """가는 선이 많은 도면 같은 그림(줄이기 결과가 단색처럼 뻔하지 않게)."""
    im = Image.new('RGBA', (width, height), (255, 255, 255, 0))
    draw = ImageDraw.Draw(im)
    for x in range(0, width, 9):
        draw.line([(x, 0), (width - x // 2, height)],
                  fill=((x * 3 + seed) % 256, (x * 5) % 256, (seed * 37) % 256, 255), width=1)
    for y in range(0, height, 11):
        draw.line([(0, y), (width, (y * 3 + seed) % height)], fill=(0, 0, 0, 220), width=1)
    if mode == 'RGB':
        flat = Image.new('RGB', (width, height), (245, 245, 235))
        flat.paste(im, mask=im.split()[-1])
        im = flat
    elif mode == 'P':
        im = im.convert('RGB').convert('P', palette=Image.Palette.ADAPTIVE)
        im.info['transparency'] = 0
    buf = io.BytesIO()
    im.save(buf, format='PNG')
    return buf.getvalue()


class RecordingR2:
    """R2 흉내 — 읽는 순간 세션이 트랜잭션 안인지 적어 둔다."""

    storage_type = 'r2'

    def __init__(self, blob_for=None):
        self.in_tx_at_read = []
        self.read_keys = []
        self._blob_for = blob_for or (lambda key: _drawing_png(120, 90))

    def get_download_url(self, key, expires_in=3600, response_content_disposition=None):
        return f'https://r2.example/{key}?sig=1'

    def read_file_bytes(self, key):
        self.in_tx_at_read.append(db_session().in_transaction())
        self.read_keys.append(key)
        return self._blob_for(key)


def _order_with_drawings(names):
    order = Order(received_date=datetime.date(2026, 12, 21), customer_name='임다슬',
                  phone='010-2473-6730', address='Seoul', product='가구', status='ERPORDER',
                  is_erp_order=True, structured_data={})
    db_session.add(order)
    db_session.commit()
    for name in names:
        db_session.add(OrderAttachment(order_id=order.id, filename=name, file_type='image',
                                       category='drawing',
                                       storage_key=f'orders/{order.id}/drawing/{name}'))
    db_session.commit()
    _, token = osvc.create_share_token(db_session, order.id, 'drawing')
    db_session.commit()
    return order, token


@pytest.fixture
def storage(monkeypatch):
    stub = RecordingR2()
    monkeypatch.setattr(*patch_target('get_storage'), lambda: stub)
    return stub


# --- 3.1 연결 놓기 ---------------------------------------------------------------


def test_zip_reads_storage_outside_transaction(client, db, storage):
    _, token = _order_with_drawings(['a.png', 'b.png'])
    resp = client.get(f'/s/{token}/drawings.zip')
    assert resp.status_code == 200
    assert storage.in_tx_at_read == [False, False]


def test_sheet_reads_storage_outside_transaction(client, db, storage):
    _, token = _order_with_drawings(['a.png', 'b.png'])
    resp = client.get(f'/s/{token}/drawings-sheet.png')
    assert resp.status_code == 200
    assert storage.in_tx_at_read == [False, False]


def test_recording_storage_sees_an_open_transaction(app, db):
    """음성 대조군: 트랜잭션 안에서 부르면 흉내 저장소가 정말 True 를 적는다."""
    stub = RecordingR2()
    db_session.query(Order).count()
    stub.read_file_bytes('x')
    assert stub.in_tx_at_read == [True]


def test_zip_and_sheet_still_record_one_download_each(client, db, storage):
    """연결을 돌려준 뒤의 감사 기록(따로 커밋)과 파일 이름은 그대로다."""
    from models import AccessLog
    order, token = _order_with_drawings(['a.png'])
    zip_resp = client.get(f'/s/{token}/drawings.zip')
    sheet_resp = client.get(f'/s/{token}/drawings-sheet.png?download=1')
    assert zip_resp.status_code == sheet_resp.status_code == 200
    assert f'_{order.id}.zip' in zip_resp.headers['Content-Disposition']
    assert f'_{order.id}.png' in sheet_resp.headers['Content-Disposition']
    assert db.query(AccessLog).filter(AccessLog.action == 'FILE_DOWNLOAD').count() == 2


# --- 3.2 합본: 메모리 · 결과 그대로 -----------------------------------------------


def _old_compose(blobs):
    """고치기 전 ``_compose_drawing_sheet`` 를 그대로 옮긴 것(모든 장을 한꺼번에 푼다)."""
    sources = [share_routes._flatten_image(blob) for blob in blobs]
    try:
        def layout(width, gaps):
            heights = [max(1, round(im.height * width / im.width)) for im in sources]
            return heights, sum(heights) + gaps

        width = min(max(im.width for im in sources), share_routes._SHEET_MAX_WIDTH)
        gaps = share_routes._SHEET_GAP * (len(sources) - 1)
        heights, total = layout(width, gaps)
        for _ in range(4):
            if width * total <= share_routes._SHEET_MAX_PIXELS or width <= 1:
                break
            shrink = (share_routes._SHEET_MAX_PIXELS / (width * total)) ** 0.5
            width = max(1, int(width * shrink))
            heights, total = layout(width, gaps)
        sheet = Image.new('RGB', (width, total), (255, 255, 255))
        offset = 0
        for source, height in zip(sources, heights):
            resized = source.resize((width, height), Image.Resampling.LANCZOS)
            sheet.paste(resized, (0, offset))
            resized.close()
            offset += height + share_routes._SHEET_GAP
        buffer = io.BytesIO()
        sheet.save(buffer, format='PNG')
        sheet.close()
        return buffer.getvalue()
    finally:
        for source in sources:
            source.close()


_MIXED = [(900, 600, 'RGB'), (1800, 1200, 'RGBA'), (700, 500, 'P'), (400, 900, 'RGB')]


@pytest.mark.parametrize('max_pixels', [16_000_000, 1_500_000], ids=['as-is', 'shrunk'])
def test_sheet_bytes_identical_to_before(max_pixels, monkeypatch):
    """폭 1400 상한 · 픽셀 상한 줄이기 · 투명 바탕 펴기 · LANCZOS 결과가 고치기 전과 바이트까지 같다."""
    monkeypatch.setattr(*patch_target('_SHEET_MAX_PIXELS'), max_pixels)
    blobs = [_drawing_png(w, h, seed=i, mode=m) for i, (w, h, m) in enumerate(_MIXED)]
    new_png, message = share_routes._compose_drawing_sheet(blobs, share_id=1)
    assert message is None
    old_png = _old_compose(blobs)
    with Image.open(io.BytesIO(new_png)) as im:
        assert im.width <= 1400 and im.width * im.height <= max_pixels
    assert new_png == old_png


def test_sheet_bytes_identical_through_the_route(client, db, monkeypatch):
    blobs = {f'p{i}.png': _drawing_png(w, h, seed=i, mode=m) for i, (w, h, m) in enumerate(_MIXED)}
    stub = RecordingR2(lambda key: blobs[key.rsplit('/', 1)[-1]])
    monkeypatch.setattr(*patch_target('get_storage'), lambda: stub)
    _, token = _order_with_drawings(list(blobs))
    resp = client.get(f'/s/{token}/drawings-sheet.png')
    assert resp.status_code == 200
    assert resp.data == _old_compose(list(blobs.values()))


def test_ten_big_pages_hold_at_most_one_original_at_a_time(monkeypatch):
    """큰 그림 10장을 합쳐도 동시에 풀려 있는 원본은 1장 이하다(예전에는 10장을 한꺼번에 들었다)."""
    blobs = [_drawing_png(1600, 1200, seed=i) for i in range(10)]
    real_flatten = share_routes._flatten_image
    live = []
    peak = [0]

    def tracking_flatten(blob):
        image = real_flatten(blob)
        live.append(image)
        peak[0] = max(peak[0], len(live))
        real_close = image.close

        def close():
            if image in live:
                live.remove(image)
            real_close()

        image.close = close
        return image

    monkeypatch.setattr(*patch_target('_flatten_image'), tracking_flatten)
    png, message = share_routes._compose_drawing_sheet(blobs, share_id=1)
    assert message is None and png
    assert peak[0] == 1, f'동시에 풀린 원본 {peak[0]}장'
    assert live == []


# --- 3.2 합본: run_cpu · 줄 서기 · 용량 상한 ------------------------------------------


def test_sheet_compose_goes_through_dedicated_pool(client, db, storage, monkeypatch):
    calls = []

    def spy_run_cpu(name, fn, *args):
        calls.append((name, fn))
        return fn(*args)

    monkeypatch.setattr(*patch_target('run_cpu_dedicated'), spy_run_cpu)
    _, token = _order_with_drawings(['a.png', 'b.png'])
    assert client.get(f'/s/{token}/drawings-sheet.png').status_code == 200
    assert calls == [(share_routes._SHEET_POOL_NAME, share_routes._compose_sheet_job)]


def test_second_sheet_waits_then_gets_503_without_reading_storage(client, db, storage, monkeypatch):
    """다른 합본이 돌고 있으면 줄을 서고, 너무 오래 기다리면 '잠시 후 다시' 503 — R2 도 읽지 않는다."""
    monkeypatch.setattr(*patch_target('_SHEET_WAIT_SECONDS'), 0.05)
    _, token = _order_with_drawings(['a.png'])
    assert share_routes._SHEET_GATE.acquire(timeout=1)  # 앞선 합본 하나가 도는 중
    try:
        resp = client.get(f'/s/{token}/drawings-sheet.png')
    finally:
        share_routes._SHEET_GATE.release()
    assert resp.status_code == 503
    assert '잠시 후 다시' in resp.get_data(as_text=True)
    assert storage.read_keys == []
    # 음성 대조군: 앞선 합본이 끝나면 같은 요청이 통과한다.
    assert client.get(f'/s/{token}/drawings-sheet.png').status_code == 200


def test_sheet_gate_is_released_after_failure(client, db, monkeypatch):
    stub = RecordingR2(lambda key: b'NOT-AN-IMAGE')
    monkeypatch.setattr(*patch_target('get_storage'), lambda: stub)
    _, token = _order_with_drawings(['a.png'])
    assert client.get(f'/s/{token}/drawings-sheet.png').status_code == 503
    assert share_routes._SHEET_GATE.acquire(timeout=0)
    share_routes._SHEET_GATE.release()


def test_sheet_original_bytes_capped_like_zip(client, db, storage, monkeypatch):
    monkeypatch.setattr(*patch_target('sheet_max_total_bytes'), 10)
    _, token = _order_with_drawings(['a.png', 'b.png'])
    resp = client.get(f'/s/{token}/drawings-sheet.png')
    assert resp.status_code == 503
    assert '너무 커서' in resp.get_data(as_text=True)
    assert len(storage.read_keys) == 1  # 넘는 순간 멈춘다(나머지는 받지 않는다)


# --- 요청 한도: 토큰 · 손님 주소 기준 ---------------------------------------------------


def _limit_of(spec):
    return int(spec.split(';')[0].split()[0])


@pytest.fixture
def cheap_sheet(monkeypatch, storage):
    """한도 시험은 요청을 수십 번 보내므로 합치기 자체는 건너뛴다(한도는 그 앞에서 센다)."""
    monkeypatch.setattr(*patch_target('_build_sheet_png'), lambda *a: (b'PNG', None))
    return storage


def test_sheet_token_limit_ignores_cookie_rotation(client, app, db, cheap_sheet):
    limit = _limit_of(rate_limit.DEFAULT_SHARE_SHEET_RATE_LIMIT)
    _, token = _order_with_drawings(['a.png'])
    _, other_token = _order_with_drawings(['a.png'])
    cookie = app.config.get('SESSION_COOKIE_NAME', 'session')
    for n in range(limit):
        client.set_cookie(cookie, f'synthetic-cookie-{n}')
        assert client.get(f'/s/{token}/drawings-sheet.png').status_code == 200, n
    client.set_cookie(cookie, 'synthetic-cookie-fresh')
    assert client.get(f'/s/{token}/drawings-sheet.png').status_code == 429
    # 음성 대조군: 다른 토큰은 따로 센다.
    assert client.get(f'/s/{other_token}/drawings-sheet.png').status_code == 200


def test_sheet_ip_limit_counts_across_tokens(client, db, cheap_sheet):
    limit = _limit_of(rate_limit.DEFAULT_SHARE_SHEET_IP_RATE_LIMIT)
    tokens = [_order_with_drawings(['a.png'])[1] for _ in range(limit // 5 + 2)]
    sent = 0
    for token in tokens:
        for _ in range(5):
            if sent == limit:
                break
            assert client.get(f'/s/{token}/drawings-sheet.png').status_code == 200, sent
            sent += 1
    assert client.get(f'/s/{tokens[-1]}/drawings-sheet.png').status_code == 429
    # 음성 대조군: 다른 손님 주소는 따로 센다.
    other = client.get(f'/s/{tokens[-1]}/drawings-sheet.png',
                       environ_base={'REMOTE_ADDR': '198.51.100.7'})
    assert other.status_code == 200
