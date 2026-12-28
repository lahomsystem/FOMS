import { expect, onTestFinished, test, vi } from 'vitest';
import { need, press } from '../support/screen';

/** 문서에 단추 처리를 다는 모듈이라, 시험마다 새로 불러 새 문서에 단다. */
async function open({ hash = '', first = 'order' } = {}) {
  vi.resetModules();
  const page = document.createElement('main');
  page.innerHTML = `<button data-pp-tab="order"></button><div data-pp-tabs="${first}"><button data-pp-tab="drawing"></button>
    <button data-pp-tab="completion" disabled></button></div>
    <section data-pp-tab-panel="order"></section><section data-pp-tab-panel="drawing" hidden></section><section data-pp-tab-panel="completion" hidden></section>
    <footer><button data-pp-goto-tab="drawing">도면 보기</button><button data-pp-goto-tab="none">없는 칸</button></footer>`;
  document.body.append(page);
  window.location.hash = hash;
  const listen = vi.spyOn(document, 'addEventListener');
  const scroll = vi.fn();
  need(page, '[data-pp-tab-panel="drawing"]').scrollIntoView = scroll;
  const { bindTabs } = await import('../../../frontend/partner_portal/order/tabs');
  bindTabs();
  const [type, handler] = listen.mock.calls[0]!;
  onTestFinished(() => { document.removeEventListener(type, handler); page.remove(); window.location.hash = ''; vi.restoreAllMocks(); });
  return { page, scroll };
}

const shown = (page: HTMLElement) => Array.from(page.querySelectorAll<HTMLElement>('section')).filter((panel) => !panel.hidden)
  .map((panel) => panel.dataset.ppTabPanel);

test.each([
  ['주소에 적힌 칸', { hash: '#completion', first: 'drawing' }, 'completion'],
  ['없는 칸이 적혔으면 서버가 정한 칸', { hash: '#nothing', first: 'drawing' }, 'drawing'],
  ['아무것도 정하지 않았으면 주문 칸', { first: '' }, 'order'],
])('처음 여는 칸: %s', async (_, given, name) => {
  expect(shown((await open(given)).page)).toEqual([name]);
});

test('탭을 누르면 그 칸만 열고 단추에 표시한다', async () => {
  const { page, scroll } = await open();
  await press(page, '[data-pp-tab="drawing"]');
  expect(shown(page)).toEqual(['drawing']);
  expect(Array.from(page.querySelectorAll('[data-pp-tab]'), (button) => [button.className, button.getAttribute('aria-selected')]))
    .toEqual([['', 'false'], ['active is-active', 'true'], ['', 'false']]);
  expect(scroll).not.toHaveBeenCalled();
});

test('잠긴 탭과 없는 칸은 열지 않는다', async () => {
  const { page } = await open();
  need(page, '[data-pp-tab="completion"]').dispatchEvent(new Event('click', { bubbles: true }));
  await press(page, '[data-pp-goto-tab="none"]');
  expect(shown(page)).toEqual(['order']);
});

test('아래 줄의 단추는 칸을 열고 그 자리로 옮긴다', async () => {
  const { page, scroll } = await open();
  await press(page, '[data-pp-goto-tab="drawing"]');
  expect(shown(page)).toEqual(['drawing']);
  expect(scroll).toHaveBeenCalledWith({ behavior: 'smooth', block: 'start' });
});
