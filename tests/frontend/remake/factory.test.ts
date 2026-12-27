/** 생산 첫 화면의 재시공 카드. */
import { expect, test } from 'vitest';
import old from '../../../static/js/production/foms-production-remake.js?raw';
import { need } from '../support/screen';
import { type Answer, click, didOf, ok, same, type Scene, type Screen, sentOf, together, wait } from './remake-screen';

const card = (id: string, status: string) => `
  <article id="c${id}" data-foms-remake-card data-order-id="${id}" data-status="${status}">
    <button type="button" data-foms-remake-step="start"${status === 'TO_FACTORY' ? '' : ' disabled'}>${status === 'TO_FACTORY' ? '제작 시작' : '제작 중'}</button>
    <button type="button" data-foms-remake-step="done"><i>제작 완료 → 출고로</i></button>
  </article>`;
const page = (status = '<p data-foms-home-status></p>', chip = '<a class="fph-rm-chip">재시공 2</a>', cards = card('7', 'TO_FACTORY') + card('8', 'MAKING')): Screen => ({
  html: `<div data-foms-prod-home>${chip}${status}<section data-foms-remake>${cards}</section></div>`,
  old,
  fresh: () => import('../../../frontend/remake/factory/main'),
});
const run = (scene: Scene, screen = page(), reason = '') => same(screen, scene, reason);
const START = '#c7 [data-foms-remake-step="start"]';
const DONE7 = '#c7 [data-foms-remake-step="done"] i';
const DONE8 = '#c8 [data-foms-remake-step="done"]';
const status = () => need(document, '[data-foms-home-status]').textContent;

test('제작 시작은 단추를 제작 중으로 바꾸고, 완료하면 카드를 빼고 남은 수를 줄인다', async () => {
  const seen = await run({ twice: true, answers: [ok(), ok(), ok()], steps: [
    together(click(START), click(START), click(DONE7)), click(START), click(DONE7), wait(3999), wait(1), click(DONE8), wait(4000)] });
  expect(sentOf(seen)).toEqual([
    ['/api/orders/7/remake/make', { step: 'start' }], ['/api/orders/7/remake/make', { step: 'done' }], ['/api/orders/8/remake/make', { step: 'done' }]]);
  expect(need(document, '[data-foms-remake]').hidden).toBe(true);
  expect(need(document, '.fph-rm-chip').hidden).toBe(true);
});

test('막 넘어온 장을 바로 완료하면 시작부터 저장한다', async () => {
  const seen = await run({ answers: [ok(), ok()], steps: [click(DONE7)] });
  expect(sentOf(seen).map((sent) => (sent as [string, { step: string }])[1].step)).toEqual(['start', 'done']);
  expect(need(document, '.fph-rm-chip').textContent).toBe('재시공 1');
});

const REFUSED = '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.';
test.each<[string, Answer, string]>([
  ['까닭', [409, { success: false, error: '이미 넘어갔어요' }], '이미 넘어갔어요'],
  ['message 는 안 봄', [409, { success: false, message: '안 봄' }], REFUSED],
  ['까닭이 묶음', [409, { success: false, error: { code: 1 } }], REFUSED],
  ['JSON 아님', [502, '<html>'], REFUSED],
  ['끊김', 'cut', '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.'],
])('못 하면 까닭을 10초 띄우고 단추를 되돌린다: %s', async (_name, answer, text) => {
  await run({ answers: [answer, answer, ok(), answer, answer], steps: [click(START), wait(9999), wait(1), click(DONE7), click(DONE7), click(DONE8)] }, page(), text);
  expect(status()).toBe(text);
  expect(need<HTMLButtonElement>(document, START).disabled).toBe(true);
});

test('상태 번호가 실패여도 저장됐다는 답이면 저장된 것으로 본다', async () => {
  await run({ answers: [[500, { success: true }]], steps: [click(START)] });
  expect(status()).toBe('제작을 시작했어요');
});

test('그새 다른 글이 적혔으면 지우지 않는다', async () => {
  await run({ answers: [ok()], steps: [click(START), () => { need(document, '[data-foms-home-status]').textContent = '다른 글'; }, wait(5000)] });
  expect(status()).toBe('다른 글');
});

test('영어 계정이면 영어 표를 거친다', async () => {
  const globals = () => ({ FomsProdLang: { t: (text: string, values: unknown) => `EN ${text} ${JSON.stringify(values ?? {})}` } });
  await run({ globals, answers: [ok(), [409, { success: false, error: '안 됨' }], ok()], steps: [click(DONE7), click(DONE8)] });
  expect(status()).toBe('EN 제작 완료 — 출고로 넘겼어요 {}');
});

test('상태 줄 · 칩 · 카드 묶음이 없는 화면에서도 돈다', async () => {
  const seen = await run({ answers: [ok(), ok()], steps: [click(DONE7)] }, page('', ''));
  expect(didOf(seen, 'fetch')).toHaveLength(2);
  await run({ steps: [] }, { ...page(), html: '<div data-foms-prod-home></div>' });
  await run({ steps: [] }, { ...page(), html: '<div data-foms-remake></div>' });
});
