/** 다른 화면으로 떠나거나 알림으로 들어올 때. 떠난 화면이 남아 움직이면 다른 화면 위에 창이 뜬다. */

import { expect, it, onTestFinished, vi } from 'vitest';
import { need, press, settled, textOf } from '../support/screen';
import { delayed, json } from '../support/server';
import { DETAIL, leaveScreen, LIST, listAnswer, openCompletion, order, photos } from './completion-screen';

const VIEWER = '.foms-cmp-viewer';
const FOUND = order({ customer_name: '알림 온 손님', construction_photos: photos(['가']) });

function openAt(query: string): void {
  const before = window.location.href;
  window.history.replaceState(null, '', query);
  onTestFinished(() => { window.history.replaceState(null, '', before); });
}

it('폰에서 알림으로 들어오면 목록은 그대로 두고 그 집 사진을 바로 연다', async () => {
  openAt('?mine=1&from_alert=1');

  const { server } = await openCompletion({ focusOrder: '101', isPhone: true }, (sent) => (
    listAnswer({ orders: sent.query.focus_order ? [FOUND] : [] })
  ));

  expect(server.sentTo(LIST).map((sent) => sent.query)).toEqual(expect.arrayContaining([
    { focus_order: '101', mine: '1', from_alert: '1' }, { mine: '1', period: 'recent' },
  ]));
  expect(textOf(document, `${VIEWER} strong`)).toBe('알림 온 손님 · #101');
});

it('PC 에서 알림으로 들어오면 창을 띄우지 않고 그 집을 자세히 칸에 보인다', async () => {
  openAt('?from_alert=1');

  const { root, server } = await openCompletion({ focusOrder: '101' }, { orders: [order({ id: 102 }), FOUND] });

  expect(server.sentTo(LIST).map((sent) => sent.query)).toEqual([{ focus_order: '101', from_alert: '1' }]);
  expect(textOf(root, DETAIL)).toContain('알림 온 손님');
  expect(document.querySelector(VIEWER)).toBeNull();
});

it.each([
  ['사진 창', '[data-cmp-view="101"]', VIEWER],
  ['AS 접수 창', '[data-cmp-as="101"]', '.foms-cmp-sheet'],
])('%s을 연 채 떠나면 창도 함께 닫힌다', async (_name, opener, box) => {
  const { root } = await openCompletion({}, { orders: [FOUND] });
  await press(root, opener);
  expect(document.querySelector(box)).not.toBeNull();

  leaveScreen(root);

  expect(document.querySelector(box)).toBeNull();
});

it.each(['popstate', 'resize'])('화면을 여러 번 드나들어도 떠난 화면이 %s 를 계속 듣지 않는다', async (event) => {
  const added = vi.spyOn(window, 'addEventListener');
  const removed = vi.spyOn(window, 'removeEventListener');
  const countOf = (spy: typeof added | typeof removed): number => spy.mock.calls.filter(([name]) => name === event).length;

  for (let turn = 0; turn < 3; turn += 1) leaveScreen((await openCompletion()).root);

  expect(countOf(added) - countOf(removed)).toBeLessThanOrEqual(1);
});

it('화면을 나갔다 와서 저장하면 목록을 한 번만 다시 받는다', async () => {
  leaveScreen((await openCompletion({}, { orders: [order()] })).root);
  const { root, server } = await openCompletion({}, { orders: [order()] });
  server.on('POST /api/orders/101/as/register', () => json({ success: true }));
  await press(root, '[data-cmp-as="101"]');
  need<HTMLTextAreaElement>(document, '.foms-cmp-sheet textarea').value = '문짝이 처짐';

  need(document, '.foms-cmp-sheet form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
  await settled();

  expect(server.sentTo(LIST)).toHaveLength(2);
});

it('알림으로 들어왔다가 답이 오기 전에 떠나면 다른 화면 위에 사진 창을 띄우지 않는다', async () => {
  const late = delayed();
  const { root } = await openCompletion({ focusOrder: '101', isPhone: true }, (sent) => (
    sent.query.focus_order ? late.reply : listAnswer()
  ));
  leaveScreen(root);

  late.send(listAnswer({ orders: [FOUND] }));
  await settled();

  expect(document.querySelector(VIEWER)).toBeNull();
});
