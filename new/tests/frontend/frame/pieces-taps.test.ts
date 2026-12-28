import { afterEach, describe, expect, it, vi } from 'vitest';
import hapticText from '../../../static/js/foms/haptic.js?raw';
import copyText from '../../../static/js/foms/kv-copy.js?raw';
import { both, clean, click, put, runOld, settle, watch, win } from './pieces_pair';

const haptic = () => import('../../../frontend/frame/pieces/haptic');
const kvCopy = () => import('../../../frontend/frame/pieces/kv-copy');

let log: unknown[] = [];

const TAPS = '<button class="foms-btn"><i id="in">가</i></button><a class="erp-mobile-queue-card__action">나</a>'
  + '<span data-foms-haptic>다</span><p>라</p>';

function tapPage(still: boolean, shake = true): void {
  log = [];
  document.body.innerHTML = TAPS;
  put(window, 'matchMedia', (query: string) => { log.push(query); return { matches: still }; });
  put(navigator, 'vibrate', shake ? (ms: number) => log.push(ms) : undefined);
}

function tap(): unknown[] {
  ['#in', '.erp-mobile-queue-card__action', '[data-foms-haptic]', 'p'].forEach(click);
  win.fomsHapticTap();
  win.fomsHapticTap = () => log.push('other');
  click('.foms-btn');
  return log;
}

const KEYS = '<button data-copy-value="010-0000-0000" data-copy-label="전화"><i id="in">가</i></button>'
  + '<button id="bare" data-copy-value="주소">나</button><button id="empty" data-copy-value="">다</button><p>라</p>';

function copyPage(write: 'ok' | 'fail' | 'none', shown: boolean): void {
  log = [];
  vi.useFakeTimers();
  document.body.innerHTML = KEYS;
  put(navigator, 'clipboard', write === 'none' ? undefined : {
    writeText: (value: string) => { log.push(['write', value]); return write === 'ok' ? Promise.resolve() : Promise.reject(new Error('no')); },
  });
  if (shown) win.fomsShowToast = (text: string) => log.push(['toast', text]);
}

async function copy(): Promise<unknown[]> {
  const seen: unknown[] = [];
  for (const selector of ['#in', '#bare', '#empty', 'p']) {
    click(selector);
    await settle();
    seen.push(document.body.innerHTML);
  }
  vi.advanceTimersByTime(1799);
  seen.push(document.body.innerHTML);
  vi.advanceTimersByTime(1);
  seen.push(document.body.innerHTML, log);
  return seen;
}

afterEach(clean);

describe('누르면 떨기', () => {
  it.each([[false, true], [true, true], [false, false]])('움직임 줄이기 %s, 진동 %s: 옛것과 같다', async (still, shake) => {
    const [before, after] = await both(hapticText, haptic, () => tapPage(still, shake), tap);
    expect(after).toEqual(before);
  });

  it('옛것과 새것이 함께 실려도 한 번만 떤다', async () => {
    watch();
    tapPage(false);
    runOld(hapticText);
    await haptic();
    click('.foms-btn');
    expect(log.filter((one) => one === 12)).toHaveLength(1);
  });
});

describe('복사 단추', () => {
  it.each(['ok', 'fail', 'none'] as const)('클립보드 %s: 옛것과 같다', async (write) => {
    for (const shown of [true, false]) {
      const [before, after] = await both(copyText, kvCopy, () => copyPage(write, shown), copy);
      expect(after).toEqual(before);
    }
  });

  it('옛것과 새것이 함께 실려도 한 번만 담는다', async () => {
    watch();
    copyPage('ok', true);
    await kvCopy();
    runOld(copyText);
    click('#bare');
    await settle();
    expect(log).toEqual([['write', '주소'], ['toast', '값 복사됨']]);
  });
});
