/** 휴대폰 목록의 체크 · 접기 · 탭 · 밀기가 옛 화면과 똑같이 움직이는지 본다. */
import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { $, click, press, visit, type Visit } from './glance-page';

beforeEach(() => {
  vi.useFakeTimers({ now: new Date('2026-12-25T09:00:00+09:00') });
});
afterEach(() => {
  vi.useRealTimers();
});

/** 옛것과 새것이 같은지 보고, 새것이 남긴 기록을 돌려준다. */
async function same(what: Visit): Promise<string[]> {
  const old = await visit('옛', what);
  const now = await visit('새', what);
  expect(now).toEqual(old);
  return now;
}

const CHECK_1 = '[data-meas-visit-toggle="1"]';
/** 서버의 답을 받아 화면을 다 고칠 때까지 기다린다. 시계는 가지 않는다. */
const settle = async (): Promise<void> => {
  for (let turn = 0; turn < 10; turn += 1) await vi.advanceTimersByTimeAsync(0);
};
const answers = (body: unknown, status = 200) => () => Promise.resolve(new Response(JSON.stringify(body), { status }));
const looks = (text: string) => () => {
  expect($('[data-meas-glance]').innerHTML).toContain(text);
};

test('체크를 누르면 저장하고 숫자를 모두 고친다', async () => {
  const log = await same({
    answer: answers({ success: true, data: { done: true } }),
    steps: [() => { click(`${CHECK_1} i`); }, () => { click(CHECK_1); }, settle, looks('5곳 · 실측 2 · 넘김 2')],
  });
  expect(log.filter((line) => line.startsWith('fetch'))).toEqual([
    'fetch ["/api/orders/1/measurement-visit",{"method":"POST","headers":{"Content-Type":"application/json"},"body":"{\\"date\\":\\"2026-12-25\\",\\"done\\":true}"}]',
  ]);
  expect(log).toContain('체크 신호 {"orderId":"1","done":true}');
  expect(log).toContain('받아 둔 화면 버림 []');
});

test('서버가 다르게 저장했으면 서버를 따른다', async () => {
  await same({ answer: answers({ success: true, data: { done: false } }), steps: [() => { click(CHECK_1); }, settle, looks('실측 1 ·')] });
});

test.each([
  ['끊김', undefined],
  ['거절', answers({ success: false, error: '권한 없음' }, 403)],
  ['성공이 아닌 답', answers({ success: false })],
  ['글이 아닌 답', () => Promise.resolve(new Response('<html>', { status: 500 }))],
])('체크를 저장하지 못하면 되돌리고 4초 동안 알린다: %s', async (_name, answer) => {
  await same({
    answer,
    steps: [
      () => { click(CHECK_1); }, settle, looks('체크를 저장하지 못했어요. 다시 눌러 주세요'),
      () => vi.advanceTimersByTimeAsync(3000), () => { click(CHECK_1); }, settle,
      () => vi.advanceTimersByTimeAsync(3000), () => { expect($('[data-meas-glance-msg]').hidden).toBe(false); },
      () => vi.advanceTimersByTimeAsync(1000), () => { expect($('[data-meas-glance-msg]').hidden).toBe(true); },
    ],
  });
});

test('아래 창이 열려 있으면 저장하지 못한 것을 알림으로 보인다', async () => {
  const log = await same({ steps: [() => { click('[data-meas-glance-go="1"]'); }, () => { click('[data-meas-sheet-check]'); }, settle] });
  expect(log).toContain('알림 ["체크를 저장하지 못했어요. 다시 눌러 주세요"]');
});

test('누를 수 없는 체크와 전화는 건드리지 않는다', async () => {
  const log = await same({ steps: [() => { click('[data-meas-visit-toggle="4"]'); }, () => { click('.call'); }] });
  expect(log.some((line) => line.startsWith('fetch'))).toBe(false);
});

test('묶음을 하나씩 · 모두 접고 편다', async () => {
  const tog = '[data-meas-glance-grp="김철수"] [data-meas-glance-tog]';
  await same({
    steps: [
      () => { click(tog); }, () => { click('[data-meas-glance-tog]'); }, looks('open-count="">2<'),
      () => { click('[data-meas-glance-all]'); }, looks('모두 접기'), () => { click('[data-meas-glance-all-label]'); }, looks('모두 펼치기'),
      () => { click('[data-meas-glance-tab="김철수"]'); }, () => { click(tog); },
    ],
  });
});

test('탭을 누르거나 화살표로 옮기면 그 담당자만 보이고 주소에 남는다', async () => {
  const log = await same({
    url: '/erp/measurement?date=2026-12-25#x',
    steps: [
      () => { click('[data-meas-glance-tab="김철수"]'); }, () => { press('#tab-2', 'ArrowRight'); }, () => { press('#tab-0', 'ArrowLeft'); },
      () => { press('#tab-2', 'Home'); }, () => { press('#tab-0', 'End'); }, () => { press('#tab-2', 'a'); }, () => { press('#top', 'Home'); },
    ],
  });
  expect(log.filter((line) => line.startsWith('주소 알림'))).toHaveLength(5);
  expect(log[log.length - 1]).toContain('?date=2026-12-25&mgr=');
});

test('탭이 붙어 있을 때 바꾸면 목록 맨 위로 올린다', async () => {
  const log = await same({
    steps: [() => {
      vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
        return { top: this.matches('[data-meas-glance-list]') ? -200 : 50 } as DOMRect;
      });
      vi.spyOn(HTMLElement.prototype, 'offsetLeft', 'get').mockReturnValue(300);
      click('[data-meas-glance-tab="김철수"]');
      expect($('[data-meas-glance-tabs]').scrollLeft).toBe(228);
    }],
  });
  expect(log).toContain('scrollTo [0,-250]');
});

test.each(['김철수', '없는 사람', ''])('주소에 적힌 담당자로 처음 탭을 연다: %s', async (name) => {
  await same({ url: `/erp/measurement?mgr=${encodeURIComponent(name)}` });
});

test('내 일정에는 탭이 없어 주소의 담당자를 쓰지 않는다', async () => {
  await same({ mine: true, url: '/erp/measurement?mgr=x', steps: [() => { click('[data-meas-glance-go="3"]'); }] });
});

function drag(selector: string, dx: number, dy = 0, type = 'pointerup'): void {
  const point = (name: string, x: number, y: number) => new PointerEvent(name, { bubbles: true, isPrimary: true, clientX: x, clientY: y });
  $(selector).dispatchEvent(point('pointerdown', 200, 200));
  $(selector).dispatchEvent(point(type, 200 + dx, 200 + dy));
}

test('목록을 옆으로 밀면 옆 탭으로 가고 따라온 누름은 버린다', async () => {
  const row = '[data-meas-glance-row="1"] .name';
  const log = await same({
    steps: [
      () => { drag(row, -61); }, () => { expect(click(row)).toBe(false); }, () => { expect($('[data-meas-sheet]').hidden).toBe(true); },
      () => { drag(row, -90); }, () => { drag(row, -90); }, () => { drag(row, 90); }, () => { drag(row, 60); }, () => { drag(row, 90, 80); },
      () => { drag(CHECK_1, 90); }, () => { drag(row, 90, 0, 'pointercancel'); }, () => { drag(row, 90); },
      () => { vi.advanceTimersByTime(401); }, () => { click(row); },
    ],
  });
  expect(log[log.length - 1]).toContain('foms-meas-sheet-open');
});

const saved = (extra: object = {}) => () => {
  (window as unknown as Record<string, unknown>).__fomsQuestApproveRestore = { orderId: '3', path: '/erp/measurement', at: Date.now(), ...extra };
};

test.each([
  ['방금', saved(), true],
  ['30초 지남', saved({ at: Date.parse('2026-12-25T08:59:29+09:00') }), false],
  ['다른 화면', saved({ path: '/erp/shipment' }), false],
  ['오늘 목록에 없음', saved({ orderId: '99' }), false],
])('실측 완료를 누르고 돌아오면 그 줄을 보여 준다: %s', async (_name, before, shown) => {
  const log = await same({ before, steps: [() => vi.advanceTimersByTimeAsync(1800)] });
  expect(log.some((line) => line.startsWith('scrollIntoView'))).toBe(shown);
});

test('화면이 먼저 준비됐으면 돌아왔다는 신호를 받아 그 줄을 보여 준다', async () => {
  const tell = (orderId: string) => document.dispatchEvent(
    new CustomEvent('foms:quest-approve:before-restore', { detail: { orderId }, cancelable: true }));
  await same({
    url: '/erp/measurement?mgr=%ED%99%8D%EA%B8%B8%EB%8F%99',
    steps: [saved(), () => { expect(tell('99')).toBe(true); }, () => { expect(tell('3')).toBe(false); }],
  });
});
