"""로그인 세션 없이 도면+계약서 알림톡 보내기(share_bundle_send) 시험.

벤더는 ``kakao_alimtalk._solapi_send`` 스텁이다(네트워크 0). 요청 컨텍스트 없이 함수를 직접 부른다.
"""
import datetime

import pytest

from db import db_session
from foms.api import share_bundle_send as bundle
from foms.services import kakao_alimtalk as ka
from models import (DomainSideEffectOutbox, Order, OrderEvent, OrderShareToken)

_SD = {
    'parties': {'customer': {'name': '임다슬', 'phone': '010-2473-6730'}},
    'items': [{'product_name': '무몰딩 여닫이', 'quantity': 1, 'price': 100000}],
}

_ENV_KEYS = ('SOLAPI_PF_ID_LAHOM', 'SOLAPI_PF_ID_HAUD',
             'SOLAPI_TEMPLATE_SHARE_ID_LAHOM', 'SOLAPI_TEMPLATE_SHARE_ID_HAUD',
             'SOLAPI_TEMPLATE_SHARE_BOTH_ID_LAHOM', 'SOLAPI_TEMPLATE_SHARE_BOTH_ID_HAUD',
             'SOLAPI_TEMPLATE_SHARE_CONSULT_ID_LAHOM', 'SOLAPI_TEMPLATE_SHARE_CONSULT_ID_HAUD',
             'SOLAPI_SENDER_PHONE_LAHOM', 'SOLAPI_SENDER_PHONE_HAUD', 'SOLAPI_SENDER_PHONE')


def _mk_order(**kwargs) -> Order:
    fields = dict(
        received_date=datetime.date(2026, 12, 6), customer_name='임다슬', phone='010-2473-6730',
        address='Seoul', product='가구', status='ERPORDER', is_erp_order=True,
        structured_data=dict(_SD))
    fields.update(kwargs)
    order = Order(**fields)
    db_session.add(order)
    db_session.commit()
    return order


@pytest.fixture
def db(app):
    yield db_session
    db_session.rollback()


@pytest.fixture(autouse=True)
def _current_marker_m1(monkeypatch):
    """시험 주문엔 넘김 이력이 없다 — 지금 넘기기 표지를 예약 기본값 'm1' 로 맞춘다(바뀜 시험은 따로 덮어쓴다)."""
    from foms.services.orders import regional_auto_share as ras
    monkeypatch.setattr(ras, 'current_transfer_marker', lambda o: 'm1')


@pytest.fixture
def ata_stub(monkeypatch):
    calls = []

    def _fake(**kwargs):
        calls.append(kwargs)
        return 'ATA-1'

    monkeypatch.setattr(ka, '_solapi_send', _fake)
    for name in _ENV_KEYS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv('SOLAPI_PF_ID_HAUD', 'PF-HAUD')
    monkeypatch.setenv('SOLAPI_TEMPLATE_SHARE_ID_HAUD', 'TPL-HAUD')
    monkeypatch.setenv('SOLAPI_TEMPLATE_SHARE_CONSULT_ID_HAUD', 'TPL-CONSULT')
    monkeypatch.setenv('SOLAPI_SENDER_PHONE_HAUD', '15660703')
    return calls


def _events(order_id):
    return (db_session.query(OrderEvent)
            .filter(OrderEvent.order_id == order_id, OrderEvent.event_type == 'SHARE_ALIMTALK')
            .order_by(OrderEvent.id).all())


def test_session_less_send_creates_bundle_token_and_auto_event(db, ata_stub):
    order = _mk_order()
    res = bundle.send_bundle_alimtalk(order.id, actor_user_id=None, trigger='drawing_transfer')
    assert res['ok'] is True and res['status'] == 'sent' and res['error'] is None
    assert len(ata_stub) == 1 and ata_stub[0]['template_id'] == 'TPL-CONSULT'
    assert ata_stub[0].get('disable_sms') is True
    tokens = db_session.query(OrderShareToken).filter(OrderShareToken.order_id == order.id).all()
    assert [t.kind for t in tokens] == ['bundle']
    events = _events(order.id)
    assert len(events) == 1 and events[0].id == res['event_id']
    payload = events[0].payload
    assert payload['status'] == 'sent' and payload['kind'] == 'bundle'
    assert payload['auto'] == {'trigger': 'drawing_transfer'}
    assert payload['sent_by'] is None
    assert 'round' in payload and 'round_at' in payload


def test_manual_trigger_has_no_auto_tag(db, ata_stub):
    order = _mk_order()
    res = bundle.send_bundle_alimtalk(order.id, actor_user_id=None, trigger='manual')
    assert res['ok'] is True
    assert 'auto' not in _events(order.id)[0].payload


def test_vendor_failure_recorded_as_failed(db, ata_stub, monkeypatch):
    def _boom(**kwargs):
        raise RuntimeError('vendor down')

    monkeypatch.setattr(ka, '_solapi_send', _boom)
    order = _mk_order()
    res = bundle.send_bundle_alimtalk(order.id, actor_user_id=None, trigger='admin_ask')
    assert res['ok'] is False and res['status'] == 'failed' and res['error']
    assert _events(order.id)[0].payload['status'] == 'failed'


def test_partner_order_is_refused_without_sending(db, ata_stub):
    order = _mk_order(structured_data={**_SD, 'source': 'PARTNER'})
    res = bundle.send_bundle_alimtalk(order.id, actor_user_id=None, trigger='drawing_transfer')
    assert res['ok'] is False and res['status'] == 'skipped'
    assert res['error'] == ka.PARTNER_ORDER_REASON and res['event_id'] is None
    assert 'error_label' in res
    assert ata_stub == [] and _events(order.id) == []
    assert db_session.query(OrderShareToken).filter(OrderShareToken.order_id == order.id).count() == 0


def test_missing_order_phone_and_config_return_codes(db, ata_stub, monkeypatch):
    assert bundle.send_bundle_alimtalk(99999999, actor_user_id=None,
                                       trigger='manual')['error'] == 'order_not_found'
    no_phone = _mk_order(structured_data={'parties': {'customer': {'name': '무번호'}}}, phone='')
    res = bundle.send_bundle_alimtalk(no_phone.id, actor_user_id=None, trigger='manual')
    assert res['ok'] is False and res['status'] == 'skipped' and res['error'] == 'no_valid_phone'
    monkeypatch.delenv('SOLAPI_PF_ID_HAUD')
    order = _mk_order()
    res = bundle.send_bundle_alimtalk(order.id, actor_user_id=None, trigger='manual')
    assert res['error'] == 'not_configured'
    assert ata_stub == []


def test_enqueue_auto_send_is_once_per_round(db):
    order = _mk_order()
    assert bundle.enqueue_auto_bundle_send(db_session, order, round=1, transfer_count=1,
                                           trigger='drawing_transfer', transfer_marker='m1') is True
    db_session.commit()
    assert bundle.enqueue_auto_bundle_send(db_session, order, round=1, transfer_count=1,
                                           trigger='drawing_transfer', transfer_marker='m1') is False
    db_session.commit()
    rows = (db_session.query(DomainSideEffectOutbox)
            .filter(DomainSideEffectOutbox.effect_type == bundle.AUTO_EFFECT_TYPE).all())
    assert len(rows) == 1
    assert rows[0].dedupe_key == f'regional_auto_share:{order.id}:r1:m1'
    assert rows[0].payload['trigger'] == 'drawing_transfer'
    # 다른 회차는 따로 예약된다.
    assert bundle.enqueue_auto_bundle_send(db_session, order, round=2, transfer_count=1,
                                           trigger='drawing_transfer', transfer_marker='m1') is True
    # 같은 r1 이라도 넘기기를 취소하고 다시 넘기면(표지가 다르면) 따로 예약된다.
    assert bundle.enqueue_auto_bundle_send(db_session, order, round=1, transfer_count=1,
                                           trigger='drawing_transfer', transfer_marker='m2') is True
    assert db_session.query(DomainSideEffectOutbox).filter(
        DomainSideEffectOutbox.dedupe_key == f'regional_auto_share:{order.id}:r1:m2').one().payload[
        'transfer_marker'] == 'm2'


def test_worker_handler_sends_and_notifies_on_failure(db, ata_stub, monkeypatch):
    _switch_on()
    order = _mk_order(is_regional=True)
    assert bundle.enqueue_auto_bundle_send(db_session, order, round=1, transfer_count=1,
                                           trigger='drawing_transfer', transfer_marker='m1')
    db_session.commit()
    row = (db_session.query(DomainSideEffectOutbox)
           .filter(DomainSideEffectOutbox.effect_type == bundle.AUTO_EFFECT_TYPE).one())
    bundle.handle_regional_auto_share(row)
    assert len(ata_stub) == 1
    assert _events(order.id)[0].payload['auto'] == {'trigger': 'drawing_transfer'}

    # 실패(번호 없음)면 관리자 알림 함수가 오류 코드와 함께 불린다 — 재시도용 예외는 올리지 않는다.
    import sys
    import types
    seen = []
    fake = types.ModuleType('foms.services.orders.regional_auto_share')
    fake.notify_admin_send_failed = lambda s, o, code: seen.append((o.id, code))
    fake.is_enabled = lambda s: True
    fake.error_label = lambda c: '라벨-' + str(c)
    monkeypatch.setitem(sys.modules, 'foms.services.orders.regional_auto_share', fake)
    no_phone = _mk_order(structured_data={'parties': {'customer': {'name': '무번호'}}}, phone='',
                         is_regional=True)
    bundle.enqueue_auto_bundle_send(db_session, no_phone, round=1, transfer_count=1,
                                    trigger='drawing_transfer', transfer_marker='m1')
    db_session.commit()
    row2 = (db_session.query(DomainSideEffectOutbox)
            .filter(DomainSideEffectOutbox.effect_type == bundle.AUTO_EFFECT_TYPE,
                    DomainSideEffectOutbox.dedupe_key == f'regional_auto_share:{no_phone.id}:r1:m1').one())
    bundle.handle_regional_auto_share(row2)
    assert seen == [(no_phone.id, 'no_valid_phone')]
    # 번호가 없어도 자동 발송이면 실패 이벤트가 남아 대시보드에 빨간 배지가 뜬다(결함 3).
    ev = _events(no_phone.id)
    assert len(ev) == 1 and ev[0].payload['status'] == 'failed'
    assert ev[0].payload['error'] == 'no_valid_phone' and ev[0].payload['kind'] == 'bundle'
    assert ev[0].payload['auto'] == {'trigger': 'drawing_transfer'}


def _switch_on():
    from models import SystemSetting
    from foms.services.orders import regional_auto_share as ras
    db_session.merge(SystemSetting(setting_key=ras.SETTING_KEY, setting_value={'enabled': True}))
    db_session.commit()


def _book(order, marker='m1', trigger='drawing_transfer'):
    assert bundle.enqueue_auto_bundle_send(db_session, order, round=1, transfer_count=1,
                                           trigger=trigger, transfer_marker=marker)
    db_session.commit()
    return (db_session.query(DomainSideEffectOutbox)
            .filter(DomainSideEffectOutbox.effect_type == bundle.AUTO_EFFECT_TYPE,
                    DomainSideEffectOutbox.dedupe_key == f'regional_auto_share:{order.id}:r1:{marker}').one())


@pytest.fixture
def notified(monkeypatch):
    from foms.services.orders import regional_auto_share as ras
    seen = []
    monkeypatch.setattr(ras, 'notify_admin_send_failed', lambda s, o, code: seen.append(code))
    return seen


def test_early_failures_leave_failed_event_only_for_auto_triggers(db, ata_stub, monkeypatch):
    no_phone = _mk_order(structured_data={'parties': {'customer': {'name': 'x'}}}, phone='')
    res = bundle.send_bundle_alimtalk(no_phone.id, actor_user_id=None, trigger='admin_ask')
    assert res['error'] == 'no_valid_phone' and res['error_label'] and res['event_id']
    assert _events(no_phone.id)[0].payload['status'] == 'failed'
    manual = _mk_order(structured_data={'parties': {'customer': {'name': 'x'}}}, phone='')
    bundle.send_bundle_alimtalk(manual.id, actor_user_id=None, trigger='manual')
    assert _events(manual.id) == []
    monkeypatch.delenv('SOLAPI_PF_ID_HAUD')
    order = _mk_order()
    res = bundle.send_bundle_alimtalk(order.id, actor_user_id=None, trigger='drawing_transfer')
    assert res['error'] == 'not_configured'
    ev = _events(order.id)[0].payload
    assert ev['status'] == 'failed' and ev['error'] == 'not_configured' and ev['phone_tail'] == '6730'
    partner = _mk_order(structured_data={**_SD, 'source': 'PARTNER'})
    bundle.send_bundle_alimtalk(partner.id, actor_user_id=None, trigger='drawing_transfer')
    assert _events(partner.id) == []


def test_worker_skips_when_switch_off_or_not_regional(db, ata_stub, notified):
    order = _mk_order(is_regional=True)
    bundle.handle_regional_auto_share(_book(order))  # 스위치 꺼짐
    _switch_on()
    plain = _mk_order()
    bundle.handle_regional_auto_share(_book(plain))  # 지방 아님
    partner = _mk_order(is_regional=True, structured_data={**_SD, 'source': 'PARTNER'})
    bundle.handle_regional_auto_share(_book(partner))
    assert ata_stub == [] and notified == []
    assert _events(order.id) == [] and _events(plain.id) == [] and _events(partner.id) == []


def test_worker_skips_when_already_sent_directly(db, ata_stub, notified):
    _switch_on()
    order = _mk_order(is_regional=True)
    bundle.send_bundle_alimtalk(order.id, actor_user_id=None, trigger='manual')
    assert len(ata_stub) == 1
    bundle.handle_regional_auto_share(_book(order))
    assert len(ata_stub) == 1 and notified == []


def test_worker_skips_when_transfer_marker_changed(db, ata_stub, notified, monkeypatch):
    from foms.services.orders import regional_auto_share as ras
    _switch_on()
    order = _mk_order(is_regional=True)
    row = _book(order, marker='old')
    monkeypatch.setattr(ras, 'current_transfer_marker', lambda o: 'new', raising=False)
    bundle.handle_regional_auto_share(row)
    assert ata_stub == [] and notified == [] and _events(order.id) == []
    row2 = _book(order, marker='new')
    bundle.handle_regional_auto_share(row2)
    assert len(ata_stub) == 1


def test_worker_rerun_does_not_resend_and_marks_stuck_in_flight(db, ata_stub, notified):
    _switch_on()
    order = _mk_order(is_regional=True)
    row = _book(order)
    bundle.handle_regional_auto_share(row)
    assert len(ata_stub) == 1
    assert _events(order.id)[0].payload['outbox_id'] == row.id
    bundle.handle_regional_auto_share(row)  # 임대가 풀려 다시 돈 경우
    assert len(ata_stub) == 1 and notified == []
    # 벤더 호출 뒤 죽어 in_flight 만 남은 경우
    order2 = _mk_order(is_regional=True)
    row2 = _book(order2)
    ev = OrderEvent(order_id=order2.id, event_type='SHARE_ALIMTALK',
                    payload={'kind': 'bundle', 'status': 'in_flight', 'outbox_id': row2.id})
    db_session.add(ev)
    db_session.commit()
    bundle.handle_regional_auto_share(row2)
    assert len(ata_stub) == 1 and notified == ['unknown_after_crash']
    db_session.refresh(ev)
    assert ev.payload['status'] == 'failed' and ev.payload['error'] == 'unknown_after_crash'


def test_record_failure_after_vendor_send_is_ok_with_record_error(db, ata_stub, notified, monkeypatch):
    _switch_on()
    order = _mk_order(is_regional=True)

    def _boom(*a, **k):
        raise RuntimeError('history broke')

    monkeypatch.setattr(ka, 'record_share_history', _boom)
    res = bundle.send_bundle_alimtalk(order.id, actor_user_id=None, trigger='admin_ask')
    assert res['ok'] is True and res['status'] == 'sent' and res['record_error'] is True
    assert len(ata_stub) == 1
    assert _events(order.id)[0].payload['status'] == 'sent'
    row = _book(_mk_order(is_regional=True))
    bundle.handle_regional_auto_share(row)
    assert notified == []


def test_send_commits_once_before_vendor_call(db, ata_stub, monkeypatch):
    """관리자 라우트의 주문 행 잠금이 in_flight 선점까지 이어지도록, 벤더 호출 전 commit 은 한 번뿐이다."""
    order = _mk_order(is_regional=True)
    order_id = int(order.id)
    real_commit = db_session.commit
    commits = []

    def _counting_commit():
        commits.append(1)
        return real_commit()

    monkeypatch.setattr(db_session, 'commit', _counting_commit)
    seen = []
    real_fake = ka._solapi_send

    def _vendor(**kwargs):
        seen.append(len(commits))
        return real_fake(**kwargs)

    monkeypatch.setattr(ka, '_solapi_send', _vendor)
    result = bundle.send_bundle_alimtalk(order_id, actor_user_id=None, trigger='admin_ask')
    assert result['ok'] is True
    assert seen == [1]


def test_snapshot_too_large_leaves_failed_event_for_auto_only(db, ata_stub, monkeypatch):
    from foms.services import order_share as share_service

    def _big(*a, **k):
        raise share_service.SnapshotTooLargeError('too big')

    monkeypatch.setattr(share_service, 'build_estimate_snapshot', _big)
    auto = _mk_order(is_regional=True)
    res = bundle.send_bundle_alimtalk(auto.id, actor_user_id=None, trigger='admin_ask')
    assert res['error'] == 'snapshot_too_large' and res['event_id']
    ev = _events(auto.id)[0].payload
    assert ev['status'] == 'failed' and ev['error'] == 'snapshot_too_large'
    manual = _mk_order(is_regional=True)
    bundle.send_bundle_alimtalk(manual.id, actor_user_id=None, trigger='manual')
    assert _events(manual.id) == []


def test_worker_exception_leaves_failed_event(db, ata_stub, monkeypatch):
    _switch_on()
    row = _book(_mk_order(is_regional=True))
    order_id = int(row.payload['order_id'])

    def _boom(*a, **k):
        raise RuntimeError('boom')

    monkeypatch.setattr(bundle, 'send_bundle_alimtalk', _boom)
    bundle.handle_regional_auto_share(row)
    events = _events(order_id)
    assert events and events[-1].payload['status'] == 'failed' and events[-1].payload['error'] == 'send_exception'


def test_record_failure_keeps_outbox_done_after_rollback(db, ata_stub, monkeypatch):
    """보낸 뒤 기록이 깨져 rollback 해도 sync_only 아웃박스 행은 DONE 으로 다시 표시된다."""
    order = _mk_order(is_regional=True)

    def _boom(*a, **k):
        raise RuntimeError('history broke')

    monkeypatch.setattr(ka, 'record_share_history', _boom)
    res = bundle.send_bundle_alimtalk(order.id, actor_user_id=None, trigger='admin_ask')
    assert res['record_error'] is True
    db_session.expire_all()
    rows = (db_session.query(DomainSideEffectOutbox)
            .filter(DomainSideEffectOutbox.effect_type == 'SHARE_ALIMTALK').all())
    assert rows and all(r.status == 'DONE' for r in rows)
