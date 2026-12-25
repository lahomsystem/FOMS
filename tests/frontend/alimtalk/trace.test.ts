/** 보낸 기록 칩과 이력 창: 옛 스크립트와 화면 · 요청 · 기다리는 시간이 같은지 본다. */

import { describe, expect, it } from 'vitest';
import { both, CONFIRM, EVENTS, picked, runNew, runOld, same } from './trace_support';

const SENT = { sent_at: '2026-03-05T00:59:30', message_id: 'M1', sent_by: 3, sent_by_name: '홍길동' };
const CHECKED = { ...SENT, channel: 'ATA', channel_checked_at: '2026-03-05T01:00:00' };
const NO_KEY = { ...CHECKED, sent_at: '' };

describe('칩', () => {
  const records: Array<[string, unknown, string]> = [
    ['기록 없음', undefined, '아직 안 보냄'],
    ['빈 기록', {}, '아직 안 보냄'],
    ['기록이 글자', '보냄', '아직 안 보냄'],
    ['카톡', CHECKED, '예약 안내 보냄'],
    ['문자', { ...CHECKED, channel: 'lms' }, '문자로 보냄'],
    ['자동 발송', { ...CHECKED, sent_by: null, sent_by_name: '' }, '자동 발송'],
    ['보낸 사람 이름 모름', { ...CHECKED, sent_by_name: '' }, '예약 안내 보냄'],
    ['실패', { error: 'no_phone' }, '까닭(no_phone)'],
    ['보낸 시각도 있는 실패', { ...CHECKED, error: 'x' }, '발송 실패'],
    ['시각 없음', NO_KEY, '아직 안 보냄'],
  ];
  it.each(records)('예약 안내: %s', async (_name, record, text) => {
    for (const panel of [true, false]) {
      expect((await same({ panel, data: { alimtalk_measurement: record } })).html).toContain(text);
    }
  });

  const shares: Array<[string, unknown, string]> = [
    ['도면', { ...CHECKED, kind: 'drawing', channel: 'alimtalk' }, '도면 링크 알림톡 보냄'],
    ['계약서 문자', { ...CHECKED, kind: 'estimate', channel: 'sms' }, '계약서 링크 문자 보냄'],
    ['둘 다', { ...CHECKED, kind: 'bundle', sent_by_name: '' }, '도면·계약서 링크 알림톡 보냄'],
    ['모르는 종류', { ...CHECKED, kind: 'x' }, '>링크 알림톡 보냄'],
    ['실패', { kind: 'drawing', error: 'blocked' }, '도면 링크 발송 실패'],
  ];
  it.each(shares)('공유 링크: %s', async (_name, record, text) => {
    for (const panel of [true, false]) {
      expect((await same({ panel, data: { alimtalk_share: record } })).html).toContain(text);
    }
  });

  it('공유 링크를 안 보냈으면 공유 칩이 없다', async () => {
    for (const record of [undefined, {}, NO_KEY, 'x']) {
      expect((await same({ data: { alimtalk_share: record } })).html).not.toContain('data-erp-share-trace');
    }
  });

  it('까닭을 글로 바꾸는 함수가 없으면 받은 값을 그대로 보인다', async () => {
    expect((await same({ reasons: false, data: { alimtalk_measurement: { error: 'no_phone' } } })).html).toContain('no_phone');
  });

  const times: Array<[string, string]> = [
    ['2026-03-04T15:30:00', '03-05 00:30'],
    ['2026-03-04 15:30:00', '03-04 15:30'],
    ['2026-03-04 15:30', '03-04 15:30'],
    ['2026-03-04 15:30:00.123456', '03-04 15:30'],
    ['2026-03-04T15:30:00Z', '03-05 00:30'],
    ['2026-03-04T15:30:00+09:00', '03-04 15:30'],
    ['2026-03-04T15:30:00+0900', '03-04 15:30'],
  ];
  it.each(times)('시각 %s 는 한국 시각 %s', async (sent, shown) => {
    expect((await same({ data: { alimtalk_measurement: { ...CHECKED, sent_at: sent } } })).html).toContain(shown);
  });

  it('읽을 수 없는 시각은 빼고 그린다', async () => {
    expect((await same({ data: { alimtalk_measurement: { ...CHECKED, sent_at: '어제' } } })).html).not.toContain('__when');
  });

  it('칩 자리가 없는 화면에서도 다시 그리라고 알린다', async () => {
    const { log } = await same({ slots: false, data: { alimtalk_measurement: CHECKED } });
    expect(picked(log, '다시 그림 알림')).toHaveLength(1);
  });

  it('주문 내용이 없거나 이상해도 안 보낸 것으로 그린다', async () => {
    for (const data of [undefined, null, '글자']) expect((await same({ data })).html).toContain('아직 안 보냄');
  });
});

describe('카톡인지 문자인지 묻기', () => {
  const answer = (data: unknown) => ({ [CONFIRM]: () => ({ success: true, data }) });

  it('보낸 지 1분이 되는 때에 한 번만 묻고 칩을 고친다', async () => {
    const { log, html } = await same({ data: { alimtalk_measurement: SENT }, replies: answer({ checked: true, channel: 'SMS' }) }, async (page) => {
      await page.wait(29_999);
      page.log.push(['아직']);
      await page.wait(1);
      await page.wait(600_000);
    });
    expect(log.findIndex((item) => (item as unknown[])[0] === '아직')).toBeLessThan(log.findIndex((item) => (item as unknown[])[0] === '요청'));
    expect(picked(log, '요청')).toEqual([[30_000, CONFIRM, { method: 'POST', credentials: 'same-origin' }]]);
    expect(html).toContain('문자로 보냄');
  });

  it('오래전에 보냈으면 바로, 시각을 모르면 1분 뒤에 묻는다', async () => {
    const asked = async (sent: string): Promise<unknown> => picked((await same(
      { data: { alimtalk_measurement: { ...SENT, sent_at: sent } }, replies: answer({ checked: true }) },
      async (page) => { await page.wait(0); await page.wait(60_000); },
    )).log, '요청').map(([at]) => at);
    expect(await asked('2026-03-01T00:00:00')).toEqual([0]);
    expect(await asked('어제')).toEqual([60_000]);
  });

  it('물을 것이 없으면 묻지 않는다', async () => {
    for (const record of [CHECKED, { ...SENT, message_id: '' }, { ...SENT, error: 'x' }, null]) {
      const { log } = await same({ data: { alimtalk_measurement: record } }, (page) => page.wait(600_000));
      expect(picked(log, '요청')).toEqual([]);
    }
  });

  it('주문 번호가 없으면 묻지 않고, 칩 자리에 적힌 번호는 쓴다', async () => {
    const data = { alimtalk_measurement: SENT };
    const later = { data, replies: answer({ checked: true, channel: 'ATA' }) };
    expect(picked((await same({ ...later, orderId: undefined }, (page) => page.wait(60_000))).log, '요청')).toEqual([]);
    expect(picked((await same({ ...later, orderId: 0, slotOrder: '7' }, (page) => page.wait(60_000))).log, '요청')).toHaveLength(1);
  });

  it.each<[string, () => unknown]>([
    ['너무 이르다는 답', () => ({ success: true, data: { checked: false } })],
    ['실패 답', () => ({ success: false })],
    ['빈 답', () => null],
    ['JSON 이 아닌 답', () => undefined],
    ['끊긴 연결', () => { throw new TypeError('Failed to fetch'); }],
  ])('%s이면 칩을 그대로 두고, 다음에 다시 묻는다', async (_name, reply) => {
    const { log } = await same({ data: { alimtalk_measurement: SENT }, replies: { [CONFIRM]: reply } }, async (page) => {
      await page.wait(30_000);
      await page.tell('foms:erp-structured-loaded');
      await page.wait(0);
    });
    expect(picked(log, '요청')).toHaveLength(2);
  });

  it('답을 기다리는 동안에는 또 묻지 않고, 그사이 기록이 없어지면 그리지 않는다', async () => {
    let done: (body: unknown) => void = () => undefined;
    const reply = () => new Promise((resolve) => { done = resolve; });
    const { log, html } = await same({ data: { alimtalk_measurement: SENT }, replies: { [CONFIRM]: reply } }, async (page) => {
      await page.wait(30_000);
      await page.tell('foms:erp-structured-loaded');
      await page.wait(0);
      page.setData({});
      done({ success: true, data: { checked: true, channel: 'SMS' } });
      await page.wait(0);
    });
    expect(picked(log, '요청')).toHaveLength(1);
    expect(html).not.toContain('문자로 보냄');
  });
});

describe('알림을 받으면', () => {
  it('방금 보낸 기록으로 칩을 고치고 그때부터 1분을 잰다', async () => {
    const { log, html } = await same({ data: { alimtalk_measurement: SENT } }, async (page) => {
      await page.wait(10_000);
      await page.tell('foms:alimtalk-trace-update', { record: { ...SENT, sent_at: '2026-03-05T01:00:10', sent_by_name: '김철수' } });
      await page.wait(60_000);
    });
    expect(picked(log, '요청').map(([at]) => at)).toEqual([70_000]);
    expect(html).toContain('김철수');
  });

  it('빈 기록이 오면 지우고, 주문 내용이 없던 화면에는 새로 담는다', async () => {
    for (const name of ['foms:alimtalk-trace-update', 'foms:share-trace-update']) {
      for (const data of [undefined, { alimtalk_measurement: CHECKED, alimtalk_share: { ...CHECKED, kind: 'drawing' } }]) {
        for (const detail of [undefined, { record: null }, { record: { ...CHECKED, kind: 'estimate' } }]) {
          await same({ data }, (page) => page.tell(name, detail));
        }
      }
    }
  });

  it('주문 내용이 늦게 와도 다시 그린다', async () => {
    const { html } = await same({}, async (page) => {
      page.setData({ alimtalk_measurement: CHECKED });
      await page.tell('foms:erp-structured-loaded');
    });
    expect(html).toContain('예약 안내 보냄');
  });

  it('화면을 읽는 중이면 다 읽은 뒤에 그린다', async () => {
    const { log } = await same({ loading: true, data: { alimtalk_measurement: SENT } }, async (page) => {
      page.log.push(['다 읽음']);
      await page.tell('DOMContentLoaded');
    });
    expect(log.map((item) => (item as unknown[])[0])).toEqual(['다 읽음', '다시 그림 알림']);
  });

  it('옛 이름으로 부르면 다시 그린다', async () => {
    const { log } = await same({ data: {} }, (page) => page.call('erpAlimtalkTraceRender'));
    expect(picked(log, '다시 그림 알림')).toHaveLength(2);
  });
});

describe('이력 창', () => {
  const at = '2026-03-04 15:30:00';
  const list = (events: unknown) => ({ [EVENTS]: () => ({ success: true, events }) });
  const open = (page: { click(selector: string): Promise<void> }): Promise<void> => page.click('#icon');

  it('종류마다 제목과 성패를 보인다', async () => {
    const event = (event_type: string, payload?: unknown, more: object = {}) => ({ event_type, payload, created_at: at, created_by_name: '이영희', ...more });
    const { log, html } = await same({ data: {}, replies: list([
      event('ALIMTALK_SENT', {}), event('ALIMTALK_SENT', null, { created_by_name: null }), event('ALIMTALK_FAILED', { error: 'no_phone' }), event('ALIMTALK_FAILED'),
      event('SHARE_ALIMTALK', { status: 'sent', kind: 'drawing' }), event('SHARE_SMS', { status: 'failed', kind: 'estimate', error: 'blocked' }),
      event('SHARE_SMS', { status: 'in_flight', kind: 'x' }), event('SHARE_ALIMTALK', '글자'),
      event('CHANNELTALK_PUSH', { push_kind: 'drawing' }), event('CHANNELTALK_PUSH', { push_kind: 'x', is_resend: true }),
      event('CHANNELTALK_PUSH', undefined, { created_at: '알 수 없음' }), event('ALIMTALK_SENT', {}, { created_at: null }),
    ]) }, open);
    expect(picked(log, '요청')).toEqual([[0, EVENTS, { credentials: 'same-origin' }]]);
    expect(picked(log, '창 열기')).toEqual([['erpAlimtalkTraceModal']]);
    expect(picked(log, '누름')).toEqual([['icon', true]]);
    for (const text of ['12건', '까닭(no_phone)', '발송 진행 중 기록', '공유 링크 · 문자', '발주 PUSH', 'PUSH · 다시 보냄', '알 수 없음', '자동 발송']) expect(html).toContain(text);
  });

  it('이력에 없는 PUSH 를 주문에 남은 기록으로 채우고 새것부터 늘어놓는다', async () => {
    const data = {
      channeltalk_push: { sent_at: '2026-03-04T01:00:00', change_log: [{ by: '홍길동' }, { by: '김철수' }] },
      channeltalk_push_drawing: { sent_at: '2026-03-04T02:00:00', is_modified: true, change_log: [null] },
      channeltalk_push_measure_room: { sent_at: '2026-03-04T03:00:00' },
      channeltalk_push_estimate: { sent_at: '' },
      channeltalk_push_drawing_room: '글자',
      channeltalk_push_as: { sent_at: '어제', change_log: [] },
    };
    const events = [
      { event_type: 'ALIMTALK_SENT', created_at: '2026-03-04 10:30:00' },
      { event_type: 'CHANNELTALK_PUSH', payload: { push_kind: 'measure_room' }, created_at: '2026-03-04 12:00:00', created_by_name: '이영희' },
    ];
    const { html } = await same({ data, replies: list(events) }, open);
    const kinds = Array.from(html.matchAll(/__kind">([^<]*)</g), ([, kind]) => kind);
    expect(kinds).toEqual(['실측 PUSH', '발주 PUSH · 다시 보냄', '실측 예약 안내', '영발 PUSH', 'AS PUSH']);
    expect(html).toContain('김철수');
    expect(html).toContain('보낸 사람 기록 없음');
    await same({ data, replies: list([]) }, open);
  });

  it('주문 내용이 없으면 받은 차례대로 보인다', async () => {
    await same({ replies: list([{ event_type: 'ALIMTALK_SENT', created_at: '2026-03-01 10:00:00' }, { event_type: 'ALIMTALK_SENT', created_at: at }]) }, open);
  });

  it('보낸 것이 없으면 없다고 알린다', async () => {
    for (const events of [[], undefined, '글자']) {
      expect((await same({ data: {}, replies: list(events) }, open)).html).toContain('아직 보낸 기록이 없습니다.');
    }
  });

  it('못 받으면 다시 해 보라고 알리고, 다시 열면 새로 채운다', async () => {
    for (const body of [null, { success: false }, { success: 1 }, undefined]) {
      expect((await same({ data: {}, replies: { [EVENTS]: () => body } }, open)).html).toContain('이력을 불러오지 못했습니다.');
    }
    const { html } = await same({ data: {} }, async (page) => { await open(page); await open(page); });
    expect(html.match(/이력을 불러오지 못했습니다/g)).toHaveLength(1);
  });

  it('다시 열었는데 못 받으면 앞에 보이던 건수를 지운다', async () => {
    let asked = 0;
    const once = (): unknown => { asked += 1; return asked % 2 ? { success: true, events: [{ event_type: 'ALIMTALK_SENT', created_at: at }] } : null; };
    const { html } = await same({ data: {}, replies: { [EVENTS]: once } }, async (page) => { await open(page); await open(page); });
    expect(html).toContain('이력을 불러오지 못했습니다.');
    expect(html).not.toContain('1건');
  });

  it('저장하지 않은 주문이면 묻지 않는다', async () => {
    const { log, html } = await same({ orderId: undefined, data: {} }, open);
    expect(picked(log, '요청')).toEqual([]);
    expect(html).toContain('아직 저장되지 않은 주문입니다.');
  });

  it('칩을 누르거나 옛 이름으로 불러도 열린다', async () => {
    const { log } = await same({ data: {}, replies: list([]) }, async (page) => {
      await page.click('#wide .erp-alimtalk-trace');
      await page.call('erpOpenAlimtalkTracePanel');
    });
    expect(picked(log, '창 열기')).toHaveLength(2);
  });

  it('창이나 bootstrap 이 없으면 열지 않고, 다른 것을 누르면 아무 일도 없다', async () => {
    for (const now of [{ panel: false }, { bootstrap: false }]) {
      const { log } = await same({ data: {}, ...now }, open);
      expect([picked(log, '창 열기'), picked(log, '요청')]).toEqual([[], []]);
    }
    expect(picked((await same({ data: {} }, (page) => page.click('#other'))).log, '누름')).toEqual([['other', false]]);
  });
});

it('옛것과 새것이 한 화면에서 이어 돌아도 한 번만 움직인다', async () => {
  for (const runs of [[runOld, runNew], [runNew, runOld], [runNew, runNew]]) {
    const { log } = await both(runs, { data: { alimtalk_measurement: SENT } }, async (page) => {
      await page.click('#open');
      await page.wait(30_000);
    });
    expect(picked(log, '창 열기')).toHaveLength(1);
    expect(picked(log, '요청')).toHaveLength(2);
  }
});
