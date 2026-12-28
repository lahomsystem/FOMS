/** 왼쪽 칸의 '확인할 그림' 상자가 옛 스크립트와 같은지 본다. */

import { describe, expect, test, vi } from 'vitest';
import type { ImageObject, PartLabel, Sheet } from '../../../frontend/drawing_wizard/core/types';
import type { CheckView, Family } from '../../../frontend/drawing_wizard/v2/types';
import { dice, LABELS, picture } from './part-kit';
import { anySheet, fakeApi, sameV2, SETTINGS, sheetWith, type Kit } from './v2-kit';

const PAGE = `<button data-v2-tab="slots"></button><button data-v2-tab="photos" class="dws-v2-tab-on" aria-selected="true"></button>
<div data-v2-pane="slots" hidden><div id="dws-v2-unsorted" hidden></div></div><div data-v2-pane="photos"></div>
<button class="dws-part-status-unsure"><i>미분류 3</i></button><button id="outside"></button><div id="dws-stage"></div>`;

const unsure = (id: string, y: number, ai?: PartLabel, more: Partial<ImageObject> = {}): ImageObject => (
  picture(id, { x: 100, y, w: 200, h: 100, key: `CLAUDE-TEST-${id}`, part: { label: '미분류', src: 'ai', ...(ai ? { ai } : {}) }, ...more }));
const three = (): Sheet => sheetWith([unsure('c', 500), unsure('a', 100, '평면·상판'), unsure('b', 300, '서랍 단면', { rotation: 30 }), picture('d', { part: { label: '사진', src: 'user' } })]);

/** 상자를 열고, 만지는 도구와 지금 모습을 적는 도구를 준다. */
function open(kit: Kit, sheet: Sheet) {
  document.body.innerHTML = PAGE;
  const { api, log, now } = fakeApi(sheet), scrolled: unknown[] = [], seen: unknown[] = [];
  vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation(function scroll(this: Element, how) { scrolled.push([this.id, this.className, this.getAttribute('data-id'), how]); });
  kit.check.init(api);
  const view = (): CheckView => ({ sheet: now.sheet, plan: now.sheet && kit.plan.build(now.sheet, { items: () => [], baseline: () => ({}), productText: '', settings: SETTINGS }) });
  const focus = (): (string | null | undefined)[] => {
    const at = document.activeElement;
    return [at?.closest('.dws-v2-check-row')?.getAttribute('data-id'), at?.className, at?.getAttribute('data-label')];
  };
  const note = (): void => { seen.push([focus(), document.body.innerHTML, JSON.stringify(log), JSON.stringify(scrolled)]); };
  const draw = (): void => { kit.check.render(view()); note(); };
  const find = <T extends HTMLElement>(id: string, what: string): T => document.querySelector<T>(`[data-id="${id}"] ${what}`)!;
  const label = (id: string, to: PartLabel): void => { (now.sheet!.objects.find((o) => o.id === id) as ImageObject).part!.label = to; };
  const ring = (): string | null => { const at = document.querySelector<HTMLElement>('.dws-v2-point'); return at && !at.hidden ? at.style.cssText : null; };
  return { ...kit.check, api, log, now, seen, scrolled, focus, note, draw, find, label, ring };
}
type Page = ReturnType<typeof open>;
const play = <T>(scene: (page: Page) => T, sheet: () => Sheet = three) => sameV2((kit) => {
  const page = open(kit, sheet());
  return { answer: scene(page), seen: page.seen, log: page.log };
});

describe('확인할 그림과 고를 종류', () => {
  test('종이를 읽는 차례와 종류 단추', async () => {
    const seen = await sameV2(({ check, slots }) => {
      const roll = dice(91);
      return Array.from({ length: 250 }, () => {
        const sheet = anySheet(roll), kitchen = roll.next() < 0.5, g = slots.group(sheet.objects, { kitchen, guess: slots.parseGuess(sheet.form.v2_ai) });
        const images = sheet.objects.filter((o): o is ImageObject => o.type === 'image');
        return [check.pending(sheet, true).map(({ id }) => id), check.pending(sheet, false).map(({ id }) => id), images.map((o) => check.choices(o, g, kitchen))] as const;
      });
    });
    expect(seen.some(([busy, idle]) => busy.length > 1 && idle.length > busy.length)).toBe(true);
  });

  test('첫 짐작 · 짐작한 칸 · 주방인가에 따라 다른 단추', async () => {
    const fams: (Family | undefined)[] = [undefined, 'f', 'i', 'd'], ais = [undefined, ...LABELS];
    const seen = await sameV2(({ check }) => ais.flatMap((ai) => fams.flatMap((fam) => [true, false].map((kitchen) => (
      check.choices(unsure('a', 0, ai), { guess: fam ? { a: { fam, conf: 0.5 } } : {} }, kitchen))))));
    expect(seen[0]!.quick).toEqual(['정면·내부', '정면·도어', '입체·내부', '입체·도어']);
    expect(seen.every(({ quick, rest }) => quick.length >= 2 && quick.length + rest.length === 11)).toBe(true);
  });
});

describe('상자', () => {
  test('그릴 것이 있을 때만 보이고, 고를 것이 그대로면 단추를 새로 만들지 않는다', async () => {
    const { answer } = await play(({ draw, find, now, label }) => {
      draw();
      const button = find('a', 'button');
      (now.sheet!.objects[1] as ImageObject).y = 120;
      draw();
      const same = find('a', 'button') === button;
      now.canSave = false;
      draw();
      const locked = document.getElementById('dws-v2-unsorted')!.hidden;
      now.canSave = true;
      ['a', 'b', 'c'].forEach((id) => { label(id, '사진'); });
      draw();
      now.sheet = null;
      draw();
      return [same, locked];
    });
    expect(answer).toEqual([true, true]);
  });

  test('종류를 고르면 알리고 다음 그림의 첫 단추로 간다', async () => {
    const { answer, log } = await play(({ draw, find, label, focus }) => {
      draw();
      const at: unknown[] = [];
      const choose = (id: string, to: PartLabel): void => { find(id, `[data-label="${to}"]`).click(); label(id, to); draw(); at.push(focus()[0]); };
      choose('b', '부품 상세');
      const more = find<HTMLSelectElement>('c', 'select');
      more.dispatchEvent(new Event('change'));
      more.value = '그림 아님';
      more.dispatchEvent(new Event('change'));
      label('c', '그림 아님');
      draw();
      at.push(focus()[0]);
      choose('a', '탑뷰');
      return at;
    });
    expect(answer).toEqual(['c', 'a', undefined]);
    expect(log).toEqual([['종류', 'b', '부품 상세'], ['종류', 'c', '그림 아님'], ['종류', 'a', '탑뷰']]);
  });

  test('다시 그려도 초점은 같은 그림의 같은 단추에 남는다', async () => {
    const { answer } = await play(({ draw, find, label, focus }) => {
      draw();
      find('c', '[data-label="입체·내부"]').focus();
      label('b', '사진');
      draw();
      const kept = focus();
      find('c', 'select').focus();
      label('a', '사진');
      draw();
      const menu = focus();
      label('c', '사진');
      label('b', '미분류');
      draw();
      return [kept[0], kept[2], menu[0], menu[1], focus()[0]];
    });
    expect(answer).toEqual(['c', '입체·내부', 'c', 'dws-v2-check-more', 'b']);
  });
});

describe('종이의 그림 짚기', () => {
  test('초점 · 마우스 · 다시 배치 · 화면 다시 만들기', async () => {
    const { answer, log } = await play(({ draw, find, ring, now, note, point }) => {
      draw();
      const at: unknown[] = [ring()], mark = (): void => { at.push(ring()); note(); };
      find('b', '.dws-v2-check-btn').focus();
      mark();
      find('a', '.dws-v2-check-pic').dispatchEvent(new Event('mouseenter'));
      mark();
      find('a', '.dws-v2-check-pic').dispatchEvent(new Event('mouseleave'));
      mark();
      (now.sheet!.objects[2] as ImageObject).x = 400.6;
      draw();
      mark();
      document.getElementById('dws-stage')!.innerHTML = '';
      point('b');
      mark();
      document.getElementById('outside')!.focus();
      mark();
      ['없는 것', null].forEach((id) => { point(id); mark(); });
      point('c');
      document.getElementById('dws-stage')!.remove();
      point('a');
      note();
      find('a', '.dws-v2-check-pic').click();
      return at;
    });
    expect(answer.map((one) => one !== null)).toEqual([false, true, true, true, true, true, false, false, false]);
    expect(answer[1]).toContain('rotate(30deg)');
    expect(answer[4]).toContain('left: 395px');
    expect(log).toEqual([['고름', ['a']]]);
  });
});

describe('상자로 데려오기', () => {
  test('칩을 거듭 누르면 차례로 돌고, 이름을 주면 그 그림으로 간다', async () => {
    const { answer } = await play(({ draw, note, show, focus, scrolled }) => {
      draw();
      const chip = document.querySelector<HTMLElement>('.dws-part-status-unsure i')!, at: unknown[] = [], stopped: boolean[] = [];
      document.addEventListener('click', (event) => { stopped.push(event.defaultPrevented); });
      for (let n = 0; n < 4; n += 1) { chip.click(); at.push(focus()[0]); note(); }
      ['c', '없는 것', null].forEach((id) => { show(id); at.push(focus()[0]); note(); });
      document.getElementById('outside')!.click();
      return { at, stopped, tab: document.querySelector('[data-v2-tab="slots"]')!.getAttribute('aria-selected'), scrolled: scrolled.length };
    });
    expect(answer).toEqual({ at: ['a', 'b', 'c', 'a', 'c', 'a', 'b'], stopped: [true, true, true, true, false], tab: 'true', scrolled: 14 });
  });

  test('물어볼 그림이 없으면 칩은 원래 일을 한다', async () => {
    const { answer } = await play(({ draw, show, note }) => {
      draw();
      let stopped = true;
      document.addEventListener('click', (event) => { stopped = event.defaultPrevented; });
      document.querySelector<HTMLElement>('.dws-part-status-unsure')!.click();
      show('d');
      note();
      return [stopped, document.querySelector('[data-v2-tab="slots"]')!.getAttribute('aria-selected')];
    }, () => sheetWith([picture('d', { part: { label: '사진', src: 'user' } })]));
    expect(answer).toEqual([false, null]);
  });

  test('상자가 없는 화면에서도 멈추지 않는다', async () => {
    expect(await sameV2(({ check }) => {
      const { api, log } = fakeApi(three());
      check.init(api);
      check.render({ sheet: null, plan: null });
      check.show('a');
      return [log, document.body.innerHTML];
    })).toEqual([[], '']);
  });
});
