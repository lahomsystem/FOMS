/** 그림 저장. 기기마다 다른 길을 옛 파일과 새 코드가 똑같이 타는지 본다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import oldText from '../../../static/js/runtime/save-image.js?raw';
import { cleanFiles, compare, flush, put, win } from './files_pair';

const load = () => import('../../../frontend/frame/files/save-image');
const ANDROID = 'Mozilla/5.0 (Linux; Android 14) Chrome/120';

let log: unknown[] = [];

interface Device { agent?: string; platform?: string; touch?: number; app?: unknown; answer?: unknown; offline?: boolean }

function prepare({ agent = ANDROID, platform = 'Linux', touch = 0, app, answer, offline }: Device) {
  log = [];
  vi.useFakeTimers();
  put(window, 'navigator', { userAgent: agent, platform, maxTouchPoints: touch });
  if (app !== undefined) win.FomsTabletApp = { app };
  put(HTMLAnchorElement.prototype, 'click', function (this: HTMLAnchorElement) {
    log.push(['save', this.download, this.getAttribute('href'), this.isConnected]);
  });
  put(URL, 'createObjectURL', () => 'blob:picture');
  put(URL, 'revokeObjectURL', (url: string) => log.push(['revoke', url]));
  put(console, 'error', (...parts: unknown[]) => log.push(['error', String(parts[0])]));
  put(window, 'fetch', async (url: string, options: RequestInit) => {
    log.push(['fetch', url, { ...options, body: (options.body as Blob).size }]);
    if (offline) throw new Error('net');
    return { json: async () => answer };
  });
}

function canvas(blob: Blob | null) {
  return { toBlob: (done: (made: Blob | null) => void, type: string) => { log.push(['blob', type]); done(blob); }, toDataURL: (type: string) => `data:${type};base64,AA` };
}

async function save(how: 'fromBlob' | 'fromCanvas', image: unknown) {
  const failed = await win.FomsSaveImage[how](image, '출고 1.png').then(() => null, (error: Error) => error.message);
  await flush();
  vi.advanceTimersByTime(59999);
  const early = log.length;
  vi.advanceTimersByTime(1);
  return structuredClone({ failed, early, log, html: document.body.innerHTML, tablet: win.FomsSaveImage.inTabletApp() });
}

const OK = { success: true, data: { url: 'https://files/x.png' } };
const DEVICES: [string, Device][] = [
  ['안드로이드', {}],
  ['아이폰', { agent: 'iPhone OS 17' }],
  ['아이패드(맥처럼 보임)', { platform: 'MacIntel', touch: 5 }],
  ['맥', { platform: 'MacIntel' }],
  ['새 앱', { app: '0.4.3' }],
  ['더 새 앱', { app: '1.0' }],
  ['옛 앱', { app: '0.4.2', answer: OK }],
  ['판 번호가 짧은 앱', { app: '0.4', answer: OK }],
  ['판 번호가 없는 앱', { app: undefined, answer: OK }],
  ['판 번호가 빈 앱', { app: '', answer: OK }],
  ['서버가 거절', { app: '0.4.2', answer: { success: false, error: '그림이 너무 큽니다.' } }],
  ['답이 빔', { app: '0.4.2', answer: null }],
  ['연결 끊김', { app: '0.4.2', offline: true }],
];

afterEach(cleanFiles);

describe('그림 저장', () => {
  it.each(DEVICES)('%s', async (_name, device) => {
    for (const [how, image] of [['fromBlob', () => new Blob(['png'])], ['fromCanvas', () => canvas(new Blob(['png']))], ['fromCanvas', () => canvas(null)]] as const) {
      const [before, after] = await compare(oldText, load, async () => {
        prepare(device);
        return save(how, image());
      });
      expect(after).toEqual(before);
    }
  });

  it('파일이 다시 돌아도 처음 것이 계속 일한다', async () => {
    cleanFiles();
    await load();
    const first = win.FomsSaveImage;
    vi.resetModules();
    await load();
    expect(win.FomsSaveImage).toBe(first);
    expect(Object.keys(first)).toEqual(['fromCanvas', 'fromBlob', 'inTabletApp']);
  });
});
