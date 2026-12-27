import { beforeEach, describe, expect, it, vi } from 'vitest';

import { board, row, table } from './pieces';
import { choose, fileDrag, paste } from './photo-events';
import { cell, chart, entry, html, ordering, picture, uploads } from './records';
import { expectSame, json, late, type Options, type Stage } from './support';

const OPEN = 'GET /erp/as/timeline/7';
const LOG = 'POST /api/orders/7/as/log';
const DOCK = '.as-rchart-dock';
const INPUT = '.as-rchart-dock__file';
const ITEM = '[data-log-id="L1"]';
const STAGE = '.as-rchart-row__stage';
const FRESH = chart(entry('L9', '새로 받은 기록') + entry('L1'));
const answers = { [LOG]: json({ success: true, html: entry('L9'), entry: { id: 'L9' } }), [OPEN]: html(FRESH) };
const screen = board(table(row({ timeline: cell() })) + chart());
type Tools = NonNullable<Options['tools']>;
const both: Tools = (note) => ({ ...uploads(note), ...ordering(note) });
/** 차례 칸을 붙이지 못하는 화면. 새 화면은 이미 걸린 것을 덮지 않아 옛것과 같은 처지가 된다. */
const noOrder: Tools = (note) => ({ ...uploads(note), fomsAsAttachmentOrder: { mount: () => null } });
const count = (log: unknown[], what: string): number => log.filter((one) => Array.isArray(one) && one[0] === what).length;

const TEXT = `${DOCK} .as-timeline__text`;

/** 폼에 바로 보내지 않고 글 칸에서 저장한다. happy-dom 에서는 폼이 스스로를 찾으면 다른 것이 나와, 폼에 붙여 둔 것을 잃는다. */
async function save({ put, key }: Stage): Promise<void> {
  await put(TEXT, '사진 붙임');
  await key(TEXT, 'Enter', { ctrlKey: true });
}

beforeEach(() => {
  URL.createObjectURL = vi.fn(() => 'blob:그림');
});

describe('새 기록에 사진 붙이기', () => {
  it.each([['차례 칸이 있을 때', both], ['차례 칸이 없을 때', noOrder]] as const)('%s 고른 사진을 기록 뒤에 올린다', async (_name, tools) => {
    const { log } = await expectSame({ html: screen, answers, tools }, async (stage) => {
      await stage.send(INPUT, choose(INPUT, picture('가.png'), picture('나.pdf', 'application/pdf')));
      stage.keep();
      await save(stage);
    });
    expect(count(log, LOG)).toBe(1);
    expect(JSON.stringify(log)).toContain('"files":["가.png","나.pdf"]');
  });

  it('붙여 넣은 그림에 이름을 붙이고 0.7초 동안 깜빡인다', async () => {
    const { log, screens } = await expectSame({ html: screen, answers, tools: both }, async (stage) => {
      await stage.send(TEXT, paste(picture('a', 'image/jpeg'), picture('b'), '글'));
      stage.keep();
      await stage.pass(700);
      stage.keep();
      await save(stage);
    });
    expect(screens[0]).toContain('capture-20261215010000.jpg, capture-20261215010000-2.png');
    expect(screens[0]).toContain('is-paste-hit');
    expect(screens[1]).not.toContain('is-paste-hit');
    expect(count(log, '올리기')).toBe(1);
  });

  it('도면으로 골라 두면 도면으로 올린다', async () => {
    const drawn = screen.replace('data-as-kind="" aria-pressed="true"', 'data-as-kind="" aria-pressed="false"')
      .replace(/data-as-kind="drawing" aria-pressed="false"/, 'data-as-kind="drawing" aria-pressed="true"');
    const { log } = await expectSame({ html: drawn, answers, tools: both }, async (stage) => {
      await stage.send(TEXT, fileDrag('drop', picture('도면.png')));
      await save(stage);
    });
    expect(JSON.stringify(log)).toContain('"asKind":"drawing"');
  });

  it('글만 붙여 넣으면 막지 않는다', async () => {
    const passed: boolean[] = [];
    await expectSame({ html: screen, tools: both }, async ({ send }) => { passed.push(await send(TEXT, paste('글'))); });
    expect(passed).toEqual([true, true]);
  });

  it('차트 밖에 붙여 넣은 그림은 넘긴다', async () => {
    const passed: boolean[] = [];
    await expectSame({ html: screen, tools: both }, async ({ send }) => { passed.push(await send('#as-dashboard-table', paste(picture('a')))); });
    expect(passed).toEqual([true, true]);
  });

  it('파일 단추를 누르면 파일 칸을 연다', async () => {
    await expectSame({ html: screen }, async ({ press, keep }) => {
      document.querySelector(INPUT)?.addEventListener('click', (e) => { (e.target as Element).setAttribute('data-opened', '1'); });
      await press('.as-rchart-dock__pick');
      keep();
      expect(document.querySelector(INPUT)?.getAttribute('data-opened')).toBe('1');
    });
  });

  it('몇 장이 실패하면 다시 올리는 법을 알린다', async () => {
    const { log } = await expectSame({ html: screen, answers, tools: (note) => ({ ...uploads(note, 1), ...ordering(note) }) }, async (stage) => {
      await stage.send(INPUT, choose(INPUT, picture('가.png'), picture('나.png')));
      await save(stage);
    });
    expect(JSON.stringify(log)).toContain('첨부 1건 업로드 실패');
  });

  it('올리는 도구가 없으면 알리고 기록은 남긴다', async () => {
    const { log, screens } = await expectSame({ html: screen, answers, tools: ordering }, async (stage) => {
      await stage.send(INPUT, choose(INPUT, picture('가.png')));
      await save(stage);
    });
    expect(JSON.stringify(log)).toContain('업로드 모듈을 불러오지 못했습니다.');
    expect(screens[0]).toContain('새로 받은 기록');
  });

  it.each(['<main>다른 화면</main>', screen])('기록을 저장하는 동안 화면을 옮겨도 사진은 올라간다', async (next) => {
    const slow = { ...answers, [LOG]: late(500, answers[LOG]) };
    const { log } = await expectSame({ html: screen, answers: slow, tools: both }, async (stage) => {
      await stage.send(INPUT, choose(INPUT, picture('가.png')));
      await save(stage);
      await stage.swap(next);
      await stage.pass(500);
    });
    expect(count(log, '올리기')).toBe(1);
  });
});

describe('끌어다 놓기', () => {
  it.each([DOCK, ITEM])('%s 위로 끌면 표시하고 벗어나면 지운다', async (selector) => {
    const { screens } = await expectSame({ html: screen, tools: both }, async ({ send, keep }) => {
      await send(selector, fileDrag('dragover'));
      keep();
      await send(selector, fileDrag('dragleave'));
    });
    expect(screens[0]).toContain('is-drop-over');
    expect(screens[1]).not.toContain('is-drop-over');
  });

  it('기록 줄에 놓으면 올리기 칸을 열어 담는다', async () => {
    const { screens } = await expectSame({ html: screen, tools: both }, async ({ send, pass }) => {
      await send(ITEM, fileDrag('dragover'));
      await send(ITEM, fileDrag('drop', picture('가.png')));
      await send(STAGE, fileDrag('drop', picture('나.png')));
      await pass(700);
    });
    expect(screens[0]).toContain('가.png, 나.png');
  });

  it.each([DOCK, ITEM])('%s 에 빈손으로 놓으면 아무 일도 없다', async (selector) => {
    const { log } = await expectSame({ html: screen, tools: both }, async ({ send }) => { await send(selector, fileDrag('drop')); });
    expect(log).toHaveLength(1);
  });

  it('받을 자리가 아니면 막지 않는다', async () => {
    const passed: boolean[] = [];
    await expectSame({ html: screen, tools: both }, async ({ send }) => {
      for (const name of ['dragover', 'drop']) passed.push(await send('#as-dashboard-table', fileDrag(name, picture('가.png'))));
    });
    expect(passed).toEqual([true, true, true, true]);
  });
});

describe('적은 기록에 사진 더 붙이기', () => {
  const FILES = '<div class="as-rchart-row__files"><div class="as-rchart-file-wrap" data-attachment-id="3"></div></div>';
  const kept = board(table(row({ timeline: cell() })) + chart(entry('L1', '있던 기록', FILES)));

  it('있던 사진 뒤 번호로 올리고 차트를 다시 받는다', async () => {
    const { log, screens } = await expectSame({ html: kept, answers, tools: both }, async ({ press, send, keep }) => {
      await press('.as-tl-item__attach');
      keep();
      await send(STAGE, paste(picture('a')));
      await press('.as-rchart-row__stage-send');
    });
    expect(screens[0]).toContain('캡처는 Ctrl+V');
    expect(JSON.stringify(log)).toContain('"sortOrders":[1]');
    expect(screens[1]).toContain('새로 받은 기록');
  });

  it.each(['cancel', 'send'])('빈 칸에서 %s 를 누르면 칸을 닫는다', async (button) => {
    const { log, screens } = await expectSame({ html: kept, tools: both }, async ({ press }) => {
      await press('.as-tl-item__attach');
      await press(`.as-rchart-row__stage-${button}`);
    });
    expect(count(log, '올리기')).toBe(0);
    expect(screens[0]).not.toContain('as-rchart-row__stage');
  });

  it('차례 칸이 없으면 붙여 넣는 대로 올린다', async () => {
    const { log } = await expectSame({ html: kept, answers, tools: noOrder }, async ({ press, send }) => {
      await press('.as-tl-item__attach');
      await send(STAGE, paste(picture('a')));
    });
    expect(count(log, '올리기')).toBe(1);
  });

  it('클립을 두 번 눌러도 칸은 하나다', async () => {
    const { screens } = await expectSame({ html: kept, tools: both }, async ({ press }) => {
      await press('.as-tl-item__attach');
      await press('.as-tl-item__attach');
    });
    expect(screens[0]?.split('as-rchart-row__stage-pick')).toHaveLength(2);
  });

  it('파일 단추로 고른 것도 담는다', async () => {
    const { screens } = await expectSame({ html: kept, tools: both }, async ({ press, settle }) => {
      const pickers: HTMLInputElement[] = [];
      const make = document.createElement.bind(document);
      document.createElement = ((name: string) => {
        const made = make(name);
        if (name === 'input') pickers.push(made as HTMLInputElement);
        return made;
      }) as typeof document.createElement;
      await press('.as-tl-item__attach');
      await press('.as-rchart-row__stage-pick');
      Reflect.deleteProperty(document, 'createElement');
      const picker = pickers.pop();
      expect([picker?.type, picker?.multiple, picker?.accept]).toEqual(['file', true, 'image/*,video/*,.pdf,.doc,.docx']);
      Object.defineProperty(picker, 'files', { value: [picture('고른 것.png')] });
      picker?.dispatchEvent(new Event('change'));
      await settle();
    });
    expect(screens[0]).toContain('고른 것.png');
  });
});
