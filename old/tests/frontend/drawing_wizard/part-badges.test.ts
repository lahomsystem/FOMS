/** 그림에 붙는 딱지와 앱바의 칩이 옛 스크립트와 같은 모양으로 같은 때에 바뀌는지 본다. */

import { expect, test, vi } from 'vitest';
import type { BadgeOptions } from '../../../frontend/drawing_wizard/part/badges';
import type { AnnoNode, Box, Part, SheetObject } from '../../../frontend/drawing_wizard/core/types';
import { need } from '../support/screen';
import { anyPart, dice, fakeCanvas, loadedPicture, picture, sameParts, sheetOf, type Kit } from './part-kit';

const OFF_KEY = 'foms.drawingWizard.partBadgesOff';

/** 스테이지 위의 노드. 움직이거나 마우스가 오르내린 일을 `fire` 로 낸다. */
class FakeNode {
  readonly heard: [string, () => void][] = [];
  constructor(public at: Box, readonly img?: HTMLImageElement, public turn = 0) { if (img) this.image = () => img; }
  declare image?: () => HTMLImageElement;
  rotation = (): number => this.turn;
  getClientRect = (): object => ({ x: this.at.x, y: this.at.y, width: this.at.w, height: this.at.h });
  on = (names: string, listener: () => void): void => { names.split(' ').forEach((name) => this.heard.push([name, listener])); };
  fire = (name: string): void => { this.heard.filter(([one]) => one === name).forEach(([, listener]) => listener()); };
}

const words = { x: 0, y: 0, w: 90, rotation: 0, text: '글', size: 12, color: '#000000', bold: false, align: 'left' } as const;
const at = (x: number, y: number, w = 300, h = 200): Box => ({ x, y, w, h });
const part = (label: Part['label'], more: Partial<Part> = {}): Part => ({ label, src: 'ai', ai: label, conf: 0.82, ...more });

class Desk {
  readonly shots: unknown[] = [];
  readonly picked: (string | null)[] = [];
  readonly nodes: Record<string, FakeNode> = {
    a: new FakeNode(at(100, 200), loadedPicture(60, 40, (k) => k % 5 * 60)), b: new FakeNode(at(420, 205), loadedPicture(60, 40)),
    c: new FakeNode(at(100, 500, 60, 90), loadedPicture(60, 40, () => 0)), d: new FakeNode(at(700, 500), loadedPicture(60, 40), 90),
    e: new FakeNode(at(420, 480)), t: new FakeNode(at(110, 180, 200, 20)),
  };
  objects: SheetObject[] = [picture('a', { part: part('정면·내부') }), picture('b', { part: part('사진', { src: 'user' }) }), picture('c', { part: part('미분류') }),
    picture('d'), picture('e', { part: part('입체·도어', { ai: '입체·내부' }) }), picture('노드가 없는 그림', { part: part('사진') }), { ...words, id: 't', type: 'text' }];
  now: string | null = null;
  solo: string | null = null;
  canSave = true;
  zoom = 1;
  readonly host = need(document, '#stage');
  readonly scroller = need(document, '#canvas');

  constructor(readonly kit: Kit, more: Partial<BadgeOptions> = {}) {
    kit.badges.init({ host: this.host, scroller: this.scroller, anchor: need(document, '#anchor'), getSheet: () => sheetOf(...this.objects),
      nodeFor: (id) => (this.nodes[id] as unknown as AnnoNode | undefined) ?? null, threshold: () => 0.5, canSave: () => this.canSave,
      select: (id) => { this.picked.push(id); this.now = id; }, selectedId: () => this.now, zoom: () => this.zoom, soloId: () => this.solo,
      zones: () => [at(0, 800, 1478, 240)], ...more });
  }

  /** 밀린 그림 틀을 그린 뒤 화면을 찍어 둔다. */
  async shot(ms = 40): Promise<string> {
    await vi.advanceTimersByTimeAsync(ms);
    const seen = document.body.innerHTML;
    this.shots.push([seen, this.scroller.scrollLeft, this.scroller.scrollTop, localStorage.getItem(OFF_KEY)]);
    return seen;
  }
}

let drawn: unknown[] = [];

/** 크기를 재고 자리를 옮기는 브라우저를 흉내 낸 화면. 글자 하나는 10px, 요소의 폭은 글 길이다. */
function openPage(): void {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date', 'requestAnimationFrame'], now: 0 });
  localStorage.clear();
  document.body.innerHTML = '<div class="dws-appbar"><b id="anchor"></b></div><div id="canvas"><div id="wrap"><div id="stage"></div></div></div>';
  const size = (width: number): object => ({ get: () => width, configurable: true });
  Object.defineProperties(need(document, '#stage'), { offsetWidth: size(1478) });
  vi.spyOn(HTMLElement.prototype, 'offsetWidth', 'get').mockImplementation(function (this: HTMLElement) { return (this.textContent ?? '').length * 10; });
  vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockReturnValue(20);
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
    return (this.id === 'canvas' ? { left: 0, right: 400, top: 50, bottom: 450, width: 400 } : { left: 10, top: 60, width: 1478 }) as DOMRect;
  });
  drawn = fakeCanvas();
}

const watching: { again: () => void; seen: Element[] }[] = [];

function onDesk(scene: (desk: Desk) => Promise<void>, more: Partial<BadgeOptions> = {}, before: () => void = () => undefined): Promise<unknown[]> {
  return sameParts(async (kit) => {
    const desk = new Desk(kit, more);
    await desk.shot();
    await scene(desk);
    return [desk.shots, desk.picked, watching.map(({ seen }) => seen.map((one) => one.className || one.id)),
      Object.values(desk.nodes).map(({ heard }) => heard.map(([name]) => name))];
  }, () => {
    openPage();
    watching.length = 0;
    vi.stubGlobal('ResizeObserver', class {
      seen: Element[] = [];
      constructor(readonly again: () => void) { watching.push(this); }
      observe(one: Element): void { this.seen.push(one); }
    });
    before();
  });
}

const chip = (kind: string): HTMLButtonElement => need<HTMLButtonElement>(document, `.dws-part-status-${kind}`);
const badgeClasses = (): string[] => Array.from(document.querySelectorAll('.dws-pbadge'), (one) => one.className);

test('딱지를 붙이고, 그림을 옮기거나 이름을 바꾸거나 지우면 따라간다', async () => {
  await onDesk(async (desk) => {
    expect(badgeClasses()).toHaveLength(5);
    expect(chip('unsure').textContent).toBe('미분류 2장 ›');
    desk.nodes.a!.at = at(600, 300);
    desk.nodes.a!.fire('xChange.dwspb');
    await desk.shot();
    desk.objects[0] = picture('a', { part: part('정면·도어', { src: 'user' }) });
    desk.objects.splice(1, 2);
    desk.kit.badges.refresh();
    await desk.shot();
    desk.objects.length = 0;
    desk.kit.badges.refresh();
    await desk.shot();
    expect(badgeClasses()).toEqual([]);
  });
});

test('마우스를 올린 그림에 걸친 딱지는 흐려지고, 하나만 고른 그림의 딱지는 숨는다', async () => {
  await onDesk(async (desk) => {
    desk.nodes.c!.at = at(110, 120, 280, 200);
    desk.kit.badges.refresh();
    await desk.shot();
    desk.nodes.c!.fire('mouseenter.dwspb');
    expect(badgeClasses().some((one) => one.includes('dws-pbadge-dim'))).toBe(true);
    await desk.shot();
    desk.nodes.a!.fire('mouseleave.dwspb');
    await desk.shot();
    desk.nodes.c!.fire('mouseleave.dwspb');
    await desk.shot();
    desk.solo = 'a';
    desk.kit.badges.refresh();
    await desk.shot();
    expect(badgeClasses().filter((one) => one.includes('dws-pbadge-sel'))).toHaveLength(1);
  });
});

test('줌이 바뀌면 딱지가 차지하는 크기를 다시 잰다', async () => {
  await onDesk(async (desk) => {
    for (const zoom of [0.5, 0.9, 2]) {
      desk.zoom = zoom;
      watching[1]!.again();
      await desk.shot();
    }
  });
});

test('처음 보는 그림의 잉크는 한 번에 여덟 장까지만 잰다', async () => {
  const perScene: number[][] = [];
  await onDesk(async (desk) => {
    desk.objects = Array.from({ length: 20 }, (_, n) => {
      desk.nodes[`n${n}`] = new FakeNode(at(n % 5 * 250, Math.floor(n / 5) * 200, 200, 150), loadedPicture(40, 30, (k) => (k * n) % 256));
      return picture(`n${n}`, { part: part(n % 3 ? '부품 상세' : '사진') });
    });
    desk.kit.badges.refresh();
    drawn.length = 0;
    const reads: number[] = [];
    for (let step = 0; step < 6; step += 1) { await desk.shot(16); reads.push(drawn.filter((one) => (one as unknown[])[0] === '읽는다').length); }
    perScene.push(reads);
  });
  expect(perScene[1]).toEqual(perScene[0]);
  expect(new Set(perScene[1])).toEqual(new Set([8, 16, 20]));
});

test('그림이 겹치고 섞인 시트에서도 같은 자리에 놓는다', async () => {
  await onDesk(async (desk) => {
    const roll = dice(41);
    for (let round = 0; round < 25; round += 1) {
      const dark = roll.upTo(200);
      desk.objects = Array.from({ length: 10 }, (_, n) => {
        desk.nodes[`n${n}`] = new FakeNode(at(roll.upTo(700), roll.upTo(500), 80 + roll.upTo(200), 60 + roll.upTo(150)),
          loadedPicture(40, 30, (k) => (k % 9 < 4 ? dark : 255)), roll.pick([0, 0, 90, 360]));
        return picture(`n${n}`, { part: roll.next() < 0.3 ? part('사진') : anyPart(roll) });
      });
      desk.kit.badges.refresh();
      await desk.shot();
    }
  });
});

test('딱지 글이 바뀌면 폭을 다시 재어 자리를 맞춘다', async () => {
  await onDesk(async (desk) => {
    for (const label of ['사진', '그림 아님', '정면·내부'] as const) {
      desk.objects = [picture('a', { part: part(label) })];
      desk.kit.badges.refresh();
      await desk.shot();
    }
  }, { zones: () => [at(0, 0, 200, 1040)] });
});

test('저장할 수 없는 사람에게는 딱지도 칩도 보이지 않는다', async () => {
  await onDesk(async (desk) => {
    desk.canSave = false;
    desk.kit.badges.refresh();
    await desk.shot();
    expect(badgeClasses()).toEqual([]);
    chip('unsure').click();
    await desk.shot();
    expect(desk.picked).toEqual([]);
  });
});

test('미분류 칩을 누르면 다음 미분류 그림을 고르고 그 자리로 옮긴다', async () => {
  await onDesk(async (desk) => {
    chip('unsure').click();
    chip('unsure').click();
    await desk.shot();
    chip('unsure').click();
    chip('unsure').click();
    expect(desk.picked).toEqual(['c', 'd', 'c', 'd']);
    const block = (event: Event): void => event.preventDefault();
    need(document, '#dws-part-status').addEventListener('click', block, true);
    chip('unsure').click();
    expect(desk.picked).toHaveLength(4);
    desk.objects = [picture('a', { part: part('사진') })];
    chip('unsure').click();
    await desk.shot();
    expect(desk.picked).toHaveLength(4);
  });
});

test('딱지를 숨기고 다시 보이며, 이 브라우저에 기억한다', async () => {
  await onDesk(async (desk) => {
    chip('eye').click();
    expect(need(document, '.dws-pbadges').className).toContain('dws-pbadges-off');
    await desk.shot();
    desk.nodes.a!.at = at(900, 100);
    desk.nodes.a!.fire('xChange.dwspb');
    await desk.shot();
    chip('eye').click();
    await desk.shot();
    expect(localStorage.getItem(OFF_KEY)).toBe('0');
  });
  await onDesk(async () => {
    expect(chip('eye').title).toBe('그림 종류 딱지 다시 보이기');
  }, {}, () => { localStorage.setItem(OFF_KEY, '1'); });
});

test('기억해 둘 곳을 막은 브라우저에서도 숨겨진다', async () => {
  await sameParts(async (kit) => {
    const shut = (): never => { throw new Error('막힘'); };
    vi.stubGlobal('localStorage', { getItem: shut, setItem: shut });
    new Desk(kit);
    chip('eye').click();
    await vi.advanceTimersByTimeAsync(40);
    expect(need(document, '.dws-pbadges').className).toContain('dws-pbadges-off');
    return document.body.innerHTML;
  }, () => { openPage(); });
});

test('알아보는 동안에는 이름 없는 그림을 세지 않고, 끝나도 0.8초는 보인다', async () => {
  await onDesk(async (desk) => {
    const { progress } = desk.kit.badges;
    const steps: [number, number, (boolean | null | undefined)?][] = [[0, 0], [0, 3, null], [0, 3, true], [1, 3, false], [1, 3], [3, 3], [3, 3], [0, 2, false]];
    for (const [done, total, loading] of steps) { progress(done, total, loading === undefined ? undefined : { loading }); await desk.shot(100); }
    expect(desk.kit.status.waiting()).toBe(true);
    await desk.shot(900);
    progress(2, 2);
    await desk.shot();
    expect(desk.kit.status.waiting()).toBe(false);
    progress(0, 1);
    progress(1, 1);
    await desk.shot(799);
    expect(chip('busy').hidden).toBe(false);
    await desk.shot(40);
    expect(chip('busy').hidden).toBe(true);
  });
});

test('칩이 보이는 0.8초는 처음 뜬 때부터 센다', async () => {
  await onDesk(async (desk) => {
    const { progress } = desk.kit.badges;
    progress(0, 3);
    await desk.shot(500);
    progress(1, 3);
    await desk.shot(200);
    progress(3, 3);
    await desk.shot(150);
    expect(chip('busy').hidden).toBe(true);
  });
});

test('좁은 칩에서는 짧은 글로 바꾸고, 넓어지면 되돌린다', async () => {
  let wide = 200;
  await onDesk(async (desk) => {
    wide = 60;
    desk.kit.badges.progress(1, 12, { loading: false });
    await desk.shot();
    expect(need(document, '.dws-part-status-busy-text').textContent).toBe('분류 중');
    wide = 200;
    watching[0]!.again();
    watching[0]!.again();
    await desk.shot();
    expect(need(document, '.dws-part-status-busy-text').textContent).toBe('그림 종류 알아보는 중');
  }, {}, () => {
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(() => wide);
    vi.spyOn(HTMLElement.prototype, 'scrollWidth', 'get').mockImplementation(function (this: Element) { return (this.textContent ?? '').length * 10; });
  });
});

test('크기가 바뀐 것을 알려 주지 않는 브라우저에서는 창 크기를 듣는다', async () => {
  await sameParts(async (kit) => {
    const desk = new Desk(kit);
    kit.badges.progress(1, 3, { loading: true });
    await desk.shot();
    window.dispatchEvent(new Event('resize'));
    await desk.shot();
    return desk.shots;
  }, () => { openPage(); vi.stubGlobal('ResizeObserver', undefined); });
});

test('칩 자리가 이미 있거나, 앞에 둘 요소가 없거나, 두 번 이어 붙일 때', async () => {
  await sameParts(async (kit) => {
    const found = kit.status.init(null, {});
    need(document, '#anchor').outerHTML = '<i id="dws-save-status"></i><span id="dws-part-status"></span>';
    const bare = { host: need(document, '#stage'), getSheet: () => null, nodeFor: () => null };
    kit.badges.init(bare);
    kit.badges.init({ ...bare, host: need(document, '#canvas') });
    kit.badges.refresh();
    await vi.advanceTimersByTimeAsync(40);
    return [found, document.body.innerHTML];
  }, openPage);
});
