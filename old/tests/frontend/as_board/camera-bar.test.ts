/** 휴대폰의 바로 찍기 줄. */
import { describe, expect, it, vi } from 'vitest';

import { runOld, type Note } from './confirm-kit';
import { board } from './pieces';
import { expectSame, type Options } from './support';

const OLD = 'static/js/foms/as-camera-bar.js';
const OPEN = '[data-foms-as-camera-open]';
const CLOSE = '[data-foms-as-camera-close]';
const MODAL = '<div id="foms-as-camera-modal" hidden><button type="button" data-foms-as-camera-close>✕</button><button type="button" data-foms-as-camera-close id="second">닫기</button></div>';
const SCREEN = board(`<section><button type="button" data-foms-as-camera-open><i>촬영</i></button>${MODAL}</section>`);

let note: Note = () => undefined;
const capture: Options['tools'] = (given) => ({ FOMSPhotoCapture: { initPhotoCapture: (root: Element) => given('사진 도구', root.id) } });
const shown = () => [document.getElementById('foms-as-camera-modal')?.hidden, document.body.classList.contains('foms-as-camera-open')];
/** 화면이 켜지며 늘 나가는 요청은 빼고 사진 도구를 켠 기록만 본다. */
const turned = (log: unknown[]) => log.filter((one) => (one as unknown[])[0] === '사진 도구');
/** body 의 표시는 화면 글에 담기지 않아 따로 적는다. */
const tell = (): void => note('창 상태', shown());
const states = (log: unknown[]) => log.filter((one) => (one as unknown[])[0] === '창 상태').map((one) => (one as unknown[])[1]);
const setup = (more: Partial<Options> = {}): Options => ({
  html: SCREEN,
  scripts: [OLD],
  ...more,
  tools: (given) => {
    note = given;
    return (more.tools ?? capture)?.(given) ?? {};
  },
});

describe('바로 찍기', () => {
  it('단추로 창을 열고 두 닫기 단추로 닫는다', async () => {
    const { log } = await expectSame(setup(), async ({ press }) => {
      await press(`${OPEN} i`);
      tell();
      await press(CLOSE);
      tell();
      await press(OPEN);
      await press('#second');
      tell();
    });
    expect(turned(log)).toEqual([['사진 도구', 'foms-as-camera-modal']]);
    expect(states(log)).toEqual([[false, true], [true, false], [true, false]]);
  });

  it.each<[string, Options['tools']]>([['도구가 없', () => ({})], ['도구에 켜는 함수가 없', () => ({ FOMSPhotoCapture: {} })]])('%s어도 열린다', async (_name, tools) => {
    const seen: boolean[][] = [];
    await expectSame(setup({ tools }), async ({ press }) => {
      await press(OPEN);
      seen.push(shown() as boolean[]);
      await press(CLOSE);
    });
    expect(seen).toEqual([[false, true], [false, true]]);
  });

  it.each([['창이', board('<button type="button" data-foms-as-camera-open></button>')], ['단추가', board(MODAL)]])('%s 없으면 아무것도 달지 않는다', async (_name, html) => {
    const { log } = await expectSame(setup({ html }));
    expect(turned(log)).toEqual([]);
  });

  it('옛것이 먼저 달았으면 다시 달지 않는다', async () => {
    const { log } = await expectSame(setup({ scripts: [], before: () => { runOld(OLD); } }), async ({ press }) => {
      await press(OPEN);
      tell();
      await press(CLOSE);
    });
    expect(turned(log)).toHaveLength(1);
    expect(states(log)).toEqual([[false, true]]);
  });

  it('새것이 먼저 달았으면 뒤에 켜진 옛것이 다시 달지 않는다', async () => {
    const { log } = await expectSame(setup(), async ({ press }) => {
      runOld(OLD);
      await press(OPEN);
      tell();
    });
    expect(turned(log)).toHaveLength(1);
    expect(states(log)).toEqual([[false, true]]);
  });
});

describe('화면을 옮길 때', () => {
  it('새 창에 다시 달고, 열린 채 떠난 body 표시는 옛것처럼 남는다', async () => {
    const turns: string[] = [];
    vi.stubGlobal('fetch', async () => new Response('{}'));
    Reflect.set(window, 'FOMSPhotoCapture', { initPhotoCapture: (root: Element) => turns.push(root.id) });
    const open = async (): Promise<void> => {
      document.body.innerHTML = SCREEN;
      vi.resetModules();
      await import('../../../frontend/as_board/main');
    };
    await open();
    document.querySelector<HTMLElement>(OPEN)?.click();
    await open();
    expect(shown()).toEqual([true, true]);
    document.querySelector<HTMLElement>(OPEN)?.click();
    document.querySelector<HTMLElement>(CLOSE)?.click();
    expect([turns.length, shown()]).toEqual([2, [true, false]]);
    Reflect.deleteProperty(window, 'FOMSPhotoCapture');
  });
});
