/** 내 수수료: 도면을 눌렀을 때 옛 스크립트와 새 스크립트가 공통 사진 창에 같은 것을 넘기는지 견준다. */

import { readFileSync } from 'node:fs';
import { afterEach, expect, it, vi } from 'vitest';
import { need } from '../support/screen';

const OLD_SCRIPT = readFileSync('static/js/sales_commission/my-commission-drawings.js', 'utf8');
const PAGE = `
  <div class="foms-mc">
    <p class="foms-mc__formula">셈</p>
    <div data-foms-mc-drawings>
      <a href="/a" data-foms-mc-drawing data-view-url="/view/a" data-download-url="/down/a" data-filename="가.png" data-key="k/a"><img alt=""></a>
      <a href="" data-foms-mc-drawing><img alt=""></a>
      <a href="/c" data-foms-mc-drawing><img alt=""></a>
      <a class="is-file" href="/d"><span>파일</span></a>
    </div>
    <div data-foms-mc-drawings><a href="" data-foms-mc-drawing><img alt=""></a></div>
  </div>
  <div id="global-image-viewer" aria-hidden="true"></div>`;

/** 화면을 새로 열어 고른 것을 누르고, 사진 창이 받은 것과 링크가 그대로 열리는지를 준다. */
async function click(run: () => unknown, target: string, hasViewer: boolean) {
  document.body.innerHTML = PAGE;
  const open = vi.fn(() => need(document, '#global-image-viewer').setAttribute('aria-hidden', 'false'));
  window.GlobalImageViewer = hasViewer ? { open, close: () => undefined } : undefined;
  await run();
  const event = new MouseEvent('click', { bubbles: true, cancelable: true });
  need(document, target).dispatchEvent(event);
  return { opened: open.mock.calls, linkFollowed: !event.defaultPrevented };
}

async function expectSame(target: string, hasViewer = true) {
  const old = await click(runOld, target, hasViewer);
  vi.resetModules();
  const now = await click(() => import('../../../frontend/commission/my'), target, hasViewer);
  expect(now).toEqual(old);
  return now;
}

/** 옛 스크립트는 문서에 귀를 단다. 새 스크립트를 볼 때 함께 움직이지 않도록 한 번 듣고 떼어지게 한다. */
function runOld(): void {
  const listen = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((type: string, heard: EventListenerOrEventListenerObject) => listen(type, heard, { once: true }));
  new Function(OLD_SCRIPT)();
  vi.restoreAllMocks();
  Reflect.deleteProperty(window, '__FOMS_MC_DRAWINGS_BOUND');
}

afterEach(() => { window.GlobalImageViewer = undefined; });

it('도면을 누르면 같은 줄의 도면을 모두 넘기고 누른 장부터 연다', async () => {
  const { opened, linkFollowed } = await expectSame('[data-key="k/a"] img');
  expect(opened).toHaveLength(1);
  expect(linkFollowed).toBe(false);
});

it('뒤쪽 장을 눌러도 같은 자리를 연다', () => expectSame('[href="/c"] img'));

it('사진 창이 없으면 링크가 그대로 새 탭에서 열린다', async () => {
  expect((await expectSame('[href="/c"] img', false)).linkFollowed).toBe(true);
});

it('파일 링크, 다른 곳, 열 주소가 없는 도면에서는 사진 창을 열지 않는다', async () => {
  for (const target of ['.is-file span', '.foms-mc__formula', '[data-foms-mc-drawings]:last-child img']) {
    expect((await expectSame(target)).opened).toEqual([]);
  }
});
