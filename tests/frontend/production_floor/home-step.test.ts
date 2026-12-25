import { describe, expect, it, vi } from 'vitest';
import type { Answer } from './browser';
import { changed, click, ok, refuse, type Seen, sentOf, type Step, together, wait } from './home-screen';
import { find, home, STATUS, textOf } from './home-scene';

const PAGE = 'steps-lead';
const DONE = '[data-foms-home-step-done]';
const OFFLINE = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
const SEND = ['POST', '/api/orders/15/production/steps', { key: 'assemble', done: true }];
const reloads = (seen: Seen): number => seen.log.filter(([kind]) => kind === 'reload').length;
/** 줄을 새로 받는 `flow` 는 답을 먼저 써 버리므로 뺀다. */
const SCRIPTS = ['home-steppane', 'home-steps', 'foms/tablet-domain-sheets.js', 'sheet-page', 'lang', 'stylus-tap', 'home', 'sheet-parts'];
const steps = (answers: Answer[], list: Step[], extra = {}): Promise<Seen> => home(PAGE, answers, list, { scripts: SCRIPTS, ...extra });
const tab = (name: string): Step => click(`[data-foms-home-steptab="${name}"]`);
const chosen = (): unknown[] => [
  find('[data-foms-home-steptab].is-on').getAttribute('data-foms-home-steptab'),
  find('[data-foms-home-stepq]:not([hidden])').getAttribute('data-foms-home-stepq'),
];

describe('공정 탭', () => {
  it('누른 공정의 줄만 보이고 이 기기에 적어 둔다', async () => {
    const seen = await steps([], [tab('assemble')]);
    expect(changed(seen)).toEqual([true]);
    expect(chosen()).toEqual(['assemble', 'assemble']);
    expect(localStorage.getItem('foms-prod-step-tab')).toBe('assemble');
  });

  it('지난번에 본 공정을 열고, 없는 공정이면 첫 탭을 연다', async () => {
    await steps([], [], { local: { 'foms-prod-step-tab': 'inspect' } });
    expect(chosen()).toEqual(['inspect', 'inspect']);
    await steps([], [], { local: { 'foms-prod-step-tab': 'paint' } });
    expect(chosen()).toEqual(['cut', 'cut']);
  });

  it('기기에 적지 못해도 탭은 바뀐다', async () => {
    await steps([], [tab('assemble')], {
      before: () => {
        vi.stubGlobal('localStorage', { getItem: () => { throw new Error('막힘'); }, setItem: () => { throw new Error('막힘'); } });
      },
    });
    expect(chosen()).toEqual(['assemble', 'assemble']);
  });

  it('판이 있는 줄은 고른 주문이 보이게 굴린다', async () => {
    const seen = await steps([], [tab('assemble'), tab('cut')], {
      before: () => {
        vi.spyOn(Element.prototype, 'getClientRects').mockReturnValue([{}] as unknown as DOMRectList);
      },
    });
    expect(seen.log.filter(([kind]) => kind === 'scrollIntoView').length).toBeGreaterThan(0);
  });
});

describe('공정 완료', () => {
  it('저장하고 화면을 다시 받는다', async () => {
    const seen = await steps([ok({})], [tab('assemble'), click(DONE)]);
    expect(sentOf(seen)).toEqual([SEND]);
    expect(seen.shots[2]?.[0].html).toContain('저장하는 중…');
    expect(textOf(STATUS)).toBe('끝냈어요. 다음 공정으로 옮겨요');
    expect(reloads(seen)).toBe(1);
  });

  it('두 번 눌러도 한 번만 저장한다', async () => {
    const seen = await steps([ok({})], [together(click(DONE), click(DONE))]);
    expect(sentOf(seen)).toEqual([SEND]);
  });

  it.each<[string, Answer, string]>([
    ['거절하면 까닭을 보인다', refuse('재단이 먼저예요'), '재단이 먼저예요'],
    ['끊기면 다시 누르라고 한다', 'cut', OFFLINE],
    ['답을 읽지 못하면 그렇게 알린다', [200, '<html>'], '서버 응답을 해석하지 못했습니다.'],
  ])('%s', async (_name, answer, text) => {
    const seen = await steps([answer, ok({})], [click(DONE), click(DONE)]);
    expect(seen.shots[1]?.[1].html).toContain(text);
    expect(sentOf(seen)).toEqual([SEND, SEND]);
    expect(reloads(seen)).toBe(1);
  });

  it('답이 늦어 시간이 지나면 끊긴 것으로 알린다', async () => {
    const seen = await steps([], [click(DONE), wait(15000)], {
      before: () => {
        vi.stubGlobal('fetch', (_url: string, { signal }: RequestInit) => new Promise((_resolve, reject) => {
          signal?.addEventListener('abort', () => reject(new DOMException('그만', 'AbortError')));
        }));
      },
    });
    expect(seen.shots[1]?.[1].html).toContain('저장하는 중…');
    expect(textOf(STATUS)).toBe(OFFLINE);
  });

  it.each<[string, Answer, string]>([
    ['거절', refuse('재단이 먼저예요'), '재단이 먼저예요'],
    ['까닭이 message 에 있는 거절', [400, { success: false, message: '공정이 없어요' }], '공정이 없어요'],
    ['까닭 없는 409', [409, {}], '다른 사람이 먼저 바꿨어요. [다시 받기]를 눌러 주세요.'],
    ['까닭 없는 500', [500, '<html>'], '처리하지 못했어요'],
    ['읽지 못한 200', [200, '<html>'], '처리하지 못했어요'],
    ['끊김', 'cut', OFFLINE],
  ])('공용 저장 함수가 없는 화면의 %s', async (_name, answer, text) => {
    const seen = await steps([answer], [click(DONE)], { noWriter: true });
    expect(sentOf(seen)).toEqual([SEND]);
    expect(textOf(STATUS)).toBe(text);
    expect(find(DONE)).toHaveProperty('disabled', false);
  });

  it('공용 저장 함수가 하나만 있으면 그것으로 보낸다', async () => {
    const seen = await steps([], [click(DONE)], {
      noWriter: true,
      before: (log: unknown[][]) => {
        vi.stubGlobal('fomsWriteFetch', async (url: string, init: RequestInit) => {
          log.push(['write-fetch', url, init]);
          return new Response('{"success": true}');
        });
      },
    });
    expect(sentOf(seen)).toEqual([SEND]);
    expect(reloads(seen)).toBe(1);
  });
});

describe('도면이 있는 주문의 공정 완료', () => {
  const PARTS = 'data-foms-sheet-parts';
  /** 묻는 창 대신 두 단추를 세운다. */
  const asks = (log: unknown[][]): void => {
    find(DONE).setAttribute(PARTS, '{}');
    let sheet: unknown;
    Object.defineProperty(window, 'FomsSheetParts', {
      configurable: true, enumerable: true,
      set: (value: unknown) => { sheet = value; },
      get: () => sheet && { ...sheet, beforeToggle: (page: Element, button: Element, done: boolean, go: () => void, no: () => void) => {
        log.push(['ask', page === button, done]);
        Object.assign(answer, { go, no });
        return true;
      } },
    });
  };
  const answer = { go: () => {}, no: () => {} };
  const yes: Step = () => answer.go();
  const no: Step = () => answer.no();
  const asked = (seen: Seen): number => seen.log.filter(([kind]) => kind === 'ask').length;

  it('묻는 동안 또 눌러도 한 번만 묻고, 그러자고 하면 저장한다', async () => {
    const seen = await steps([ok({})], [together(click(DONE), click(DONE)), yes], { before: asks });
    expect(asked(seen)).toBe(1);
    expect(sentOf(seen)).toEqual([SEND]);
  });

  it('그만두면 저장하지 않고 다시 누를 수 있다', async () => {
    const seen = await steps([], [click(DONE), no, click(DONE)], { before: asks });
    expect(asked(seen)).toBe(2);
    expect(sentOf(seen)).toEqual([]);
  });

  it('묻는 사이 단추가 사라졌으면 저장하지 않는다', async () => {
    const seen = await steps([], [click(DONE), () => find(DONE).remove(), yes], { before: asks });
    expect(asked(seen)).toBe(1);
    expect(sentOf(seen)).toEqual([]);
  });
});
