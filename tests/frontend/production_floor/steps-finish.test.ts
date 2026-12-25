import { describe, expect, it, vi } from 'vitest';
import { find, STATUS, textOf } from './home-scene';
import { type Answer } from './browser';
import { changed, click, ok, refuse, type Seen, sentOf, type Step, together, wait } from './home-screen';
import { kinds, lead, leaveScreen, swapScreen, useShell, useWords } from './steps-scene';

const DONE = '[data-foms-step-finish]';
const UNDO = '[data-foms-step-undo]';
const LINE = '[data-foms-step-pane="15"] [data-foms-sheet-status]';
const OFFLINE = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
const HOME = 'https://foms.test/erp/production/home?tab=steps';
const send = (done: boolean): unknown[] => ['POST', '/api/orders/15/production/steps', { key: 'assemble', done }];
const locked = (): boolean => find(DONE).getAttribute('aria-disabled') === 'true';
const shell = (seen: Seen): unknown[] => kinds(seen, 'shell').map(([url]) => url);

describe('판에서 완료', () => {
  it('저장하고 다음 주문을 고른 화면을 셸로 받는다', async () => {
    const seen = await lead([click(DONE)], {
      answers: [ok({})], before: (log) => { useShell(log); find(DONE).setAttribute('data-next-order', '3'); },
    });
    expect(sentOf(seen)).toEqual([send(true)]);
    expect(seen.shots[1]?.[0].html).toContain('저장하는 중…');
    expect(kinds(seen, 'shell')).toEqual([[`${HOME}&order=3`, { bypassCache: true, replaceHistory: true }]]);
    expect(textOf(STATUS)).toBe('시험손님도면없음 조립 완료조립 완료 취소');
    expect(textOf(LINE)).toBe('');
    expect(locked()).toBe(true);
  });

  it('셸이 없으면 화면을 통째로 받고, 다음 주문이 없으면 탭만 연다', async () => {
    const seen = await lead([click(DONE)], { answers: [ok({})] });
    expect(kinds(seen, 'replace')).toEqual([[HOME]]);
  });

  it('셸이 받지 못하는 주소면 화면을 통째로 받는다', async () => {
    const seen = await lead([click(DONE)], { answers: [ok({})], before: () => {
      vi.stubGlobal('FOMS_ERP_SHELL', { isShellFragmentSwapUrl: () => false, navigateByShell: () => { throw new Error('부르면 안 된다'); } });
    } });
    expect(kinds(seen, 'replace')).toEqual([[HOME]]);
  });

  it('저장하는 동안과 새 화면을 받는 동안 누른 것은 버린다', async () => {
    const seen = await lead([together(click(DONE), click(DONE)), click(DONE)], { answers: [ok({})] });
    expect(sentOf(seen)).toHaveLength(1);
  });

  it.each<[string, Answer, string]>([
    ['거절', refuse('재단이 먼저예요'), '재단이 먼저예요'],
    ['까닭 없는 거절', [500, {}], '처리하지 못했어요'],
    ['끊김', 'cut', OFFLINE],
  ])('%s 이면 까닭을 적고 다시 누를 수 있다', async (_name, answer, text) => {
    const seen = await lead([click(DONE), click(DONE)], { answers: [answer, ok({})], noWriter: true });
    expect(seen.shots[1]?.[1].html).toContain(text);
    expect(sentOf(seen)).toEqual([send(true), send(true)]);
    expect(find(LINE).classList.contains('is-bad')).toBe(false);
  });

  it('화면이 끝내 바뀌지 않으면 다시 누를 수 있다', async () => {
    const seen = await lead([click(DONE), wait(9999), wait(1)], { answers: [ok({})] });
    expect(seen.shots[2]?.[1].html).toContain('is-wait');
    expect(locked()).toBe(false);
  });

  it('판 밖의 단추도 이름과 적을 줄 없이 저장한다', async () => {
    const seen = await lead([click(DONE)], { answers: [ok({})], before: () => { find(STATUS).after(find(DONE)); } });
    expect(sentOf(seen)).toEqual([send(true)]);
  });
});

describe('도면이 있는 주문', () => {
  const answer = { go: () => {}, no: () => {} };
  const asks = (log: unknown[][]): void => {
    find(DONE).setAttribute('data-foms-sheet-parts', '{}');
    let sheet: object | undefined;
    Object.defineProperty(window, 'FomsSheetParts', {
      configurable: true, enumerable: true,
      set: (value: object) => { sheet = value; },
      get: () => sheet && { ...sheet, beforeToggle: (page: Element, button: Element, done: boolean, go: () => void, no: () => void) => {
        log.push(['ask', page === button, done]);
        Object.assign(answer, { go, no });
        return true;
      } },
    });
  };
  const yes: Step = () => answer.go();
  const no: Step = () => answer.no();

  it('한 번만 묻고, 그러자고 하면 저장한다', async () => {
    const seen = await lead([together(click(DONE), click(DONE)), yes], { answers: [ok({})], before: asks });
    expect(kinds(seen, 'ask')).toEqual([[true, true]]);
    expect(sentOf(seen)).toEqual([send(true)]);
  });

  it('그만두면 저장하지 않고 다시 물을 수 있다', async () => {
    const seen = await lead([click(DONE), no, click(DONE)], { before: asks });
    expect(kinds(seen, 'ask')).toHaveLength(2);
    expect(sentOf(seen)).toEqual([]);
  });

  it('묻는 사이 단추가 사라졌으면 저장하지 않는다', async () => {
    const seen = await lead([click(DONE), () => find(DONE).remove(), yes], { before: asks });
    expect(kinds(seen, 'ask')).toHaveLength(1);
    expect(sentOf(seen)).toEqual([]);
  });
});

describe('저장한 뒤 새 화면', () => {
  it('잠깐 잠그고, 그동안 또 누르면 처음부터 다시 센다', async () => {
    const seen = await lead([click(DONE), swapScreen, wait(400), click(DONE), wait(599), wait(1), click(DONE)], { answers: [ok({}), ok({})] });
    const isLocked = seen.shots.map(([, later]) => later.html.includes('is-wait'));
    expect(isLocked).toEqual([false, true, true, true, true, true, false, true]);
    expect(sentOf(seen)).toEqual([send(true), send(true)]);
  });

  it('완료 취소가 새 화면에도 남았다가 시간이 지나면 사라진다', async () => {
    const seen = await lead([click(DONE), wait(1000), swapScreen, wait(6999), wait(1), swapScreen], { answers: [ok({})] });
    expect(seen.shots.map(([, later]) => later.html.includes('data-foms-step-undo'))).toEqual([false, true, true, true, true, false, false]);
    expect(textOf(STATUS)).toBe('');
  });

  it('다른 화면으로 떠나도 오류 없이 거둔다', async () => {
    const seen = await lead([click(DONE), leaveScreen, wait(20000)], { answers: [ok({})] });
    expect(changed(seen)).toEqual([true, true, false]);
    expect(kinds(seen, 'error')).toEqual([]);
  });
});

describe('완료 취소', () => {
  it('그 주문을 고른 화면을 다시 받는다', async () => {
    const seen = await lead([click(DONE), together(click(UNDO), click(UNDO))], { answers: [ok({}), ok({})], before: useShell });
    expect(seen.shots[2]?.[0].html).toContain('취소하는 중…');
    expect(sentOf(seen)).toEqual([send(true), send(false)]);
    expect(textOf(STATUS)).toBe('취소했어요. 시험손님도면없음 — 다시 조립 줄로 가요');
    expect(shell(seen)).toEqual([HOME, `${HOME}&order=15`]);
  });

  it('못 하면 까닭을 보이고 다시 누를 시간을 준다', async () => {
    const seen = await lead([click(DONE), wait(7000), click(UNDO), wait(7000), click(UNDO)], { answers: [ok({}), refuse('이미 바뀌었어요'), ok({})] });
    expect(seen.shots[4]?.[1].html).toContain('취소하지 못했어요. 이미 바뀌었어요');
    expect(sentOf(seen)).toEqual([send(true), send(false), send(false)]);
  });

  it('저장하는 사이 시간이 지나도 답은 새 화면에 적는다', async () => {
    let reply: (value: Response) => void = () => {};
    const seen = await lead([click(DONE), () => {
      vi.stubGlobal('fetch', () => new Promise<Response>((resolve) => { reply = resolve; }));
    }, click(UNDO), swapScreen, wait(8000), () => reply(new Response('{"success": false, "error": "늦었어요"}', { status: 409 }))], { answers: [ok({})] });
    expect(seen.shots[5]?.[1].html).toContain('취소하는 중…');
    expect(textOf(STATUS)).toContain('취소하지 못했어요. 늦었어요');
  });
});

it('영어 화면에서는 영어로 알린다', async () => {
  const seen = await lead([click(DONE), click(UNDO), click(UNDO)], { answers: [ok({}), 'cut', ok({})], before: useWords });
  expect(seen.shots[1]?.[1].html).toContain('Assembly done');
  expect(seen.shots[1]?.[1].html).toContain('Cancel Assembly done');
  expect(seen.shots[2]?.[1].html).toContain('Could not undo. ');
  expect(textOf(STATUS)).toContain('goes back to Assembly');
});
