/** 카드의 검수 사진 줄, [검수 완료] 창의 사진 칸, 사진 지우기를 옛 `inspect-photos` 와 견준다. */
import { describe, expect, it } from 'vitest';
import { need } from '../support/screen';
import { cardOf, close, modalHidden, run, saved, statusText } from './board-parts-scene';
import { type Answer, type Scene, type Step, click, fire, key, ok, play, refuse, together, wait } from './home-screen';
import { CONFIRM, DEL, UP, choose, closeUp, errorIn, finishInspect, inspected, listed, openUp, photo, requests, scene, seePhoto, seed, shownPhotos, textIn, uploaded } from './inspect-scene';

const line = (spot = '1/1'): HTMLElement => need(cardOf(spot), '[data-pp-insp]');
const confirmError = (): string => textIn(`${CONFIRM} [data-pp-modal-err]`);
const four = { photos: ['a', 'b', 'c', 'd'].map((id) => photo(id)) };

describe('카드의 사진 줄', () => {
  it.each<[string, Record<string, unknown>, string, number, string]>([
    ['사진이 없으면 올리기 단추만', {}, 'need', 0, '검수 사진 올리기'],
    ['올릴 수 있으면 두 장과 나머지 수를', four, 'need', 2, '+3사진 올리기'],
    ['올릴 수 없으면 네 장까지', { ...four, can_add: false }, 'done', 4, ''],
    ['제작 완료한 주문이면 올리기 단추 없이 사진만', { ...four, made: true }, 'done', 4, ''],
  ])('%s 보인다', async (_name, more, state, count, text) => {
    await inspected([], [], { before: () => seed('1/1', more, state) });
    expect(line().querySelectorAll('.pp-insp__th')).toHaveLength(count);
    expect(line().textContent).toBe(text);
  });

  it.each<[string, Record<string, unknown>, string]>([['검수할 차례가 아니면', four, 'none'], ['보일 것이 없으면', { can_add: false }, 'need']])('%s 숨긴다', async (_name, more, state) => {
    await inspected([], [], { before: () => seed('1/1', more, state) });
    expect(line().hidden).toBe(true);
  });

  it('카드의 상태나 사진이 바뀌면 다시 그린다', async () => {
    await inspected([], [() => seed('1/1', four, 'done'), () => cardOf('1/1').setAttribute('data-pp-block', 'done'), () => cardOf('1/1').setAttribute('data-state', 'none')]);
    expect(line().hidden).toBe(true);
  });

  it('자료를 읽지 못하면 그대로 둔다', async () => {
    await inspected([], [() => line().setAttribute('data-pp-insp', '깨진 글'), openUp('1/1')]);
    expect(line().hidden).toBe(false);
  });

  it('같은 도면이 두 칸에 있으면 두 카드에 모두 적는다', async () => {
    await inspected([listed('a')], [openUp('1/1')], { before: () => { cardOf('1/1').after(cardOf('1/1').cloneNode(true)); } });
    const both = [...document.querySelectorAll('[data-pp-card] [data-pp-insp]')].filter((box) => box.getAttribute('data-pp-insp')?.includes('/files/a.jpg'));
    expect(both).toHaveLength(2);
  });
});

describe('[검수 완료] 창', () => {
  it('사진을 다 올린 뒤에 검수를 끝낸다', async () => {
    const seen = await inspected([listed(), uploaded('a'), saved('1/1', 'done')], [finishInspect, choose(CONFIRM, '1.jpg'), run, wait(1000)]);
    expect(seen.shots[1]?.[1].html).toContain('검수를 완료할까요?');
    expect(requests(seen).map(([method, url]) => `${method} ${url.split('?')[0]}`)).toEqual([
      'GET /api/production/inspect-photos', 'POST /api/production/inspect-photos', 'POST /api/production/part-marks',
    ]);
    expect(shownPhotos('1/1')).toEqual(['a']);
    expect(statusText()).toMatch(/^검수를 완료했습니다/);
  });

  it('사진을 고르지 않으면 바로 검수를 끝낸다', async () => {
    const seen = await inspected([listed(), saved('1/1', 'done')], [finishInspect, run, wait(1000)]);
    expect(requests(seen).map(([method]) => method)).toEqual(['GET', 'POST']);
    expect(statusText()).toMatch(/^검수를 완료했습니다/);
  });

  it.each<[string, Answer]>([['끊기면', 'cut'], ['거절되면', refuse('제작 완료한 주문이에요.')]])('사진 올리기가 %s 검수를 끝내지 않는다', async (_name, answer) => {
    const seen = await inspected([listed(), answer], [finishInspect, choose(CONFIRM, '1.jpg'), run]);
    expect(requests(seen)).toHaveLength(2);
    expect(confirmError()).not.toBe('');
    expect(modalHidden()).toBe(false);
  });

  it('사진 올리기가 끊긴 뒤에도 사진을 더 고르고 다시 끝낼 수 있다', async () => {
    const seen = await inspected([listed(), 'cut', uploaded('a'), uploaded('b'), saved('1/1', 'done')], [finishInspect, choose(CONFIRM, '1.jpg'), run, choose(CONFIRM, '2.jpg'), run]);
    expect(requests(seen)).toHaveLength(5);
    expect(shownPhotos('1/1')).toEqual(['a', 'b']);
  });

  it('사진 올리기가 끊기면 사진 고르는 칸을 다시 누를 수 있다', async () => {
    await inspected([listed(), 'cut'], [finishInspect, choose(CONFIRM, '1.jpg'), run]);
    expect(Array.from(document.querySelectorAll<HTMLInputElement>(`${CONFIRM} [data-pp-insp-file]`), (input) => input.disabled)).toEqual([false, false]);
  });

  it('올리는 동안 다시 누르거나 닫거나 사진을 빼도 한 번만 올린다', async () => {
    const out = click(`${CONFIRM} [data-pp-insp-rm]`);
    const seen = await inspected([listed(), uploaded('a'), saved('1/1', 'done')], [finishInspect, choose(CONFIRM, '1.jpg'), together(run, run, close, key('Escape'), out)]);
    expect(requests(seen)).toHaveLength(3);
  });

  it('닫으면 고른 사진을 버린다', async () => {
    const seen = await inspected([listed()], [finishInspect, choose(CONFIRM, '1.jpg'), close, finishInspect]);
    expect(seen.log).toContainEqual(['revoke', 'blob:1']);
    expect(document.querySelectorAll(`${CONFIRM} .pp-insw__ph`)).toHaveLength(0);
  });

  it.each<[string, Step]>([['[닫기]', close], ['창 바깥', click(CONFIRM)], ['Esc', key('Escape')]])('사진을 고른 채 %s 로 닫으려 하면 묻고, 안 닫겠다고 하면 사진이 남는다', async (_name, leave) => {
    const seen = await inspected([listed()], [finishInspect, choose(CONFIRM, '1.jpg'), leave], { sayNo: true });
    expect(seen.log).toContainEqual(['confirm', '저장하지 않은 사진이 있어요. 저장하지 않고 닫을까요?']);
    expect(document.querySelectorAll(`${CONFIRM} .pp-insw__ph`)).toHaveLength(1);
    expect(modalHidden()).toBe(false);
  });

  it.each<[string, Step]>([['[닫기]', closeUp], ['창 바깥', click(UP)], ['Esc', key('Escape')]])('올리기 창에서도 %s 로 닫으려 하면 먼저 묻는다', async (_name, leave) => {
    const seen = await inspected([listed()], [openUp('1/1'), choose(UP, '1.jpg'), leave], { sayNo: true });
    expect(seen.log).toContainEqual(['confirm', '저장하지 않은 사진이 있어요. 저장하지 않고 닫을까요?']);
    expect(need(document, UP).hidden).toBe(false);
    expect(document.querySelectorAll(`${UP} .pp-insw__ph`)).toHaveLength(1);
  });

  it('올릴 수 없는 주문이면 사진 칸을 열지 않는다', async () => {
    for (const more of [{ can_add: false }, { made: true }]) {
      const seen = await inspected([], [finishInspect], { before: () => seed('1/1', more) });
      expect(requests(seen)).toHaveLength(0);
    }
  });

  it('마지막 검수라 제작 완료를 묻는 창으로 바뀌면 사진 칸을 비운다', async () => {
    const complete = { can_complete: true, order_id: 1, all_done: true };
    await inspected([listed(), uploaded('a'), saved('1/1', 'done', [], { complete, order_complete: complete })], [finishInspect, choose(CONFIRM, '1.jpg'), run]);
    expect(need(document, CONFIRM).classList.contains('is-insp')).toBe(false);
  });
});

/** 제작 완료한 주문의 사진을 보는 관리자 화면. 지우기 창은 `home_parts_overlays.html` 의 것이다. */
const admin: Partial<Scene> = {
  before: () => {
    need(document, UP).insertAdjacentHTML('afterend', `<div class="foms-prod-change-modal pp-modal pp-insdel" data-pp-insp-del role="dialog" hidden>
      <p class="pp-merr" data-pp-insp-err role="alert" hidden></p>
      <button type="button" data-pp-insp-close>닫기</button><button type="button" data-pp-insp-delok>사진 지우기</button></div>`);
    seed('1/1', { admin: true, made: true, photos: [photo('a'), photo('b')] }, 'done');
  },
};
const ask = click('.insp-v__del');
const erase = click(`${DEL} [data-pp-insp-delok]`);
const cancel = click(`${DEL} [data-pp-insp-close]`);
const delHidden = (): boolean => need<HTMLElement>(document, DEL).hidden !== false;

describe('사진 지우기', () => {
  it('지우면 남은 사진을 이어 보고, 마지막 사진이면 크게 보기를 닫는다', async () => {
    const seen = await inspected([ok({}), ok({})], [seePhoto('1/1', 1), ask, erase, ask, erase], admin);
    expect(requests(seen).map(([method, url]) => `${method} ${url}`)).toEqual(['DELETE /api/production/inspect-photos/b', 'DELETE /api/production/inspect-photos/a']);
    expect(shownPhotos('1/1')).toEqual([]);
    expect(statusText()).toBe('검수 사진을 지웠습니다');
    expect(document.querySelector('.insp-v')).toBeNull();
  });

  it.each<[string, Answer]>([['끊기면', 'cut'], ['거절되면', refuse('지울 수 없는 사진이에요.', 403)]])('%s 까닭을 적고 사진을 그대로 둔다', async (_name, answer) => {
    await inspected([answer], [seePhoto('1/1'), ask, erase], admin);
    expect(errorIn(DEL)).not.toBe('');
    expect(shownPhotos('1/1')).toEqual(['a', 'b']);
  });

  it.each<[string, Step]>([['[닫기]', cancel], ['창 바깥', click(DEL)], ['Esc', key('Escape')]])('%s 로 그만두면 보던 사진으로 돌아간다', async (_name, stop) => {
    await inspected([], [seePhoto('1/1'), ask, key('Tab'), stop], admin);
    expect(delHidden()).toBe(true);
    expect(document.activeElement?.classList.contains('insp-v__del')).toBe(true);
    expect(need<HTMLElement>(document, '.insp-v').inert).toBe(false);
  });

  it('두 번 누르거나 지우는 동안 닫아도 한 번만 지운다', async () => {
    const seen = await inspected([ok({})], [seePhoto('1/1'), ask, together(erase, erase, cancel, key('Escape'))], admin);
    expect(requests(seen)).toHaveLength(1);
  });

  it('관리자가 아니거나 제작 완료 전이면 지우기 단추가 없다', async () => {
    for (const more of [{ admin: false, made: true }, { admin: true, made: false }]) {
      await inspected([], [seePhoto('1/1')], { before: (log) => { admin.before?.(log); seed('1/1', { photos: [photo('a')], ...more }, 'done'); } });
      expect(document.querySelector<HTMLElement>('.insp-v__del')?.hidden ?? true).toBe(true);
    }
  });
});

describe('화면을 떠날 때', () => {
  it('열린 창이 있어도 자판을 더 듣지 않는다', async () => {
    const leave = (): void => need(document, '[data-foms-prod-home]').remove();
    const seen = await play('new', scene({ answers: [listed()], steps: [openUp('1/1'), leave, fire(() => document.body, () => new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }))] }));
    expect(seen.log.filter(([kind]) => kind === 'reached').pop()?.[2]).toBe(false);
  });
});
