import { expect, onTestFinished, test, vi } from 'vitest';
import { need } from '../support/screen';

const SCREEN = `
  <div data-share-contract>
    <div class="erp-est-doc" id="doc" data-share-contract-doc data-share-customer-name="홍/길동" data-share-issued-date="2026-12-16">
      <img src="/logo.png" id="logo" data-share-hide-on-error><div data-share-contract-scroll></div>
      <button data-share-copy data-share-copy-value="000-00">복사</button></div>
    <button data-share-contract-save><span data-share-btn-label>이미지로 저장</span></button>
    <button data-share-print>인쇄</button>
    <div data-share-contract-fallback hidden><img data-share-contract-fallback-img></div>
    <p data-share-contract-error hidden></p></div>`;
const PHONE_KAKAO = 'Mozilla/5.0 (Linux; Android 14) KAKAOTALK 11.0';
const PC = 'Mozilla/5.0 (Windows NT 10.0)';
const PRINT_FAILED = '이 브라우저에서는 인쇄를 열 수 없습니다. "이미지로 저장"을 이용해 주세요.';

interface Shot { node: HTMLElement; html: string; options: Record<string, unknown>; exporting: boolean }
interface Page { saved: Array<[string, string]>; shots: Shot[] }

/** 화면을 새로 연다. `dataUrl` 은 그림 만들기 도구가 주는 그림이고, 비면 blob 길로 간다. */
async function open({ agent = PC, dataUrl = 'data:image/png;base64,AA', broken = false, logoWidth = 10 } = {}): Promise<Page> {
  document.body.innerHTML = SCREEN;
  const result: Page = { saved: [], shots: [] };
  const listen = vi.spyOn(document, 'addEventListener');
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    result.saved.push([this.getAttribute('href') ?? '', this.download]);
  });
  vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue(agent);
  vi.spyOn(navigator, 'maxTouchPoints', 'get').mockReturnValue(0);
  vi.spyOn(HTMLImageElement.prototype, 'complete', 'get').mockReturnValue(true);
  vi.spyOn(HTMLImageElement.prototype, 'naturalWidth', 'get').mockReturnValue(logoWidth);
  window.matchMedia = vi.fn().mockReturnValue({ matches: false });
  Reflect.deleteProperty(window, 'ontouchstart');
  window.html2canvas = async (node, options) => {
    if (broken) throw new Error('그리지 못함');
    const exporting = need(document, '[data-share-contract]').classList.contains('foms-share-contract--exporting');
    result.shots.push({ node, html: node.outerHTML, options, exporting });
    const canvas = { toDataURL: () => dataUrl, toBlob: (give: (blob: Blob) => void) => { give(new Blob(['x'])); } };
    return canvas as unknown as HTMLCanvasElement;
  };
  vi.resetModules();
  await import('../../../frontend/share/contract-page');
  const added = listen.mock.calls.map(([name, handler]) => [name, handler] as const);
  onTestFinished(() => {
    added.forEach(([name, handler]) => { if (handler) document.removeEventListener(name, handler); });
    click.mockRestore();
    vi.restoreAllMocks();
    vi.useRealTimers();
    window.html2canvas = undefined;
  });
  return result;
}

const message = () => need(document, '[data-share-contract-error]');
const fallback = () => need(document, '[data-share-contract-fallback]');

async function save(): Promise<void> {
  const button = need<HTMLButtonElement>(document, '[data-share-contract-save]');
  need(document, '[data-share-btn-label]').click();
  expect([button.disabled, button.textContent]).toEqual([true, '만드는 중…']);
  await vi.waitFor(() => { expect(button.disabled).toBe(false); });
  expect(button.textContent).toBe('이미지로 저장');
}

function clipboard(writeText: (text: string) => Promise<void>): void {
  Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
}

test('PC 에서는 700 폭 사본을 그림으로 만들어 파일로 받는다', async () => {
  const { saved, shots } = await open();
  await save();
  expect(saved).toEqual([['data:image/png;base64,AA', '계약서_홍_길동_2026-12-16.png']]);
  expect(shots).toHaveLength(1);
  expect(shots[0]?.options).toMatchObject({ scale: 2, width: 700, windowWidth: 700, useCORS: true, backgroundColor: '#ffffff' });
  expect(shots[0]?.exporting).toBe(true);
  expect(shots[0]?.html).toContain('foms-share-contract__export-clone');
  expect(shots[0]?.html).not.toContain(' id=');
  expect(fallback().hidden).toBe(true);
  expect(document.querySelector('.foms-share-contract__export-clone')).toBeNull();
  expect(need(document, '[data-share-contract]').className).toBe('');
});

test('카카오톡 안에서 열면 만든 그림을 화면에도 붙인다', async () => {
  const { saved } = await open({ agent: PHONE_KAKAO });
  await save();
  expect(saved).toHaveLength(1);
  expect(fallback().hidden).toBe(false);
  expect(need(document, '[data-share-contract-fallback-img]').getAttribute('src')).toBe('data:image/png;base64,AA');
});

test('손가락으로 쓰는 기기에서도 그림을 화면에 붙인다', async () => {
  await open();
  window.matchMedia = vi.fn().mockReturnValue({ matches: true });
  await save();
  expect(fallback().hidden).toBe(false);
});

test.each([[PC, 1], [PHONE_KAKAO, 0]])('임시 주소는 화면에 붙이지 않았을 때만 1분 뒤에 푼다 (%s)', async (agent, times) => {
  const { saved } = await open({ agent, dataUrl: 'data:,' });
  vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:one');
  const revoke = vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);
  const later = vi.spyOn(window, 'setTimeout');
  await save();
  expect(saved[0]?.[0]).toBe('blob:one');
  const minute = later.mock.calls.filter(([, wait]) => wait === 60000);
  expect(minute).toHaveLength(times);
  minute.forEach(([run]) => { (run as () => void)(); });
  expect(revoke).toHaveBeenCalledTimes(times);
});

test('그림을 만들지 못하면 사본을 치우고 알린다', async () => {
  const { saved } = await open({ broken: true });
  vi.spyOn(console, 'error').mockImplementation(() => undefined);
  await save();
  expect(saved).toEqual([]);
  expect(message().textContent).toContain('이미지를 만들지 못했습니다.');
  expect(document.querySelector('.foms-share-contract__export-clone')).toBeNull();
  expect(need(document, '[data-share-contract]').className).toBe('');
});

test('계좌번호를 복사하면 1.5초 동안 복사됨으로 바뀐다', async () => {
  await open();
  const written = vi.fn().mockResolvedValue(undefined);
  clipboard(written);
  vi.useFakeTimers();
  const button = need(document, '[data-share-copy]');
  button.click();
  await vi.advanceTimersByTimeAsync(0);
  expect(written).toHaveBeenCalledWith('000-00');
  expect([button.textContent, button.className]).toEqual(['복사됨', 'is-copied']);
  await vi.advanceTimersByTimeAsync(1500);
  expect([button.textContent, button.className]).toEqual(['복사', '']);
});

test('복사 단추를 잇달아 눌러도 글이 처음으로 돌아온다', async () => {
  await open();
  clipboard(() => Promise.resolve());
  vi.useFakeTimers();
  const button = need(document, '[data-share-copy]');
  button.click();
  await vi.advanceTimersByTimeAsync(500);
  button.click();
  await vi.advanceTimersByTimeAsync(3000);
  expect([button.textContent, button.className]).toEqual(['복사', '']);
});

test('브라우저가 복사를 거절하면 옛 방법으로 복사한다', async () => {
  await open();
  clipboard(() => Promise.reject(new Error('막힘')));
  const old = vi.fn().mockReturnValue(true);
  document.execCommand = old;
  need(document, '[data-share-copy]').click();
  await vi.waitFor(() => { expect(need(document, '[data-share-copy]').textContent).toBe('복사됨'); });
  expect([old.mock.calls, message().hidden]).toEqual([[['copy']], true]);
});

test('복사가 답 없이 매달리면 0.8초 뒤 옛 방법으로 복사한다', async () => {
  await open();
  clipboard(() => new Promise(() => undefined));
  const old = vi.fn().mockReturnValue(true);
  document.execCommand = old;
  vi.useFakeTimers();
  need(document, '[data-share-copy]').click();
  await vi.advanceTimersByTimeAsync(799);
  expect(old).not.toHaveBeenCalled();
  await vi.advanceTimersByTimeAsync(1);
  expect(old).toHaveBeenCalledWith('copy');
  expect(need(document, '[data-share-copy]').textContent).toBe('복사됨');
});

test('어느 길로도 복사하지 못하면 직접 복사하라고 알린다', async () => {
  await open();
  clipboard(() => Promise.reject(new Error('막힘')));
  document.execCommand = vi.fn().mockReturnValue(false);
  need(document, '[data-share-copy]').click();
  await vi.waitFor(() => { expect(message().hidden).toBe(false); });
  expect(message().textContent).toBe('계좌번호를 자동으로 복사하지 못했습니다. 계좌번호를 길게 눌러 직접 복사해 주세요.');
});

test('인쇄가 막히면 이미지로 저장하라고 알린다', async () => {
  await open();
  const print = vi.fn();
  window.print = print;
  need(document, '[data-share-print]').click();
  expect(print).toHaveBeenCalledTimes(1);
  expect(message().hidden).toBe(true);
  vi.spyOn(console, 'error').mockImplementation(() => undefined);
  window.print = () => { throw new Error('막힘'); };
  need(document, '[data-share-print]').click();
  expect(message().textContent).toBe(PRINT_FAILED);
});

test('로고를 못 불러오면 감추고, 표가 옆으로 넘치면 안내를 켠다', async () => {
  await open();
  const table = need(document, '[data-share-contract-scroll]');
  Object.defineProperty(table, 'scrollWidth', { value: 103, configurable: true });
  Object.defineProperty(table, 'clientWidth', { value: 100, configurable: true });
  window.dispatchEvent(new Event('resize'));
  expect(table.className).toBe('is-scrollable');
  Object.defineProperty(table, 'scrollWidth', { value: 102, configurable: true });
  window.dispatchEvent(new Event('resize'));
  expect(table.className).toBe('');
  need(document, '#logo').dispatchEvent(new Event('error'));
  expect(need(document, '#logo').className).toBe('erp-est-hidden');
});

test('화면을 열기 전에 이미 깨진 로고도 감춘다', async () => {
  await open({ logoWidth: 0 });
  expect(need(document, '#logo').className).toBe('erp-est-hidden');
});
