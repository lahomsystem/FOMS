import { afterEach, describe, expect, it, vi } from 'vitest';
import oldText from '../../../static/js/foms/photo-capture.js?raw';
import { both, clean, click, put, settle, win } from './pieces_pair';
import { fresh, page } from './pieces_d_pair';

const load = () => import('../../../frontend/frame/pieces/photo-capture');

const SCREEN = `
<input type="file" id="a" accept="Image/*"><input type="file" id="b" accept="image/*,.pdf"><input type="file" id="c" accept="video/*">
<input type="file" id="d" accept="image/*" capture="user"><input type="file" id="e" accept="image/*" data-foms-no-capture>
<div id="asReceiveModal"><div data-foms-photo-capture data-target-input="t">
  <button data-action="camera" id="cam">찍기</button><button data-action="gallery" id="gal">고르기</button>
  <input type="file" class="foms-photo-capture__gallery-input" accept="image/*">
  <span data-show-on="desktop">붙이기</span><div data-erp-attachment-paste-zone></div>
</div></div>
<input type="file" id="t" accept="image/*">
<div data-foms-photo-capture><button data-action="camera" id="cam2">찍기</button><input type="file"></div>`;

let log: unknown[] = [];

function prepare(coarse: boolean): void {
  fresh();
  log = [];
  document.body.innerHTML = SCREEN;
  put(window, 'matchMedia', (query: string) => ({ matches: coarse && query === '(pointer: coarse)' }));
  put(HTMLInputElement.prototype, 'click', function (this: HTMLInputElement) { log.push(['open', this.id, this.className]); });
  put(HTMLButtonElement.prototype, 'focus', function (this: HTMLButtonElement) { log.push(['focus', this.id]); });
}

/** 고른 파일이 있는 것처럼 꾸며 알린다. */
function choose(files: File[]): void {
  const input = document.querySelector<HTMLInputElement>('.foms-photo-capture__gallery-input')!;
  put(input, 'files', files);
  input.dispatchEvent(new Event('change', { bubbles: true }));
}

async function use(): Promise<unknown[]> {
  const seen: unknown[] = [page()];
  click('#cam');
  click('#cam2');
  click('#gal');
  choose([]);
  win.erpAppendAsReceiveFiles = (files: File[]) => { log.push(['append', files.map((file) => file.name)]); };
  choose([new File(['x'], 'p.png')]);
  delete win.erpAppendAsReceiveFiles;
  const target = document.querySelector<HTMLInputElement>('#t')!;
  Object.defineProperty(target, 'files', { configurable: true, writable: true, value: null });
  target.addEventListener('change', () => { log.push(['target', (target.files as unknown as File[])[0]!.name]); });
  choose([new File(['x'], 'q.png')]);
  document.getElementById('asReceiveModal')!.dispatchEvent(new Event('shown.bs.modal'));
  win.FOMSPhotoCapture.initPhotoCapture();
  win.FOMSPhotoCapture.initPhotoCapture(document.getElementById('asReceiveModal'));
  click('#cam');
  document.body.insertAdjacentHTML('beforeend', '글<div><input type="file" id="f" accept="image/*"><div data-foms-photo-capture data-target-input="none"><button data-action="camera" id="cam3">찍기</button></div></div>');
  await settle();
  await new Promise<void>((resolve) => { queueMicrotask(resolve); });
  await vi.waitFor(() => { expect(document.getElementById('f')!.hasAttribute('capture')).toBe(true); });
  click('#cam3');
  seen.push(page(), win.FOMSPhotoCapture.isCoarsePointer(), Object.keys(win.FOMSPhotoCapture), [...log]);
  return seen;
}

describe('사진 찍기', () => {
  afterEach(clean);

  it.each([true, false])('손가락 화면 %s 에서 단추와 칸이 같게 움직인다', async (coarse) => {
    const [before, after] = await both(oldText, load, () => prepare(coarse), use);
    expect(after).toEqual(before);
    expect(JSON.stringify(after)).toContain('"append"');
  });

  it('손가락을 못 물으면 마우스로 본다', async () => {
    const [before, after] = await both(oldText, load, () => { prepare(true); put(window, 'matchMedia', () => { throw new Error('없음'); }); }, () => [page(), win.FOMSPhotoCapture.isCoarsePointer()]);
    expect(after).toEqual(before);
  });

  it('문서를 읽는 중이면 다 읽고 붙인다', async () => {
    const [before, after] = await both(oldText, load, () => {
      prepare(true);
      Object.defineProperty(document, 'readyState', { configurable: true, get: () => 'loading' });
    }, () => {
      const seen = [page()];
      Reflect.deleteProperty(document, 'readyState');
      document.dispatchEvent(new Event('DOMContentLoaded'));
      return [...seen, page()];
    });
    expect(after).toEqual(before);
  });
});
