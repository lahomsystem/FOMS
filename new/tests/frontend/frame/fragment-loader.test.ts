/** 칸에 조각을 받아 넣는 일이 옛 로더와 같은지 본다. */
import { expect, test, vi } from 'vitest';
import oldText from '../../../static/js/foms/fragment-loader.js?raw';
import { page, run, same, type Pair, type Stage } from './head_old_and_new';

interface Reply { status?: number; html?: string }
let replies: { ok: (reply?: Reply) => Promise<void>; fail: () => Promise<void> }[] = [];

const settle = (): Promise<unknown> => vi.advanceTimersByTimeAsync(0);
const box = (): HTMLElement => document.getElementById('box')!;

const pair: Pair = {
  old: () => run(oldText),
  now: () => import('../../../frontend/frame/shell/fragment-loader'),
  names: ['FomsFragmentLoader', 'fetch', '__ran'],
  prepare: (note) => {
    Object.assign((window as unknown as { happyDOM: { settings: object } }).happyDOM.settings,
      { disableJavaScriptFileLoading: true, handleDisabledFileLoadingAsSuccess: true });
    replies = [];
    document.body.innerHTML = '<div id="box">처음</div>';
    page.fetch = (url: string, init: object) => new Promise((resolve, reject) => {
      note('요청', url, init);
      replies.push({
        ok: async ({ status = 200, html = '' } = {}) => {
          resolve({ status, ok: status < 400, text: () => Promise.resolve(html) });
          await settle();
        },
        fail: async () => { reject(new TypeError('끊김')); await settle(); },
      });
    });
    document.addEventListener('foms:erp-shell-fragment-swapped', (event) => note('넣음', (event as CustomEvent).detail, box().scrollTop));
  },
};

const load = (...args: unknown[]): void => { page.FomsFragmentLoader.load(...args); };
/** 줄바꿈 때문에 생긴 빈칸만 빼고 적는다. */
const look = ({ note }: Stage): void => note('칸', box().innerHTML.replace(/>\s+</g, '><'), box().scrollTop);

test('받는 동안 글을 보이고, 받으면 넣고 맨 위로 올린다', async () => {
  const log = await same(pair, async (stage) => {
    load(box(), '/a?x=1', { loadingText: '주문 상세 로딩 중…', requestedWith: 'tablet', source: 'sheet' });
    look(stage);
    box().scrollTop = 30;
    await replies[0]!.ok({ html: '<p>주문</p>' });
    look(stage);
  });
  expect(log[1]![1]).toContain('주문 상세 로딩 중…');
  expect(log[2]).toEqual(['넣음', { source: 'sheet', url: '/a?x=1' }, 30]);
  expect(log[3]).toEqual(['칸', '<p>주문</p>', 0]);
});

test.each([undefined, null, {}])('고를 것을 %j 로 주면 처음 값을 쓴다', async (options) => {
  const log = await same(pair, async (stage) => {
    load(box(), '/a', options);
    look(stage);
    await replies[0]!.ok();
    look(stage);
  });
  expect(log[0]![2]).toMatchObject({ headers: { 'X-Requested-With': 'foms-fragment-loader' } });
});

test('칸이나 주소가 없으면 아무것도 안 한다', async () => {
  expect(await same(pair, () => { load(null, '/a'); load(box(), ''); })).toEqual([]);
});

test.each(['/erp/tablet-sheet/37/view', '/erp/other/37'])('볼 권한이 없으면 까닭을 적는다: %s', async (url) => {
  const log = await same(pair, async (stage) => {
    load(box(), url);
    await replies[0]!.ok({ status: 403 });
    look(stage);
  });
  expect(log.map(([name]) => name)).toEqual(['요청', 'error', '칸']);
  expect(String(log[2]![1]).includes('/erp/orders/37/mobile')).toBe(url.includes('tablet-sheet'));
});

test.each([500, 404, 0])('답이 %i 이면 다시 시도할 단추를 보인다', async (status) => {
  const log = await same(pair, async (stage) => {
    load(box(), '/a', { source: 's', requestedWith: 'r' });
    await (status ? replies[0]!.ok({ status }) : replies[0]!.fail());
    look(stage);
    box().querySelector('button')!.click();
    look(stage);
    await replies[1]!.ok({ html: '<p>됨</p>' });
    look(stage);
  });
  expect(log.filter(([name]) => name === '요청')).toHaveLength(2);
  expect(log[log.length - 1]![1]).toBe('<p>됨</p>');
});

test('늦게 온 앞 답과 앞 실패를 버린다', async () => {
  const log = await same(pair, async (stage) => {
    ['/a', '/b', '/c'].forEach((url) => load(box(), url));
    await replies[2]!.ok({ html: '<p>셋</p>' });
    await replies[0]!.ok({ html: '<p>하나</p>' });
    await replies[1]!.fail();
    look(stage);
  });
  expect(log.slice(3).map(([name]) => name)).toEqual(['넣음', '칸']);
});

test('파일은 문서마다 한 번, 줄 안 스크립트는 매번 새로 만든다', async () => {
  const html = '<script src="/js/one.js" defer data-k="1"></script><script src="/js/page.js"></script><script type="application/json" id="data">{"a":1}</script>';
  const log = await same(pair, async (stage) => {
    document.head.innerHTML = '<script src="/js/page.js"></script>';
    for (const url of ['/a', '/b']) {
      load(box(), url);
      await replies[replies.length - 1]!.ok({ html });
      look(stage);
    }
  });
  const boxes = log.filter(([name]) => name === '칸').map((line) => String(line[1]));
  expect(boxes[0]).toContain('/js/one.js');
  expect(boxes[0]).not.toContain('/js/page.js');
  expect(boxes[1]).not.toContain('/js/one.js');
  expect(boxes[1]).toContain('{"a":1}');
});
