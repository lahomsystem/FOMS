import { expect, onTestFinished, test, vi } from 'vitest';
import { need } from '../support/screen';

const SCREEN = `
  <div class="foms-share-view"><img src="/a.png" data-card>
    <a href="/save" data-share-card-save>저장</a>
    <a href="/s/abc/drawings.zip" data-share-zip>도면 전체 저장</a>
    <p data-share-zip-status hidden>모으는 중</p>
    <a href="/s/abc/drawings-sheet.png" data-share-sheet> 도면 전체 저장 (2장) </a>
    <p data-share-sheet-status hidden>만드는 중</p><p data-share-sheet-error hidden>못 만듦</p>
    <figure data-share-sheet-result hidden><img data-share-sheet-img></figure>
    <p data-share-expiry-note hidden>주소 만료</p></div>`;

/** 화면을 새로 연다. 내려받기를 누른 주소를 차례대로 돌려준다. */
async function open(screen = SCREEN, photoWidth = 10): Promise<string[]> {
  document.body.innerHTML = screen;
  const saved: string[] = [];
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    saved.push(this.getAttribute('href') ?? '');
  });
  const loaded = vi.spyOn(HTMLImageElement.prototype, 'naturalWidth', 'get').mockReturnValue(photoWidth);
  const complete = vi.spyOn(HTMLImageElement.prototype, 'complete', 'get').mockReturnValue(true);
  Element.prototype.scrollIntoView = () => undefined;
  vi.useFakeTimers();
  onTestFinished(() => { click.mockRestore(); loaded.mockRestore(); complete.mockRestore(); vi.useRealTimers(); });
  vi.resetModules();
  await import('../../../frontend/share/drawing-page');
  return saved;
}

/** 진짜로 누르고, 브라우저의 기본 이동이 막혔는지 돌려준다. */
function tap(selector: string): boolean {
  const event = new MouseEvent('click', { bubbles: true, cancelable: true });
  need(document, selector).dispatchEvent(event);
  return event.defaultPrevented;
}

test('사진을 못 불러오면 새로고침하라는 안내를 띄운다', async () => {
  await open();
  expect(need(document, '[data-share-expiry-note]').hidden).toBe(true);
  need(document, '[data-card]').dispatchEvent(new Event('error'));
  expect(need(document, '[data-share-expiry-note]').hidden).toBe(false);
});

test('화면을 열기 전에 이미 깨진 사진도 안내를 띄운다', async () => {
  await open(SCREEN, 0);
  expect(need(document, '[data-share-expiry-note]').hidden).toBe(false);
});

test('합본 사진을 못 불러온 것은 주소 만료로 알리지 않는다', async () => {
  await open();
  need(document, '[data-share-sheet-img]').dispatchEvent(new Event('error'));
  expect(need(document, '[data-share-expiry-note]').hidden).toBe(true);
});

test('묶음 받기는 8초 동안 두 번 눌리지 않는다', async () => {
  await open();
  const button = need(document, '[data-share-zip]');
  const status = need(document, '[data-share-zip-status]');
  expect(tap('[data-share-zip]')).toBe(false);
  expect([button.className, button.getAttribute('aria-busy'), status.hidden]).toEqual(['is-busy', 'true', false]);
  expect(tap('[data-share-zip]')).toBe(true);
  vi.advanceTimersByTime(7999);
  expect(tap('[data-share-zip]')).toBe(true);
  vi.advanceTimersByTime(1);
  expect([button.className, button.getAttribute('aria-busy'), status.hidden]).toEqual(['', null, true]);
  expect(tap('[data-share-zip]')).toBe(false);
});

test('다른 화면에 갔다 돌아오면 묶음 받기 단추가 풀려 있다', async () => {
  await open();
  tap('[data-share-zip]');
  window.dispatchEvent(new Event('pageshow'));
  expect(need(document, '[data-share-zip]').className).toBe('');
});

test('한 장으로 받기는 사진이 뜬 뒤에만 저장한다', async () => {
  const saved = await open();
  const button = need(document, '[data-share-sheet]');
  const image = need<HTMLImageElement>(document, '[data-share-sheet-img]');
  expect(tap('[data-share-sheet]')).toBe(true);
  expect([button.textContent, need(document, '[data-share-sheet-status]').hidden]).toEqual(['사진 만드는 중…', false]);
  expect(image.getAttribute('src')).toBe('/s/abc/drawings-sheet.png');
  tap('[data-share-sheet]');
  expect(saved).toEqual([]);
  image.dispatchEvent(new Event('load'));
  expect(saved).toEqual(['/s/abc/drawings-sheet.png?download=1']);
  expect(need(document, '[data-share-sheet-result]').hidden).toBe(false);
  expect([button.textContent, button.className]).toEqual(['도면 전체 저장 (2장)', '']);
});

test('사진을 만드는 동안 또 눌러도 한 번만 만든다', async () => {
  await open();
  const asked = vi.spyOn(need<HTMLImageElement>(document, '[data-share-sheet-img]'), 'src', 'set');
  tap('[data-share-sheet]');
  expect(tap('[data-share-sheet]')).toBe(true);
  expect(asked.mock.calls).toEqual([['/s/abc/drawings-sheet.png']]);
});

test('주소에 물음표가 이미 있으면 & 로 잇는다', async () => {
  const saved = await open(SCREEN.replace('drawings-sheet.png', 'drawings-sheet.png?v=2'));
  tap('[data-share-sheet]');
  need(document, '[data-share-sheet-img]').dispatchEvent(new Event('load'));
  expect(saved).toEqual(['/s/abc/drawings-sheet.png?v=2&download=1']);
});

test('한 장으로 만들지 못하면 하나씩 받으라고 알리고 다시 누를 수 있다', async () => {
  const saved = await open();
  tap('[data-share-sheet]');
  need(document, '[data-share-sheet-img]').dispatchEvent(new Event('error'));
  expect(saved).toEqual([]);
  expect(need(document, '[data-share-sheet-error]').hidden).toBe(false);
  expect(need(document, '[data-share-sheet-result]').hidden).toBe(true);
  tap('[data-share-sheet]');
  expect(need(document, '[data-share-sheet-error]').hidden).toBe(true);
  expect(need(document, '[data-share-sheet]').textContent).toBe('사진 만드는 중…');
});

test('합본 사진 자리가 없으면 단추가 그림을 그대로 연다', async () => {
  await open('<a href="/s/abc/drawings-sheet.png" data-share-sheet>저장</a>');
  expect(tap('[data-share-sheet]')).toBe(false);
});

test('카드의 저장 아이콘을 눌러도 큰 사진 보기가 함께 열리지 않는다', async () => {
  await open();
  const above = vi.fn();
  need(document, '.foms-share-view').addEventListener('click', above);
  tap('[data-share-card-save]');
  expect(above).not.toHaveBeenCalled();
});
