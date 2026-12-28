import { afterEach, describe, expect, it, vi } from 'vitest';
import oldText from '../../../static/js/foms/graft-cells.js?raw';
import { both, clean, click, win } from './pieces_pair';
import { fakeFetch, fresh, page } from './pieces_d_pair';

const load = () => import('../../../frontend/frame/pieces/graft-cells');

const SCREEN = `
<a data-graft-badge="pc" hidden><span data-graft-count></span></a>
<div data-graft-badge="tablet" hidden><a href="#">지식</a></div>
<div data-graft-tile hidden><b data-graft-count></b><span data-graft-labels></span></div>
<a data-graft-slot="1" data-graft-cell="pc" hidden></a>
<a data-graft-slot="2" data-graft-cell="tablet" hidden></a>
<a data-graft-slot="3" data-graft-cell="mobile" hidden></a>
<a data-graft-slot="4" hidden></a>
<a data-graft-slot="1" data-graft-cell="off" hidden></a>
<a data-graft-slot="x" hidden></a>
<div id="row">
<div data-graft-box="10" data-graft-base="5">
  <p data-graft-status></p>
  <button data-graft-act="approve">승인</button>
  <button data-graft-act="reject-open">거절</button>
  <div data-graft-reasons hidden><button data-graft-act="reject" data-graft-code="price">값</button></div>
  <div class="foms-graft-box__acts"><a href="#">고쳐서</a></div>
</div></div>`;

let log: unknown[] = [];
let decide: (url: string) => unknown;

const BADGE = { on: { pc: true, tablet: true, mobile: true }, actions: 3, total: 120, labels: ['옮기기', '전화'] };
const ITEMS = { 1: { id: 10, label: '옮기기', value_label: '11-21 오전', agent_label: '도우미' }, 2: { id: 11, label: '전화' }, 3: { id: 12 } };

function answer(badge: unknown) {
  return (url: string): unknown => {
    if (url.endsWith('/badge')) return badge;
    if (url.includes('/open?')) return { success: true, data: { items: ITEMS } };
    return decide(url);
  };
}

function prepare(badge: unknown = { success: true, data: BADGE }, screen = SCREEN): void {
  fresh();
  log = [];
  vi.useFakeTimers();
  document.body.innerHTML = screen;
  decide = () => ({ success: true, data: {} });
  fakeFetch(log, answer(badge));
}

const wait = () => vi.advanceTimersByTimeAsync(200);
const seenNow = () => [page(), log.splice(0)];

describe('접목 칸', () => {
  afterEach(clean);

  it('배지와 칩을 채우고 새 자리만 다시 묻는다', async () => {
    const [before, after] = await both(oldText, load, prepare, async () => {
      await wait();
      const seen: unknown[] = seenNow();
      document.body.insertAdjacentHTML('beforeend', '<div><a data-graft-slot="1" hidden></a><a data-graft-slot="50" hidden></a></div>');
      await wait();
      seen.push(...seenNow());
      document.body.insertAdjacentHTML('beforeend', '<p>글</p>');
      await wait();
      seen.push(...seenNow());
      document.querySelector('[data-graft-slot="x"]')!.setAttribute('data-graft-slot', '60');
      for (const name of ['foms:erp-shell-fragment-swapped', 'foms:main-content-swapped']) document.dispatchEvent(new Event(name));
      await wait();
      await win.FOMS_GRAFT_CELLS.scan();
      seen.push(...seenNow());
      return seen;
    });
    expect(after).toEqual(before);
    expect(JSON.stringify(after)).toContain('AI 제안 · 11-21 오전');
  });

  it('백 개씩 묻는다', async () => {
    const slots = Array.from({ length: 205 }, (_, i) => `<a data-graft-slot="${i + 100}"></a>`).join('');
    const [before, after] = await both(oldText, load, () => prepare(undefined, slots), async () => { await wait(); return seenNow(); });
    expect(after).toEqual(before);
  });

  it.each([
    ['꺼진 사람', { success: true, data: { on: {}, actions: 0, total: 0 } }],
    ['막힌 답', { success: false, error: '없음' }],
    ['깨진 답', 'broken'],
    ['끊긴 연결', new Error('끊김')],
  ])('%s에게는 보이지 않는다', async (_name, badge) => {
    const [before, after] = await both(oldText, load, () => prepare(badge), async () => { await wait(); return seenNow(); });
    expect(after).toEqual(before);
  });

  it('자리가 없는 화면에서는 묻지 않는다', async () => {
    const [before, after] = await both(oldText, load, () => prepare(undefined, '<p></p>'), async () => { await wait(); return seenNow(); });
    expect(after).toEqual(before);
  });

  it.each([
    ['됨', { success: true, data: { message: '옮겼어요' } }],
    ['말 없이 됨', { success: true }],
    ['주문이 바뀜', { success: false, data: { code: 'ACTION_BASE_CHANGED' } }],
    ['이미 끝남', { success: false, data: { code: 'ACTION_NOT_OPEN' }, error: '이미 처리됨' }],
    ['까닭 있는 거절', { success: false, data: { reason: '권한 없음' } }],
    ['끊김', new Error('끊김')],
  ])('승인 답이 %s', async (_name, result) => {
    const [before, after] = await both(oldText, load, () => prepare(), async () => {
      await wait();
      decide = () => result;
      log.length = 0;
      const stopped = click('[data-graft-act="approve"]');
      const during = page();
      click('[data-graft-act="approve"]');
      await wait();
      return [stopped, during, ...seenNow()];
    });
    expect(after).toEqual(before);
  });

  it.each([
    ['됨', { success: true }],
    ['안 됨', { success: false, error: '다시' }],
  ])('거절 답이 %s', async (_name, result) => {
    const [before, after] = await both(oldText, load, () => prepare(), async () => {
      await wait();
      decide = () => result;
      log.length = 0;
      click('[data-graft-act="reject-open"]');
      const seen: unknown[] = [page()];
      click('[data-graft-act="reject-open"]');
      seen.push(page());
      click('[data-graft-act="reject"]');
      await wait();
      return [...seen, ...seenNow()];
    });
    expect(after).toEqual(before);
  });

  it('문서를 읽는 중이면 다 읽고 훑는다', async () => {
    const [before, after] = await both(oldText, load, () => {
      prepare();
      Object.defineProperty(document, 'readyState', { configurable: true, get: () => 'loading' });
    }, async () => {
      await wait();
      const seen: unknown[] = seenNow();
      Reflect.deleteProperty(document, 'readyState');
      document.dispatchEvent(new Event('DOMContentLoaded'));
      await wait();
      return [...seen, ...seenNow()];
    });
    expect(after).toEqual(before);
  });
});
