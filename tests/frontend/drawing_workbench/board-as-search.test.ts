/** 찾는 칸에서 판에 없는 지난 주문을 찾는 일. 같은 시험을 옛 스크립트와 새 엔트리에 함께 건다. */
import { describe, expect, it, vi } from 'vitest';
import { need, textOf, textsOf } from '../support/screen';
import { cut, delayed, json, page, type Reply, type Server, startServer } from '../support/server';
import { answered, BOTH, row, type Run, showBoard, SWAPPED, swapBoard, type } from './board-screen';

const URL = 'GET /erp/api/drawing-workbench/as-search';
const PANEL = '[data-b4-as]';
const FAILED = '지난 기록은 지금 찾지 못했어요. 잠시 뒤 다시 입력해 주세요.';

const item = (id: number, more: object = {}): object => (
  { id, customer: `CLAUDE-TEST-${id}`, stage_label: '시공 완료', as_open: false, url: `/erp/drawing-workbench/${id}`, ...more }
);
const items = (...list: unknown[]): ReturnType<typeof json> => json({ success: true, data: { items: list }, error: null });

interface Page {
  root: HTMLElement;
  server: Server;
  /** `fetch` 에 넘긴 설정. */
  options: RequestInit[];
}

async function open(run: Run, reply: Reply, rows: unknown = [row(1, 'WAITING')], before?: (root: HTMLElement) => void): Promise<Page> {
  const server = startServer();
  server.on(URL, reply);
  const options: RequestInit[] = [];
  const send = window.fetch;
  vi.stubGlobal('fetch', (url: string, init: RequestInit) => {
    options.push(init);
    return send(url, init);
  });
  const { root } = await showBoard(run, rows, { before });
  return { root, server, options };
}

async function wait(ms = 300): Promise<void> {
  vi.advanceTimersByTime(ms);
  await answered();
}

const queries = (server: Server): string[] => server.sentTo(URL).map((sent) => sent.query.q!);

describe('찾은 목록의 모양', () => {
  it('새 화면은 옛 화면과 글자 하나까지 같다', async () => {
    const answers = [
      items(item(7), item(8, { as_open: true, customer: '<b>CLAUDE-TEST</b>' }), item(1), null, item(9, { customer: '', stage_label: '', url: '//evil.test' })),
      items(), json({ success: true }), json({ success: true, data: { items: 3 } }), json({ success: false, error: { message: '까닭' } }), json(null), page(502),
      json({ success: true, data: { items: [item(5)] } }, 500),
    ];
    const views: string[][] = [];
    for (const [, run] of BOTH) {
      vi.spyOn(console, 'error').mockImplementation(() => undefined);
      const seen: string[] = [];
      let turn = 0;
      const { root } = await open(run, () => answers[turn++]!);
      for (const text of answers.map((_, i) => `찾기 ${i}`)) {
        type(root, text);
        await wait();
        seen.push(need(root, PANEL).outerHTML);
      }
      views.push(seen);
    }
    expect(new Set(views[0]).size).toBe(4);
    expect(views[1]).toEqual(views[0]);
  });
});

describe.each(BOTH)('%s 지난 주문 찾기', (_, run) => {
  it('0.3초를 멈추면 찾고, 판에 있는 주문은 뺀다', async () => {
    const { root, server, options } = await open(run, () => items(item(1), item(7, { as_open: true })));
    type(root, ' 가 & 나 ');
    await wait(299);
    expect(server.requests).toHaveLength(0);
    await wait(1);
    expect(queries(server)).toEqual(['가 & 나']);
    expect(options[0]).toMatchObject({ credentials: 'same-origin', headers: { Accept: 'application/json' } });
    expect(need(root, PANEL).hidden).toBe(false);
    expect(textsOf(root, `${PANEL} > *`)).toEqual(['지난 기록에서 찾았어요 · 누르면 주문 화면으로 가요', 'CLAUDE-TEST-7 #7 · 시공 완료AS 도면 진행 중']);
    expect(need(root, `${PANEL} a`).getAttribute('href')).toBe('/erp/drawing-workbench/7');
  });

  it('잇달아 치면 마지막 글로 한 번만 찾는다', async () => {
    const { root, server } = await open(run, () => items(item(7)));
    for (const text of ['가나', '가나다', '가나다라']) {
      type(root, text);
      vi.advanceTimersByTime(200);
    }
    await wait();
    expect(queries(server)).toEqual(['가나다라']);
  });

  it('두 글자가 안 되면 찾지 않고 목록을 감춘다', async () => {
    const { root, server } = await open(run, () => items(item(7)));
    type(root, '가나');
    await wait();
    expect(need(root, PANEL).hidden).toBe(false);
    type(root, '가  ');
    expect([need(root, PANEL).hidden, need(root, PANEL).innerHTML]).toEqual([true, '']);
    type(root, '가나');
    type(root, '');
    await wait();
    expect(server.requests).toHaveLength(1);
  });

  it('찾은 것이 없거나 모두 판에 있으면 감춘다', async () => {
    const { root } = await open(run, ({ query }) => (query.q === '없음' ? items() : items(item(1))));
    for (const text of ['없음', '있음']) {
      type(root, text);
      await wait();
      expect(need(root, PANEL).hidden).toBe(true);
    }
  });

  it.each<[string, Reply]>([
    ['서버가 거절하면', () => json({ success: false, error: '까닭' }, 500)],
    ['JSON 이 아니면', () => page(502)],
    ['연결이 끊기면', () => cut],
  ])('%s 찾지 못했다고 적는다', async (_name, reply) => {
    const log = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    const { root } = await open(run, reply);
    type(root, '가나');
    await wait();
    expect(textOf(root, PANEL)).toBe(FAILED);
    expect(log).toHaveBeenCalledWith('[drawing-board-as-search]', expect.anything());
    expect(need(root, PANEL).hidden).toBe(false);
  });

  it('늦게 온 앞의 답은 버리고, 앞의 요청은 거둔다', async () => {
    const first = delayed();
    const { root, options } = await open(run, ({ query }) => (query.q === '첫째' ? first.reply : items(item(8))));
    type(root, '첫째');
    await wait();
    type(root, '둘째');
    await wait();
    first.send(items(item(7)));
    await answered();
    expect(options.map((one) => one.signal!.aborted)).toEqual([true, false]);
    expect(textsOf(root, `${PANEL} .no`)).toEqual(['#8']);
  });

  it('답을 기다리다 글을 지우면 요청을 거두고 목록을 띄우지 않는다', async () => {
    const log = vi.spyOn(console, 'error');
    const late = delayed();
    const { root, options } = await open(run, () => late.reply);
    type(root, '가나');
    await wait();
    type(root, '');
    late.send(json({ success: false }));
    await answered();
    expect([options[0]!.signal!.aborted, need(root, PANEL).hidden]).toEqual([true, true]);
    expect(log).not.toHaveBeenCalled();
  });

  it('브라우저가 요청을 거두면 실패로 적지 않는다', async () => {
    const { root } = await open(run, () => () => { throw new DOMException('거둠', 'AbortError'); });
    type(root, '가나');
    await wait();
    expect([need(root, PANEL).hidden, need(root, PANEL).innerHTML]).toEqual([true, '']);
  });

  it('줄이 깨져 와도 찾은 것을 모두 보인다', async () => {
    const { root } = await open(run, () => items(item(1), item(7)), '{깨짐');
    type(root, '가나');
    await wait();
    expect(textsOf(root, `${PANEL} .no`)).toEqual(['#1', '#7']);
  });

  it('판이 켜지며 찾는 칸을 비우므로 적혀 있던 글로는 찾지 않는다', async () => {
    const { root, server } = await open(run, () => items(), [], (board) => { need<HTMLInputElement>(board, '[data-b4-q]').value = '가나'; });
    await wait();
    expect([need<HTMLInputElement>(root, '[data-b4-q]').value, server.requests.length]).toEqual(['', 0]);
  });

  it('이미 켜진 판에 글이 적혀 있으면 바로 찾는다', async () => {
    const { server } = await open(run, () => items(), [], (board) => {
      board.setAttribute('data-b4-bound', '1');
      need<HTMLInputElement>(board, '[data-b4-q]').value = ' 가나 ';
    });
    await wait();
    expect(queries(server)).toEqual(['가나']);
  });

  it('찾기 전에 화면을 갈아 끼우고 다시 돌아도 새 판은 한 번만 찾는다', async () => {
    const { root, server } = await open(run, () => items(item(7)));
    type(root, '옛 글');
    const next = swapBoard([row(1, 'WAITING')]);
    await run();
    document.dispatchEvent(new Event(SWAPPED));
    await wait();
    expect(need(next, PANEL).hidden).toBe(true);
    type(next, '새 글');
    await wait();
    expect(queries(server)).toEqual(['옛 글', '새 글']);
    expect(textsOf(next, `${PANEL} .no`)).toEqual(['#7']);
  });

  it('목록 자리가 없는 화면에서는 쉰다', async () => {
    const { root, server } = await open(run, () => items(), [], (board) => { need(board, PANEL).remove(); });
    type(root, '가나');
    await wait();
    expect(server.requests).toHaveLength(0);
  });
});
