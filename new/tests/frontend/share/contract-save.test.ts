/** 계약서를 그림으로 저장하다 넘어지는 자리: 도구를 못 받음 · 긴 계약서 · 늦는 그림 · 빈 그림. */
import { readFileSync } from 'node:fs';
import { beforeEach, expect, onTestFinished, test, vi } from 'vitest';
import { need } from '../support/screen';

const SCREEN = `
  <div data-share-contract><div data-share-contract-doc><img src="/logo.png"></div>
    <button data-share-contract-save>이미지로 저장</button>
    <p data-share-contract-error hidden></p></div>`;
const FAILED = '이미지를 만들지 못했습니다.';

let saved: string[];
let savePng: (button: HTMLButtonElement) => Promise<void>;

/** 그림 만들기 도구. `blob` 은 도구가 준 그림 주소가 비었을 때 대신 주는 파일이다. */
function drawer(dataUrl = 'data:image/png;base64,AA', blob: Blob | null = null) {
  const canvas = { toDataURL: () => dataUrl, toBlob: (give: (file: Blob | null) => void) => { give(blob); } };
  return vi.fn((_node: HTMLElement, _options: Record<string, unknown>) => Promise.resolve(canvas as unknown as HTMLCanvasElement));
}

beforeEach(async () => {
  document.body.innerHTML = SCREEN;
  saved = [];
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    saved.push(this.getAttribute('href') ?? '');
  });
  vi.spyOn(console, 'error').mockImplementation(() => undefined);
  vi.spyOn(HTMLImageElement.prototype, 'complete', 'get').mockReturnValue(true);
  vi.resetModules();
  ({ savePng } = await import('../../../frontend/share/contract-save'));
  onTestFinished(() => {
    vi.restoreAllMocks();
    vi.useRealTimers();
    window.html2canvas = undefined;
  });
});

const press = () => savePng(need<HTMLButtonElement>(document, '[data-share-contract-save]'));
const message = () => need(document, '[data-share-contract-error]').textContent;

/** 바깥에서 받아 오는 도구 자리. 진짜로 받지 않게 붙이는 것만 적어 둔다. */
function catchScripts(): HTMLScriptElement[] {
  const scripts: HTMLScriptElement[] = [];
  vi.spyOn(document.head, 'appendChild').mockImplementation((node) => {
    scripts.push(node as unknown as HTMLScriptElement);
    return node;
  });
  return scripts;
}

test.each(['끊김', '답 없음'])('도구를 못 받았으면(%s) 알리고, 다시 누르면 새로 받는다', async (how) => {
  window.html2canvas = undefined;
  const scripts = catchScripts();
  vi.useFakeTimers();
  const first = press();
  if (how === '끊김') scripts[0]?.dispatchEvent(new Event('error'));
  else await vi.advanceTimersByTimeAsync(15000);
  await first;
  expect([scripts.length, message()?.startsWith(FAILED), saved]).toEqual([1, true, []]);

  const second = press();
  expect(scripts).toHaveLength(2);
  window.html2canvas = drawer();
  scripts[1]?.dispatchEvent(new Event('load'));
  await second;
  expect([message(), saved]).toEqual(['', ['data:image/png;base64,AA']]);
});

test('긴 계약서는 아이폰이 그릴 수 있는 크기까지만 키운다', async () => {
  const draw = drawer();
  window.html2canvas = draw;
  vi.spyOn(Element.prototype, 'scrollHeight', 'get').mockReturnValue(20000);
  await press();
  expect(draw.mock.calls[0]?.[1]).toMatchObject({ height: 20000, scale: 1.06 });
});

test('로고가 다 실린 뒤에 그린다', async () => {
  const draw = drawer();
  window.html2canvas = draw;
  vi.spyOn(HTMLImageElement.prototype, 'complete', 'get').mockReturnValue(false);
  const saving = press();
  await vi.waitFor(() => { need(document, '.foms-share-contract__export-clone'); });
  await new Promise((done) => { setTimeout(done, 20); });
  expect(draw).not.toHaveBeenCalled();
  need(document, '.foms-share-contract__export-clone img').dispatchEvent(new Event('load'));
  await saving;
  expect(draw).toHaveBeenCalledTimes(1);
});

test('빈 그림은 저장하지 않고 알린다', async () => {
  window.html2canvas = drawer('data:,', null);
  await press();
  expect([saved, message()?.startsWith(FAILED)]).toEqual([[], true]);
});

test('받지 못해 숨긴 그림은 저장용 사본에서도 보이지 않는다', async () => {
  const css = document.createElement('style');
  css.textContent = readFileSync('frontend/share/css/contract-paper.css', 'utf8');
  document.head.append(css);
  onTestFinished(() => { css.remove(); });
  need(document, '[data-share-contract]').className = 'foms-share-contract';
  const logo = need(document, 'img');
  logo.classList.add('erp-est-hidden');
  let shown = '';
  window.html2canvas = vi.fn((copy: HTMLElement) => {
    shown = [logo, need(copy, 'img')].map((image) => getComputedStyle(image).display).join(' ');
    return Promise.resolve({ toDataURL: () => 'data:image/png;base64,AA' } as unknown as HTMLCanvasElement);
  });
  await press();
  expect(shown).toBe('none none');
});
