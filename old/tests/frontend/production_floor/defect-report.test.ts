/** 불량 알리기 창을 여닫고 고르는 일을 옛 `defect-report` 와 견준다. 보내는 일은 `defect-send.test.ts` 에 있다. */
import { describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import { at, BOX, choose, errorText, isShown, open, reason, report, scene, shut } from './defect-scene';
import { type Step, changed, click, fire, key, play, sentOf, type } from './home-screen';

const focused = (): string => document.activeElement?.outerHTML ?? '';
const tab = (shiftKey = false): Step => fire(() => document.activeElement ?? document.body, () => new KeyboardEvent('keydown', { key: 'Tab', shiftKey, bubbles: true, cancelable: true }));

describe('열고 닫기', () => {
  it('누구 주문인지 적고 첫 사유에 초점을 둔다', async () => {
    await report([], [open]);
    expect(isShown()).toBe(true);
    expect(need(document, at('who')).textContent).toBe('시험손님작업중 #1');
    expect(focused()).toContain('자재 불량');
    expect(document.body.classList.contains('foms-reason-sheet-open')).toBe(true);
  });

  it('닫으면 연 단추로 초점이 돌아간다', async () => {
    await report([], [open, shut]);
    expect(isShown()).toBe(false);
    expect(focused()).toContain('data-foms-defect-open');
    expect(document.body.classList.contains('foms-reason-sheet-open')).toBe(false);
  });

  it('바탕을 눌러도 닫힌다', async () => {
    await report([], [open, click(at('close'))]);
    expect(isShown()).toBe(false);
  });

  it('다시 열면 지난번에 고른 것이 비어 있다', async () => {
    await report([], [open, reason(1), type(at('memo'), '긁힘'), choose('a.jpg'), shut, open]);
    expect(need<HTMLInputElement>(document, at('memo')).value).toBe('');
    expect(need(document, at('preview')).hidden).toBe(true);
    expect(need(document, BOX).querySelectorAll('[aria-pressed="true"]')).toHaveLength(0);
    expect(need(document, at('send')).getAttribute('aria-disabled')).toBe('true');
  });

  it('한 화면에 시트가 여럿이면 누른 시트의 주문을 적는다', async () => {
    await report([], [open, click('[data-foms-defect-open]', 1)], { page: 'steps-lead' });
    expect(need(document, at('who')).textContent).toBe('시험손님도면없음 #15');
  });

  it('이름이 없으면 번호만 적고, 시트 밖의 단추는 열지 않는다', async () => {
    await report([], [open], { before: () => need(document, '[data-foms-defect-open]').removeAttribute('data-foms-defect-name') });
    expect(need(document, at('who')).textContent).toBe('#1');
    await report([], [open], { before: () => need(document, '[data-foms-prod-sheet-page]').removeAttribute('data-foms-prod-sheet-page') });
    expect(isShown()).toBe(false);
  });

  it('연 단추가 사라졌어도 닫힌다', async () => {
    await report([], [open, () => need(document, '[data-foms-defect-open]').remove(), shut]);
    expect(isShown()).toBe(false);
  });

  it('randomUUID 가 없는 브라우저에서도 열린다', async () => {
    await report([], [open, reason(0)], { before: () => vi.stubGlobal('crypto', {}) });
    expect(isShown()).toBe(true);
  });

  it('창이 없는 화면에서는 아무것도 하지 않는다', async () => {
    const seen = await play('new', scene([], [open], { before: () => need(document, BOX).remove() }));
    expect(seen.log.filter(([kind]) => kind === 'error')).toEqual([]);
  });

  it('영어 화면에서도 영어로 연다', async () => {
    await report([], [open], { page: 'sheet-english-1' });
    expect(need(document, at('send')).textContent).not.toMatch(/[가-힣]/);
  });

  it('다른 화면으로 떠나면 더 듣지 않고 사진을 놓아준다', async () => {
    const leave: Step = () => {
      need(document, BOX).remove();
      document.dispatchEvent(new CustomEvent('foms:main-content-swapped', { detail: { url: '' } }));
    };
    const seen = await play('new', scene([], [open, choose('a.jpg'), leave, open]));
    expect(seen.log.filter(([kind]) => kind === 'revoke')).toEqual([['revoke', 'blob:1']]);
    expect(seen.log.filter(([kind, name]) => kind === 'reached' && name === 'click').pop()).toEqual(['reached', 'click', false]);
  });
});

describe('자판', () => {
  it('Esc 로 닫고, 뒤에 있는 시트에는 자판을 보내지 않는다', async () => {
    const seen = await report([], [open, key('ArrowRight', at('memo')), key('Escape', at('memo'))]);
    expect(isShown()).toBe(false);
    expect(seen.log.filter(([, name]) => name === 'keydown')).toEqual([]);
  });

  it('Tab 은 창 안에서만 돈다', async () => {
    const seen = await report([], [open, tab(true), tab(true), tab(), tab(), tab()]);
    expect(changed(seen).slice(1)).toEqual([false, false, false, false, false]);
    expect(seen.shots.slice(2).map(([, { focus }]) => /reason="([^"]*)|-(close|send)=/.exec(focus)?.slice(1).filter(Boolean)[0])).toEqual(
      ['close', 'send', 'close', '자재 불량', '가공 오류']);
  });

  it('초점이 창 밖에 있어도 창 안으로 데려온다', async () => {
    const outside: Step = () => (document.activeElement as HTMLElement).blur();
    await report([], [open, outside, key('Tab', at('memo'))]);
    expect(focused()).toContain('data-foms-defect-report-close');
  });

  it('숨긴 단추와 막힌 단추는 건너뛰고, 갈 곳이 없으면 그대로 둔다', async () => {
    const block: Step = () => document.querySelectorAll<HTMLButtonElement>(`${BOX} button, ${at('memo')}`).forEach((node) => { node.disabled = true; });
    const seen = await report([], [open, block, key('Tab', BOX)]);
    expect(seen.log.filter(([kind]) => kind === 'error')).toEqual([]);
  });
});

describe('고르기', () => {
  it('사유는 하나만 골라지고 [알리기]가 켜진다', async () => {
    await report([], [open, reason(0), reason(2)]);
    expect(Array.from(document.querySelectorAll('[aria-pressed="true"]'), (chip) => chip.textContent)).toEqual(['파손']);
    expect(need(document, at('send')).hasAttribute('aria-disabled')).toBe(false);
  });

  it('사유 없이 알리면 골라 달라고 하고, 고르면 그 글을 지운다', async () => {
    const seen = await report([], [open, click(at('send'))]);
    expect(errorText()).toBe('사유를 골라 주세요.');
    expect(sentOf(seen)).toEqual([]);
    await report([], [open, click(at('send')), reason(0)]);
    expect(need(document, at('error')).hidden).toBe(true);
  });

  it('[사진 넣기]는 사진 칸을 누른다', async () => {
    const pressed = vi.fn();
    await report([], [open, () => need(document, at('file')).addEventListener('click', pressed), click(at('pick'))]);
    expect(pressed).toHaveBeenCalledTimes(2);
  });

  it('고른 사진을 보여 주고, 바꾸거나 빼면 앞 사진을 놓아준다', async () => {
    const seen = await report([], [open, choose('a.jpg'), choose('b.jpg'), choose(null), click(at('drop'))]);
    expect(seen.shots[2]?.[1].html).toContain('blob:1');
    expect(seen.shots[4]?.[1].html).toContain('blob:2');
    expect(seen.log.filter(([kind]) => kind === 'revoke')).toEqual([['revoke', 'blob:1'], ['revoke', 'blob:2']]);
    expect(need(document, at('img')).hasAttribute('src')).toBe(false);
  });

  it('사진이 아닌 파일은 받지 않고, 꼴을 모르는 파일은 받는다', async () => {
    await report([], [open, choose('a.pdf', 'application/pdf')]);
    expect(errorText()).toBe('사진을 다시 찍어 주세요.');
    await report([], [open, choose('a.pdf', 'application/pdf'), choose('b', '')]);
    expect(errorText()).toBe('');
    expect(need(document, at('preview')).hidden).toBe(false);
  });

  it('창이 닫혀 있으면 사진도 누르기도 듣지 않는다', async () => {
    const seen = await report([], [choose('a.jpg'), reason(0), open, shut, choose('b.jpg'), reason(1)]);
    expect(changed(seen)).toEqual([false, false, true, true, false, false]);
  });
});
