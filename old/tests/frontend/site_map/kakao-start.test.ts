/** 지도 도구를 받는 일과 핀의 색이 옛 지도와 같은지 본다. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { annotateDuplicates, markerTheme } from '../../../frontend/site_map/kakao/marker-theme';
import type { MapOrder } from '../../../frontend/site_map/kakao/state';
import { settled } from '../support/screen';
import { fakeKakao } from './support/kakao';
import { mapBox, runOldMap } from './support/old-map';

type Ask = (key: string) => Promise<boolean>;

beforeEach(() => { vi.stubGlobal('ResizeObserver', undefined); });
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

function askOld(): Ask {
  const map = runOldMap();
  return (key) => map.render(mapBox(key), []);
}

async function askNew(): Promise<Ask> {
  vi.resetModules();
  const { loadSdk } = await import('../../../frontend/site_map/kakao/state');
  return (key) => new Promise((resolve) => { loadSdk(key, resolve); });
}

describe('지도 도구 받기', () => {
  const ready = { maps: fakeKakao().maps };
  const arrives = (kakao: unknown) => (script: HTMLScriptElement): void => {
    vi.stubGlobal('kakao', kakao);
    script.onload?.(new Event('load'));
  };
  const fails = (script: HTMLScriptElement): void => { (script.onerror as () => void)(); };
  const nothing = (): void => undefined;

  /** 지도 도구를 두 번 거푸 부탁하고, 끝난 뒤 한 번 더 부탁한다. */
  async function outcome(ask: Ask, key: string, early: Promise<boolean> | undefined, finish: (script: HTMLScriptElement) => void): Promise<unknown> {
    const scripts: HTMLScriptElement[] = [];
    vi.spyOn(document.head, 'appendChild').mockImplementation((node) => {
      scripts.push(node as unknown as HTMLScriptElement);
      return node;
    });
    vi.stubGlobal('kakao', undefined);
    vi.stubGlobal('__FOMS_KAKAO_SDK', early);
    const both = [ask(key), ask(key)];
    scripts.forEach(finish);
    const answers = await Promise.all(both);
    await settled();
    answers.push(await ask(key));
    vi.restoreAllMocks();
    return { answers, scripts: scripts.map((script) => [script.id, script.async, script.src]) };
  }

  const later = (ok: boolean, kakao?: unknown) => (): Promise<boolean> => Promise.resolve().then(() => {
    if (kakao) vi.stubGlobal('kakao', kakao);
    return ok;
  });
  it.each<[string, string, (() => Promise<boolean>) | undefined, (script: HTMLScriptElement) => void, boolean, number]>([
    ['화면 머리에서 받아 둠', 'k', later(true, ready), nothing, true, 0],
    ['화면 머리에서 실패', 'k', later(false), nothing, false, 0],
    ['화면 머리에서 받았는데 도구가 없음', 'k', later(true), nothing, false, 0],
    ['직접 받음', 'k &1', undefined, arrives(ready), true, 1],
    ['받았는데 도구가 없음', 'k', undefined, arrives({}), false, 1],
    ['받았는데 지도 본체가 없음', 'k', undefined, arrives({ maps: { load: (done: () => void) => { done(); } } }), false, 1],
    ['받지 못함', 'k', undefined, fails, false, 1],
    ['열쇠가 없음', '', undefined, nothing, false, 0],
  ])('받는 횟수와 답이 같다: %s', async (_, key, early, finish, ok, count) => {
    const old = await outcome(askOld(), key, early?.(), finish);
    const now = await outcome(await askNew(), key, early?.(), finish) as { answers: boolean[]; scripts: unknown[] };
    expect(now).toEqual(old);
    expect(now.answers).toEqual([ok, ok, ok]);
    expect(now.scripts).toHaveLength(count);
  });
});

describe('핀의 색과 겹친 건수', () => {
  const at = (id: number, more: Partial<MapOrder>): MapOrder => ({ id, latitude: 30 + id, longitude: 120 + id, status: 'measure', ...more });
  const orders = [
    ...['visit_confirmed', 'pending', 'unassigned', 'paid_unconfirmed', '모름', ''].map((bucket, i) => at(i + 1, { as_bucket: bucket })),
    at(11, { manager_bg_color: ' #123456 ', manager_bg_source: 'palette', manager_text_color: '#abcdef' }),
    at(12, { manager_bg_color: '#123456', manager_bg_source: 'palette' }),
    at(13, { manager_bg_color: '#123456', manager_bg_source: 'other' }),
    at(14, { address: '한  길 A' }), at(15, { address: '한 길 a' }), at(16, { address: '한 길 A', as_bucket: 'pending' }),
    at(17, { address: '갑', duplicate_group_key: 'x' }), at(18, { address: '을', duplicate_address_group_key: 'x' }), at(19, { duplicate_location_group_key: 'x' }),
    at(20, { address: '-', latitude: 1, longitude: 2 }), at(21, { address: '주소없음', latitude: 1.0000001, longitude: 2 }),
    ...['RECEIVED', 'COMPLETED', 'AS_RECEIVED', 'SCHEDULED', 'CONSTRUCTION', '', '모름'].map((status, i) => at(i + 31, { status })),
  ];

  it('핀의 색이 갈래마다 같다', async () => {
    const kakao = fakeKakao(3);
    vi.stubGlobal('kakao', { maps: kakao.maps });
    const drawn = structuredClone(orders);
    await runOldMap().render(mapBox(), drawn);
    const old = Array.from(document.querySelectorAll<HTMLElement>('.foms-kmap-pill'), ({ style }) => [style.background, style.borderColor, style.color]);
    const pins = structuredClone(orders);
    annotateDuplicates(pins);
    const now = pins.map(markerTheme).map(({ bg, border, text }) => {
      const { style } = document.createElement('i');
      Object.assign(style, { background: bg, borderColor: border, color: text });
      return [style.background, style.borderColor, style.color];
    });
    expect(old).toHaveLength(orders.length);
    expect(now).toEqual(old);
    expect(new Set(now.map(String)).size).toBeGreaterThan(8);
  });

  it('같은 자리로 세는 주문이 같다', async () => {
    vi.stubGlobal('kakao', { maps: fakeKakao(3).maps });
    const drawn = structuredClone(orders);
    await runOldMap().render(mapBox(), drawn);
    const pins = structuredClone(orders);
    annotateDuplicates(pins);
    expect(pins).toEqual(drawn);
    expect(pins.filter((made) => made.__dupSize > 1).map((made) => made.id)).toEqual([14, 15, 16, 17, 18, 19, 20, 21]);
  });
});
