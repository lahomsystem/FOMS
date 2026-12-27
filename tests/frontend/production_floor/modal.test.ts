/** 확인 창을 띄우고 고르고 닫는 일이 옛것과 같은지 본다. */
import { describe, expect, it } from 'vitest';
import type { ModalPlan, Pending } from '../../../frontend/production_floor/lib/links';
import { need, textsOf } from '../support/screen';
import { cardOf, close, MATE, modalHidden, no, mark, press, run, saved } from './board-parts-scene';
import { type Step, changed, click, ok, refuse, sentOf, together, wait } from './home-screen';
import { play, visible, win } from './modal-scene';

const MODAL = '[data-pp-modal]';
const RUN = '.foms-prod-change-modal__foot [data-pp-modal-run]';
const CLOSE = '[data-pp-modal-close]';
const CHOICES = '[data-pp-modal-choices] button';
const NOBODY = ok({ people: [] });
const textIn = (selector: string): string => need(document, selector).textContent ?? '';
const plan = (more: Partial<ModalPlan> = {}): ModalPlan => ({ title: '물음', run: '하기', tone: 'need', ...more });
const show = (more: Partial<ModalPlan>, spot = '2/2', items = 1): Step => () => {
  const card = cardOf(spot);
  const list = Array.from({ length: items }, () => win().listItem(card, '줄', 'need'));
  win().open(plan(more), list, card.querySelector('[data-pp-act]'), card);
};
const focused = (): Element | null => document.activeElement;
const tab = (shiftKey = false): Step => () => {
  (focused() ?? document.body).dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', shiftKey, bubbles: true, cancelable: true }));
};
const focusOn = (selector: string): Step => () => { need(document, selector).focus(); };

describe('창을 띄우고 닫는다', () => {
  it('뒤쪽을 막고 닫기에 초점을 두었다가, 닫으면 옛것처럼 연 단추로 돌아온다', async () => {
    const inert: number[] = [];
    const count: Step = () => { inert.push(Array.from(need(document, MODAL).parentElement?.children ?? []).filter((node) => (node as HTMLElement).inert).length); };
    const seen = await play({ before: visible, answers: [NOBODY], steps: [press('2/2', 'take'), count, close, count] });
    expect(seen.shots[1]?.[1].focus).toContain('data-pp-modal-close');
    expect(focused()?.getAttribute('data-pp-act')).toBe('take');
    expect(inert.slice(0, 2)).toEqual(inert.slice(2));
    expect(inert[2]).toBeGreaterThan(0);
    expect(inert[3]).toBe(0);
    expect(modalHidden()).toBe(true);
  });

  it.each<[string, () => void, string]>([
    ['다시 그려졌으면 같은 카드의 같은 단추로', () => { const old = need(cardOf('2/2'), '[data-pp-act]'); old.replaceWith(old.cloneNode(true)); }, '[data-pp-act]'],
    ['그 단추가 없으면 카드의 다른 단추로', () => { need(cardOf('2/2'), '[data-pp-actbox]').innerHTML = '<button type="button" id="other">다른 단추</button>'; }, '#other'],
    ['단추가 없으면 작업 시트로', () => { need(cardOf('2/2'), '[data-pp-actbox]').innerHTML = ''; }, '.pp-sheetlink'],
    ['카드가 숨었으면 고른 칸으로', () => { cardOf('2/2').hidden = true; }, '[data-pp-view].is-on'],
  ])('%s 옛것처럼 초점을 돌린다', async (_name, change, selector) => {
    await play({ before: visible, steps: [show({}), change, () => { win().close(); }] });
    expect(focused()?.matches(selector)).toBe(true);
  });

  it('이어서 다른 창을 열어도 옛것처럼 처음 연 단추로 돌아온다', async () => {
    await play({ before: visible, steps: [show({}), show({ title: '둘째' }, '1/3'), () => { win().close(); }, () => { win().close(); }] });
    expect(cardOf('2/2').contains(focused())).toBe(true);
  });

  it('Tab 은 옛것처럼 창 안에서만 돈다', async () => {
    const steps = [show({}), focusOn(RUN), tab(), tab(true), focusOn(CLOSE), tab(true), tab()];
    const seen = await play({ before: visible, steps });
    const order = seen.shots.slice(1).map(([, later]) => (later.focus.includes('data-pp-modal-close') ? '닫기' : '실행'));
    expect(new Set(order)).toEqual(new Set(['닫기', '실행']));
    expect(order[2]).not.toBe(order[1]);
  });

  it('여러 장이면 장수를 적고, 옛것처럼 창 글이 바뀔 때마다 차례를 올린다', async () => {
    const turns: number[] = [];
    const note: Step = () => { turns.push(win().turn()); };
    const seen = await play({ steps: [note, show({ note: '알림', body: '본문', locked: true, closeText: '나중에' }, '2/2', 2), note, () => { win().close(); }, note] });
    expect(turns).toEqual([0, 1, 2, 0, 1, 2]);
    expect(seen.shots[2]?.[1].html).toMatch(/is-many[\s\S]*2장/);
    expect(textIn(CLOSE)).toBe('나중에');
    expect(need(document, RUN).getAttribute('aria-disabled')).toBe('true');
  });
});

describe('창 안에서 고른다', () => {
  it('할 일 단추를 옛것처럼 그린다', async () => {
    const four = [['release', '가 취소', 'release', 13], ['remove', '나 취소', 'release', 0], ['give', '바꾸기', 'taken', null, true], ['done', '완료', 'done']] as const;
    const seen = await play({ steps: [show({ choices: four }), show({ choices: four.slice(0, 3) }), show({})] });
    expect(seen.shots[1]?.[1].html).toMatch(/pp-mchoices--two/);
    expect(seen.shots[1]?.[1].html).toMatch(/data-pp-target="0"/);
    expect(seen.shots[2]?.[1].html).not.toMatch(/pp-mchoices--two/);
    expect(textsOf(document, CHOICES)).toEqual([]);
  });

  it('사람을 고르면 바뀔 모습을 적고 옛것처럼 실행 단추를 연다', async () => {
    const who = [{ uid: 13, text: '시험재단', line: '담당 시험보조 → 담당 시험재단' }, { uid: 15, text: '시험보조', line: '' }];
    const pick = (uid: number): Step => () => { win().pick(need(document, `[data-pp-who="${uid}"]`)); };
    const seen = await play({ steps: [show({ who, locked: true }), pick(13), pick(15)] });
    expect(seen.shots[2]?.[1].html).toContain('담당 시험보조 → 담당 시험재단');
    expect(changed(seen)).toEqual([true, true, true]);
    expect(need(document, RUN).hasAttribute('aria-disabled')).toBe(false);
    expect(textsOf(document, `${CHOICES}[aria-pressed="true"]`)).toEqual(['시험보조']);
  });

  it('반장이 [바로 완료]를 누르면 옛것처럼 완료로 한 번만 저장한다', async () => {
    const direct = click('[data-pp-direct]');
    const seen = await play({ answers: [NOBODY, saved('2/2', 'done')], steps: [press('2/2', 'take'), together(direct, direct)] });
    const posts = (sentOf(seen) as unknown[][]).filter(([method]) => method === 'POST');
    expect(posts).toHaveLength(1);
    expect(posts[0]?.[2]).toMatchObject({ action: 'check' });
    expect(document.querySelector('.pp-mproxy')).toBeNull();
    expect(cardOf('2/2').getAttribute('data-state')).toBe('done');
  });
});

describe('저장한다', () => {
  const start = press('2/1', 'basic');

  it('저장하는 동안 단추를 막아 두 번 눌러도 옛것처럼 한 번만 보낸다', async () => {
    const seen = await play({ answers: [saved('2/1', 'basic')], steps: [start, together(run, run)] });
    expect(seen.shots[2]?.[0].html).toContain('저장하는 중…');
    expect((sentOf(seen) as unknown[][]).filter(([method]) => method === 'POST')).toHaveLength(1);
    expect(modalHidden()).toBe(true);
  });

  it('그사이 바뀌었으면 까닭과 지금 모습을 보이고 옛것처럼 닫기만 남긴다', async () => {
    await play({ answers: [no('이미 시작했어요.', { mark: mark('2/1', 'need', [MATE]) })], steps: [start, run] });
    expect(need(document, MODAL).classList.contains('is-lost')).toBe(true);
    expect(textIn('[data-pp-modal-err]')).toBe('이미 시작했어요.');
    expect(textIn('.pp-al--now')).toBe('지금: 시험보조 작업 중');
    expect(need(document, RUN).hidden).toBe(true);
  });

  it.each([
    ['거절하면', refuse('권한이 없어요.', 403)], ['끊기면', 'cut' as const], ['답이 JSON 이 아니면', [500, '<html>'] as [number, string]],
  ])('%s 옛것처럼 창에 알린다', async (_name, answer) => {
    await play({ answers: [answer], steps: [start, run] });
    expect(textIn('[data-pp-modal-err]')).not.toBe('');
    expect(modalHidden()).toBe(false);
  });

  it('지금 모습을 모르면 옛것처럼 계획 줄을 그대로 둔다', async () => {
    await play({ steps: [show({ choices: [['done', '완료', 'done']], body: '본문' }), () => { win().lost('바뀌었어요', ''); }] });
    expect(document.querySelector('.pp-al--now')).toBeNull();
    expect(textIn('[data-pp-modal-body]')).toBe('');
    expect(textsOf(document, CHOICES)).toEqual([]);
  });

  it('저장이 끝나면 옛것처럼 실행 단추에 원래 글을 돌려놓는다', async () => {
    const busy = (on: boolean): Step => () => { win().busy(on, '하기'); };
    const seen = await play({ steps: [show({ choices: [['done', '완료', 'done']] }), busy(true), busy(false)] });
    expect(changed(seen)).toEqual([true, true, true]);
    expect(textIn(RUN)).toBe('하기');
    expect(need<HTMLButtonElement>(document, CHOICES).disabled).toBe(false);
  });
});

describe('이어서 제작 완료를 묻는다', () => {
  const FACTORY = { factory: 'f2', label: '2공장', message: '2공장 도면이 모두 완료됐어요.' };
  const locks: (boolean | undefined)[] = [];
  const ask = (sheets: Parameters<ReturnType<typeof win>['complete']>[1], orderCard = false): Step[] => {
    const pending: Pending = { action: 'complete', cards: [], run: '제작 완료' };
    const note: Step = () => { locks.push(pending.locked); };
    const open: Step = () => {
      const card = cardOf('2/2');
      if (orderCard) card.setAttribute('data-order-card', '1');
      win().complete(card, sheets, pending);
    };
    return [open, note, wait(799), note, wait(1), note];
  };

  it.each<[string, Step[], RegExp]>([
    ['도면 장수를 적고', ask(2), /· 도면 2장이 모두 완료됐어요\. 제작 완료하면 시공 대기로 넘어가요\.$/],
    ['도면이 없는 주문이면 장수 없이', ask(1, true), /· 모두 완료됐어요\./],
    ['공장이 나뉜 주문이면 그 공장의 글로', ask(FACTORY), /· 2공장 도면이 모두 완료됐어요\.$/],
  ])('%s, 옛것처럼 0.8초 동안 실행을 막는다', async (_name, steps, body) => {
    locks.length = 0;
    // 사진 검수와 제작 완료 부품이 이 함수를 감싸므로, 감싸지 않은 화면으로 본다.
    const scripts = ['lang', 'parts-viewer', 'parts-zoom', 'parts-swipe', 'parts-claim', 'parts-modal', 'parts-cancel', 'parts'];
    const seen = await play({ scripts, steps });
    expect(locks).toEqual([true, true, false, true, true, false]);
    expect(textIn('[data-pp-modal-body]')).toMatch(body);
    expect(textIn(CLOSE)).toBe('나중에');
    expect(seen.shots[4]?.[1].html).toMatch(/aria-disabled="true"/);
    expect(need(document, RUN).hasAttribute('aria-disabled')).toBe(false);
  });
});
