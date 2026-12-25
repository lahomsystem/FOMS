/** 올리기 전의 사진 차례를 정하는 칸. */
import { describe, expect, it, vi } from 'vitest';

import { runOld, type Note } from './confirm-kit';
import { board } from './pieces';
import { expectSame, type Options, type Stage } from './support';

const OLD = 'static/js/cs/as-attachment-order.js';
const BOX = '.as-attach-order';
const SCREEN = board('<div class="as-attach-order" hidden></div><button type="button" id="outside">바깥</button>');
const nth = (index: number, what = '') => `${BOX} [data-idx="${index}"] ${what}`.trim();
const back = (index: number) => nth(index, '[data-dir="1"]');
const front = (index: number) => nth(index, '[data-dir="-1"]');

interface Order {
  setFiles(files: File[]): void;
  addFiles(files: File[]): void;
  getFiles(): File[];
  clear(): void;
}
type Maker = { mount(box: Element, options?: object): Order; moveItem(list: unknown[], from: number, to: number): unknown[] };

const maker = (): Maker => Reflect.get(window, 'fomsAsAttachmentOrder') as Maker;
const file = (name: string, type = 'image/png') => new File(['x'], name, { type });
const FILES = [file('가.png'), file('나.pdf', 'application/pdf'), file('다.png')];

let note: Note = () => undefined;
const names = (files: File[]) => files.map((one) => one.name);
const tell = (files: File[]) => note('차례', names(files));
const mount = (options: object | undefined = { onChange: tell }): Order => maker().mount(document.querySelector(BOX) as Element, options);

function setup(more: Partial<Options> = {}): Options {
  return {
    html: SCREEN,
    scripts: [OLD],
    tools: (given) => { note = given; return {}; },
    before: () => {
      vi.spyOn(URL, 'createObjectURL').mockImplementation((one) => `blob:${encodeURIComponent((one as File).name)}`);
      vi.spyOn(URL, 'revokeObjectURL').mockImplementation((url) => { note('주소 버림', url); });
    },
    ...more,
  };
}

const drag = (name: string, data?: { effectAllowed: string }): Event => {
  const event = new Event(name, { bubbles: true, cancelable: true });
  Object.defineProperty(event, 'dataTransfer', { value: data ?? null });
  return event;
};

describe('차례 칸', () => {
  it('담고, 앞뒤로 옮기고, 빼고, 비운다', async () => {
    const { screens, log } = await expectSame(setup(), async ({ press, keep }) => {
      const order = mount();
      order.setFiles(FILES);
      keep();
      await press(back(0));
      await press(front(2));
      keep();
      await press(front(0));
      await press(back(2));
      await press(nth(1));
      await press(nth(1, '.as-attach-order__remove i'));
      keep();
      order.addFiles([file('라.png'), file('', 'image/png')]);
      note('담긴 것', names(order.getFiles()));
      keep();
      order.setFiles(FILES);
      order.clear();
    });
    expect(screens[0]).toContain('as-attach-order__name');
    expect(screens[screens.length - 1]).toContain('hidden=""');
    expect(JSON.stringify(log)).toContain('주소 버림');
  });

  it('하나씩 다 빼면 칸을 감춘다', async () => {
    await expectSame(setup(), async ({ press }) => {
      mount().setFiles([file('가.png')]);
      await press(nth(0, '.as-attach-order__remove'));
    });
  });

  it('이름에 든 따옴표와 꺾쇠는 글자로 남는다', async () => {
    const { screens } = await expectSame(setup(), () => { mount().setFiles([file('<b>"\'&.pdf', 'application/pdf'), file('<i>"&.png')]); });
    expect(screens[0]).toContain('&lt;b&gt;');
  });

  it('미리보기 주소를 못 만들거나 못 버려도 멈추지 않는다', async () => {
    await expectSame(setup({
      before: () => {
        vi.spyOn(URL, 'createObjectURL').mockImplementationOnce(() => { throw new Error('못 만듦'); }).mockImplementation(() => 'blob:x');
        vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => { throw new Error('못 버림'); });
      },
    }), ({ keep }) => {
      const order = mount();
      order.setFiles([file('가.png'), file('다.png')]);
      keep();
      order.clear();
    });
  });

  it('바뀐 것을 알릴 곳이 없어도 된다', async () => {
    await expectSame(setup(), async ({ press }) => {
      mount(undefined).setFiles(FILES);
      await press(back(0));
    });
  });

  it('자리를 벗어나면 받은 목록을 그대로 둔다', async () => {
    await expectSame(setup(), () => {
      const list = [1, 2, 3];
      for (const [from, to] of [[0, 0], [-1, 1], [1, -1], [3, 1], [1, 3], [0, 2], [2, 0]] as const) {
        const moved = maker().moveItem(list, from, to);
        note('옮김', [moved, moved === list]);
      }
    });
  });

  it('끌어다 놓아 차례를 바꾼다', async () => {
    const { log } = await expectSame(setup(), async ({ send }) => {
      mount().setFiles(FILES);
      const data = { effectAllowed: '' };
      note('막힘', [await send(nth(0), drag('dragover')), await send(nth(0), drag('drop'))]);
      await send(nth(0), drag('dragstart', data));
      note('끌기', data.effectAllowed);
      note('막힘', [await send(BOX, drag('drop')), await send(nth(2), drag('dragover'))]);
      await send(nth(2), drag('drop'));
      await send(nth(1), drag('dragstart'));
      await send(BOX, drag('dragend'));
      await send(nth(0), drag('drop'));
      await send(BOX, drag('dragstart'));
      await send(nth(0), drag('drop'));
    });
    expect(JSON.stringify(log)).toContain('["차례",["나.pdf","다.png","가.png"]]');
  });

  it('칸이 body 에 남으면 화면을 옮겨도 눌린다', async () => {
    const { log } = await expectSame(setup(), async ({ press, swap }: Stage) => {
      const box = document.createElement('div');
      box.id = 'drawer';
      document.body.append(box);
      maker().mount(box, { onChange: tell }).setFiles(FILES);
      await swap('<main>다른 화면</main>');
      await press('#drawer [data-idx="0"] [data-dir="1"]');
      await swap(SCREEN);
      await press('#drawer [data-idx="0"] .as-attach-order__remove');
    });
    expect(log.filter((one) => (one as unknown[])[0] === '차례')).toHaveLength(3);
  });
});

describe('옛 스크립트와 한 문서에 있을 때', () => {
  const start = async (): Promise<void> => {
    vi.stubGlobal('fetch', async () => new Response('{}'));
    vi.resetModules();
    await import('../../../frontend/as_board/main');
  };
  const forget = (): void => {
    for (const name of ['fomsAsAttachmentOrder', '__AS_ATTACH_ORDER_BOUND', 'fomsHub']) Reflect.deleteProperty(window, name);
  };

  it('옛것이 먼저 내놓았으면 덮지 않는다', async () => {
    forget();
    runOld(OLD);
    const old = maker();
    document.body.innerHTML = SCREEN;
    await start();
    expect(maker()).toBe(old);
    forget();
  });

  it('새것이 먼저여도 칸 하나는 한 번만 움직이고, 화면을 다시 열어도 내놓은 것이 있다', async () => {
    forget();
    document.body.innerHTML = SCREEN;
    await start();
    const first = maker();
    document.body.innerHTML = SCREEN;
    await start();
    expect(maker()).not.toBe(first);
    runOld(OLD);
    const changes: string[][] = [];
    maker().mount(document.querySelector(BOX) as Element, { onChange: (files: File[]) => changes.push(names(files)) }).setFiles(FILES);
    document.querySelector<HTMLElement>(back(0))?.click();
    expect(changes).toEqual([['가.png', '나.pdf', '다.png'], ['나.pdf', '가.png', '다.png']]);
    forget();
  });
});
