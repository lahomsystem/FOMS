/** 출고 화면 맨 위의 재방문 줄. */
import { expect, test } from 'vitest';
import old from '../../../static/js/shipment/shipment-remake.js?raw';
import { need } from '../support/screen';
import { type Answer, click, didOf, type Log, ok, press, same, type Scene, type Screen, sentOf, together, write } from './remake-screen';

const row = (order: string, day: string, more = '') => `
  <div class="ship-rmk__row" data-rmk-row data-order="${order}">
    <input type="date" data-rmk-date value="${day}">
    ${more}
    <div class="ship-rmk__wk">
      <button type="button" class="ship-rmk__wkbtn" data-rmk-wk aria-expanded="false">홍길동 ▾</button>
      <div data-rmk-pop hidden><button type="button" class="is-on" data-rmk-pill="홍길동" aria-pressed="true">홍길동<small>처음</small></button><button type="button" data-rmk-pill="김철수" aria-pressed="false">김철수</button></div>
    </div>
    <button type="button" data-rmk-save>저장</button>
  </div>`;
const TIME = '<select data-rmk-time><option value="오전" selected>오전</option><option value="">시간 미정</option></select>';

const screen: Screen = {
  html: `<section data-ship-rmk><div id="one">${row('7', '2026-12-20', TIME)}</div><div id="two">${row('8 /9', '')}</div></section>
    <div id="away">${row('5', '2026-12-20')}</div>`,
  old,
  fresh: () => import('../../../frontend/remake/visit/main'),
  mark: '__FOMS_SHIP_REMAKE_BOUND',
};
const toasts = (log: Log) => ({ fomsShowToast: (text: unknown) => { log.push(['toast', text]); } });
const run = (scene: Scene) => same(screen, { globals: toasts, ...scene });
const OPEN = '[data-rmk-wk]';
const SAVE = '[data-rmk-save]';

test('기사 창은 하나만 열리고, 바깥을 누르거나 Escape 를 누르면 닫힌다', async () => {
  await run({ steps: [
    click(`#one ${OPEN}`), click(`#two ${OPEN}`), click(`#two ${OPEN}`), click(`#one ${OPEN}`), click('#one [data-rmk-pop]'),
    press('a'), press('Escape'), click(`#two ${OPEN}`), click('#one'), click(`#away ${OPEN}`), click('#away [data-rmk-pill]'), click(`#away ${SAVE}`)] });
  expect(document.querySelectorAll('[data-rmk-pop]:not([hidden])')).toHaveLength(0);
});

test('고른 기사가 단추에 적히고 모두 빼면 미정이 된다', async () => {
  const seen = await run({ steps: [
    click(`#one ${OPEN}`), click('#one [data-rmk-pill="김철수"]'), click('#one [data-rmk-pill="홍길동"] small'), click('#one [data-rmk-pill="김철수"]'), click(`#one ${SAVE}`)] });
  expect(need(document, `#one ${OPEN}`).textContent).toBe('시공자 미정 ▾');
  expect(didOf(seen, 'toast')).toEqual(['시공자를 한 명 이상 골라 주세요']);
});

test('저장하면 알리고 화면을 다시 읽는다. 단추는 잠긴 채 둔다', async () => {
  const seen = await run({ twice: true, answers: [ok(), ok()], steps: [
    click('#one [data-rmk-pill="김철수"]'), together(click(`#one ${SAVE}`), click(`#one ${SAVE}`)),
    click(`#two ${SAVE}`), write('#two [data-rmk-date]', '2026-12-31', 'change'), click(`#two ${SAVE}`)] });
  expect(sentOf(seen)).toEqual([
    ['/api/orders/7/remake/visit', { date: '2026-12-20', time: '오전', workers: ['홍길동', '김철수'] }],
    ['/api/orders/8%20%2F9/remake/visit', { date: '2026-12-31', time: '', workers: ['홍길동'] }]]);
  expect(didOf(seen, 'toast', 'reload')).toEqual(['재방문을 저장했습니다', 'done', '달력에서 재방문 날짜를 골라 주세요', '재방문을 저장했습니다', 'done']);
  expect(need<HTMLButtonElement>(document, `#one ${SAVE}`).disabled).toBe(true);
});

test.each<[string, Answer, string]>([
  ['error 가 먼저', [409, { success: false, error: '앞', message: '뒤' }], '앞'],
  ['message', [409, { success: false, message: '뒤' }], '뒤'],
  ['상태 번호가 실패', [500, { success: true }], '저장하지 못했어요'],
  ['JSON 아님', [200, '<html>'], '저장하지 못했어요'],
  ['null', [200, null], '저장하지 못했어요'],
  ['끊김', 'cut', '인터넷 연결을 확인해 주세요'],
])('못 하면 까닭을 띄우고 단추를 푼다: %s', async (_name, answer, text) => {
  const seen = await run({ answers: [answer], steps: [click(`#one ${SAVE}`)] });
  expect(didOf(seen, 'toast', 'reload')).toEqual([text]);
  expect(need<HTMLButtonElement>(document, `#one ${SAVE}`).disabled).toBe(false);
});

test('알림 스크립트가 없으면 알림 창으로 띄운다', async () => {
  const seen = await run({ globals: undefined, steps: [click(`#two ${SAVE}`)] });
  expect(didOf(seen, 'alert')).toEqual(['달력에서 재방문 날짜를 골라 주세요']);
});
