import { afterEach, describe, expect, it, vi } from 'vitest';
import oldText from '../../../static/js/foms/foms-qr-scan.js?raw';
import { both, clean, click, press, put, settle } from './pieces_pair';

const load = () => import('../../../frontend/frame/pieces/qr-scan');
const CODES = ['', ' 123 ', '/erp/orders/7?a=1#b', 'https://example.org/erp/x', '/admin', '아무 글'];

interface Device { log: unknown[]; frames: (() => void)[]; code: string; camera: boolean; detect: boolean }

let device: Device;

function prepare(code: string, camera = true, detect = true): void {
  device = { log: [], frames: [], code, camera, detect };
  document.body.innerHTML = '<button data-foms-qr-scan-open hidden>스캔</button>';
  class Detector {
    constructor(options?: unknown) {
      if (options && !device.detect) throw new Error('formats');
      device.log.push(['make', options ?? null]);
    }
    detect() { return Promise.resolve(device.code ? [{ rawValue: device.code }] : []); }
  }
  put(window, 'BarcodeDetector', Detector);
  put(navigator, 'mediaDevices', {
    getUserMedia: (asked: unknown) => {
      device.log.push(['camera', asked]);
      return device.camera ? Promise.resolve({ getTracks: () => [{ stop: () => device.log.push('stop') }] }) : Promise.reject(new Error('no'));
    },
  });
  put(HTMLMediaElement.prototype, 'play', () => Promise.resolve());
  put(HTMLMediaElement.prototype, 'srcObject', null);
  put(window, 'requestAnimationFrame', (step: () => void) => device.frames.push(step));
  put(window, 'cancelAnimationFrame', (id: number) => device.log.push(['cancel', id]));
  vi.spyOn(window.location, 'assign').mockImplementation((url) => { device.log.push(['go', String(url)]); });
}

const look = () => Array.from(document.body.children, (one) => one.outerHTML);

async function scan(): Promise<unknown[]> {
  const seen: unknown[] = [look(), click('[data-foms-qr-scan-open]'), look()];
  await settle();
  device.frames.shift()?.();
  await settle();
  seen.push(look(), press('Escape'), look());
  click('[data-foms-qr-scan-open]');
  await settle();
  seen.push(click('[data-foms-qr-scan-close]'), look());
  document.body.insertAdjacentHTML('beforeend', '<button data-foms-qr-scan-open hidden></button>');
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
  seen.push(look(), device.log, device.frames.length);
  return seen;
}

afterEach(clean);

describe('QR 스캔', () => {
  it.each(CODES)('읽은 글을 옛것과 똑같이 다룬다: %j', async (code) => {
    const [before, after] = await both(oldText, load, () => prepare(code), scan);
    expect(after).toEqual(before);
  });

  it.each([[false, true], [true, false]])('카메라 %s, 인식기 설정 %s 일 때도 같다', async (camera, detect) => {
    const [before, after] = await both(oldText, load, () => prepare('5', camera, detect), scan);
    expect(after).toEqual(before);
  });

  it('주문 번호만 읽으면 휴대폰 주문 화면으로 간다', async () => {
    const [, after] = await both(oldText, load, () => prepare('123'), scan);
    expect(after[after.length - 2]).toContainEqual(['go', '/erp/orders/123/mobile']);
  });
});
