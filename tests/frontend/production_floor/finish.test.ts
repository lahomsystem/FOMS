/** 검수의 마지막 장에서 제작 완료까지 이어 하는 일이 옛것과 같은지 본다. */
import { describe, expect, it } from 'vitest';
import type { Finish, FinishOffer } from '../../../frontend/production_floor/lib/links';
import { need } from '../support/screen';
import { cardOf, modalHidden, modalText, press, statusText } from './board-parts-scene';
import { both, bothHidden, finButton, finished, inspected, inspector, mine, only, openDone, photos } from './finish-scene';
import { click, ok, refuse, sentOf, type Step, wait } from './home-screen';

const LAST = '마지막 도면이에요. 제작 완료하면 시공 대기로 넘어가요.';
const mates = { n: 2, d: 0, me: 'held', others_left: '시험보조', others_left_subj: '시험보조가', who: '시험검수 · 시험보조' };

describe('마지막 장의 [제작 완료도 같이]', () => {
  it('한 장짜리 주문의 검수 완료 창에 단추와 글을 보인다', async () => {
    await inspector([photos], [mine('3/1'), ...openDone('3/1')]);
    expect(bothHidden()).toBe(false);
    expect(modalText()).toContain(LAST);
  });

  it('다른 장이 끝나 있으면 보이고, 아직이거나 막혔으면 보이지 않는다', async () => {
    await inspector([photos], [finished('2/1'), mine('2/2'), ...openDone('2/2')]);
    expect(bothHidden()).toBe(false);
    await inspector([photos], [mine('2/2'), ...openDone('2/2')]);
    expect(bothHidden()).toBe(true);
    await inspector([photos], [finished('2/1', { 'pp-block': 'hold' }), mine('2/2'), ...openDone('2/2')]);
    expect(bothHidden()).toBe(true);
    expect(modalText()).not.toContain(LAST);
  });

  it('화면에 없는 장이 있거나 같이 작업하는 사람이 남았으면 보이지 않는다', async () => {
    await inspector([photos], [mine('3/1', { of: '2' }), ...openDone('3/1')]);
    expect(bothHidden()).toBe(true);
    await inspector([photos], [mine('3/1', { 'pp-crew': mates }), ...openDone('3/1')]);
    expect(bothHidden()).toBe(true);
  });

  it('검수 시작 취소 창에서는 보이지 않는다', async () => {
    await inspector([], [mine('3/1'), press('3/1', 'release')]);
    expect(bothHidden()).toBe(true);
  });

  it('고르면 검수 완료를 저장한 뒤 이어서 제작 완료까지 한 번에 보낸다', async () => {
    const seen = await inspector([photos, inspected('3/1', { order_ready: true }), ok({ final: true })], [mine('3/1'), ...openDone('3/1'), both, wait(1000)]);
    expect(sentOf(seen).slice(1).map((one) => (one as unknown[])[1])).toEqual(['/api/production/part-marks', '/api/orders/3/production/complete']);
    expect(modalHidden()).toBe(true);
    expect(statusText()).toContain('제작 완료했어요');
    expect(finButton('3/1')).toBeUndefined();
  });

  it('이어 누른 제작 완료가 거절되면 창에 까닭을 보인다', async () => {
    await inspector([photos, inspected('3/1', { order_ready: true }), refuse('보류 중이에요.')], [mine('3/1'), ...openDone('3/1'), both, wait(1000)]);
    expect(modalText()).toContain('보류 중이에요.');
  });

  it('제작 완료할 수 없다는 답이면 검수 완료만 하고 알린다', async () => {
    const seen = await inspector([photos, inspected('3/1')], [mine('3/1'), ...openDone('3/1'), both]);
    expect(sentOf(seen)).toHaveLength(2);
    expect(statusText()).toContain('제작 완료는 못 했어요');
  });

  it('[검수 완료]만 고르면 묻지 않고, 카드에 제작 완료 단추를 둔다', async () => {
    const seen = await inspector([photos, inspected('3/1', { order_ready: true })], [mine('3/1'), ...openDone('3/1'), only]);
    expect(sentOf(seen)).toHaveLength(2);
    expect(modalHidden()).toBe(true);
    expect(finButton('3/1')).toBe('제작 완료');
  });

  it('공장이 섞인 주문은 고른 뒤에도 공장마다 다시 묻는다', async () => {
    const factory = { factory: 'second', label: '2공장', message: '2공장 도면이 모두 완료됐어요.' };
    const seen = await inspector([photos, inspected('3/1', { factory_ready: factory })], [mine('3/1'), ...openDone('3/1'), both, wait(1000)]);
    expect(sentOf(seen)).toHaveLength(2);
    expect(modalText()).toContain('2공장 도면이 모두 완료됐어요.');
    expect(finButton('3/1')).toBe('2공장 제작 완료');
  });
});

describe('검수가 끝난 카드의 [제작 완료]', () => {
  it('누르면 묻고, 끝내면 단추를 뗀다', async () => {
    const seen = await inspector([ok({ final: true })], [finished('3/1', { 'pp-finish': { factory: null, run: '제작 완료', sheets: 1 } }), press('3/1', 'finish'), wait(1000), only]);
    expect(sentOf(seen)).toEqual([['POST', '/api/orders/3/production/complete', {}]]);
    expect(cardOf('3/1').hasAttribute('data-pp-finish')).toBe(false);
  });

  it('공장 몫이면 그 공장만 끝낸다', async () => {
    const offer = { factory: 'second', run: '2공장 제작 완료', label: '2공장', message: '2공장 도면이 모두 완료됐어요.' };
    const seen = await inspector([ok({})], [finished('3/1', { 'pp-finish': offer }), press('3/1', 'finish'), wait(1000), only]);
    expect(sentOf(seen)).toEqual([['POST', '/api/orders/3/production/factory-done', { factory: 'second', done: true }]]);
  });

  it('장수나 단추 글이 없으면 카드의 장수와 [제작 완료]로 묻는다', async () => {
    await inspector([], [finished('2/1', { 'pp-finish': { run: '' } }), press('2/1', 'finish')]);
    expect(need(document, '[data-pp-modal-run]').textContent).toBe('제작 완료');
  });

  it('검수 완료를 취소하면 단추를 뗀다', async () => {
    const seen = await inspector([], [
      finished('3/1', { 'pp-finish': { run: '제작 완료' } }), press('3/1', 'finish'),
      () => { document.dispatchEvent(new CustomEvent('foms:prod-parts-written', { detail: { action: 'undo' } })); },
    ]);
    expect(finButton('3/1')).toBeUndefined();
    expect(sentOf(seen)).toEqual([]);
  });

  it('서버가 새로 알려 준 단추를 그날 몫의 검수 카드에만 붙인다', async () => {
    const give = (id: number | string, offer: FinishOffer | null): Step => () => { (window as unknown as { FomsPartsFinish: Finish }).FomsPartsFinish.set(id, offer); };
    const steps = [finished('2/1', { 'pp-gday': '2026-12-16' }), finished('2/2', { 'pp-gday': '2026-12-17' }), give(2, { date: '2026-12-16', run: '12/16 제작 완료' })];
    await inspector([], steps);
    expect([finButton('2/1'), finButton('2/2')]).toEqual(['12/16 제작 완료', undefined]);
    await inspector([], [...steps, give('2', { run: '제작 완료' })]);
    expect([finButton('2/1'), finButton('2/2')]).toEqual(['제작 완료', '제작 완료']);
    await inspector([], [...steps, give('2', null)]);
    expect([finButton('2/1'), finButton('2/2')]).toEqual([undefined, undefined]);
  });
});

describe('화면을 떠나거나 자리가 없을 때', () => {
  const written = (detail: unknown): Step => () => { document.dispatchEvent(new CustomEvent('foms:prod-parts-written', { detail })); };

  it('연 창이 없거나 알 수 없는 알림이면 아무것도 바꾸지 않는다', async () => {
    const offer = { 'pp-finish': { run: '제작 완료' } };
    await inspector([], [finished('3/1', offer), written({ action: 'undo' }), written(null)]);
    expect(finButton('3/1')).toBe('제작 완료');
    await inspector([], [finished('3/1', offer), press('3/1', 'finish'), written(null), written({ action: 'done', data: null })]);
    expect(finButton('3/1')).toBe('제작 완료');
  });

  it('떠난 화면의 카드는 고치지 않는다', async () => {
    let left: Element | null = null;
    const leave: Step = () => {
      left = cardOf('3/1');
      need(document, '[data-foms-parts-config]').closest('[data-foms-prod-home]')?.remove();
      document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
    };
    await inspector([], [finished('3/1', { 'pp-finish': { run: '제작 완료' } }), press('3/1', 'finish'), leave, written({ action: 'undo' })]);
    expect((left as Element | null)?.hasAttribute('data-pp-finish')).toBe(true);
  });

  it('창에 단추 자리가 없으면 아무것도 내놓지 않는다', async () => {
    await inspector([], [click('body')], { before: () => { need(document, '[data-pp-finish]').remove(); } });
    expect(document.querySelector('[data-pp-finish]')).toBeNull();
  });
});
