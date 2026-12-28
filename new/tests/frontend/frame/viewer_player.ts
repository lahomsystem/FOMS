/** 옛 사진 크게 보기 창과 새 창에 같은 손짓을 시키고, 그때마다 화면과 막은 이벤트가 같은지 본다. */
import { expect, vi } from 'vitest';
import newTemplate from '../../../templates/frame/scripts/image_viewer.html?raw';
import oldTemplate from '../../../templates/partials/shared/layout_scripts.html?raw';
import { plainHtml } from '../support/screen';

type Page = Record<string, any>;
export type Spot = [x: number, y: number];
type Script = (player: Player) => void;

export const page = window as unknown as Page;
const START = new Date('2026-12-16T14:00:00+09:00').getTime();
const NAMES = ['GlobalImageViewer', 'fomsIsMobileImageViewer', 'erpReplaceThumbnailsWithPresigned', 'fomsUiZoom', 'fomsHub'];
/** 새 템플릿은 처음에 감추는 일을 CSS 에 맡긴다. */
const HIDDEN_BY_CSS = ['global-image-viewer', 'global-viewer-download', 'global-viewer-image', 'global-viewer-video'];
const EXTRAS = '<p id="outside" data-viewer-extra>덧붙인 단추</p>';

const cut = (pattern: RegExp): string => {
  const found = pattern.exec(oldTemplate)?.[0];
  if (!found) throw new Error('옛 템플릿에서 사진 크게 보기 창을 찾지 못했습니다.');
  return found;
};
const oldMarkup = cut(/<div id="global-image-viewer"[\s\S]*?<div id="global-viewer-footer"><\/div>\s*<\/div>/);
const oldScript = cut(/\/\/ Global Immersive Image Viewer Logic[\s\S]*?(?=<\/script>)/);

let undo: (() => void)[] = [];

function trackListeners(target: Window | Document): void {
  const original = target.addEventListener;
  target.addEventListener = ((type: string, listener: EventListener, options?: boolean | AddEventListenerOptions) => {
    original.call(target, type, listener, options);
    undo.push(() => target.removeEventListener(type, listener, options));
  }) as typeof target.addEventListener;
  undo.push(() => { target.addEventListener = original; });
}

function size(target: object, name: string, get: (this: HTMLElement) => unknown): void {
  const before = Object.getOwnPropertyDescriptor(target, name);
  Object.defineProperty(target, name, { get, configurable: true });
  undo.push(() => {
    if (before) Object.defineProperty(target, name, before);
    else delete (target as Page)[name];
  });
}

export function clear(): void {
  undo.reverse().forEach((act) => act());
  undo = [];
  NAMES.forEach((name) => { delete page[name]; });
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  vi.clearAllTimers();
  document.body.innerHTML = '';
  document.body.removeAttribute('style');
  document.documentElement.removeAttribute('data-foms-ui-zoom');
}

/** 셈하는 차례가 달라 생기는 소수 끝자리 차이는 눈에 보이지 않으므로 여섯째 자리까지만 본다. */
const rounded = (value: string): string => value.replace(/-?\d+\.\d+/g, (digits) => String(Number(Number(digits).toFixed(6))));

/** 적힌 순서와 상관없이, CSS 가 감춘 것까지 넣어 적은 모양. */
function lookOf(node: Element): string[] {
  const { style, id } = node as HTMLElement;
  const look = new Map(Array.from(style, (name) => [name, style.getPropertyValue(name)] as const));
  if (HIDDEN_BY_CSS.includes(id) && !look.get('display')) look.set('display', 'none');
  if (id === 'global-viewer-video') ['max-width', 'max-height'].forEach((name) => look.delete(name));
  return [...look].map(([name, value]) => `${name}: ${rounded(value)}`).sort();
}

function pictureOf(node: Element): unknown {
  const others = Array.from(node.attributes, ({ name, value }) => `${name}=${name === 'class' ? value.split(/\s+/).filter(Boolean).sort().join(' ') : value}`)
    .filter((text) => !text.startsWith('style=') && text !== 'class=').sort();
  return [node.tagName, others, lookOf(node), node.children.length ? Array.from(node.children, pictureOf) : node.textContent];
}

/** 문서 하나와 그 앞에 앉은 직원. */
export class Player {
  readonly log: unknown[] = [];
  /** 사진이 놓인 크기. 0 이면 아직 그려지지 않은 사진이다. */
  photo = { width: 300, height: 700 };
  touchDevice = false;

  constructor() {
    const player = this;
    trackListeners(document);
    trackListeners(window);
    size(HTMLElement.prototype, 'offsetWidth', function () { return this.tagName === 'IMG' ? player.photo.width : 0; });
    size(HTMLElement.prototype, 'offsetHeight', function () { return this.tagName === 'IMG' ? player.photo.height : 0; });
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
      return (this.tagName === 'IMG' ? { left: 5, top: 7, width: 900, height: 1200 } : { left: 10, top: 20, width: 390, height: 844 }) as DOMRect;
    });
    vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => { this.log.push('영상 멈춤'); });
    vi.stubGlobal('alert', vi.fn((words: string) => { this.log.push(['알림', words]); }));
    vi.spyOn(window, 'requestAnimationFrame').mockImplementation((act) => { act(0); return 1; });
    vi.spyOn(window, 'matchMedia').mockImplementation((query) => ({ matches: this.touchDevice && query === '(max-width: 991.98px), (pointer: coarse)' }) as MediaQueryList);
    page.fomsUiZoom = () => parseFloat(document.documentElement.getAttribute('data-foms-ui-zoom') || '') || 1;
  }

  note(word: string): void {
    this.log.push([word, page.GlobalImageViewer.getIndex(), document.body.style.overflow, Array.from(document.body.children, pictureOf)]);
  }

  part(name: string): HTMLElement {
    return document.getElementById(`global-viewer-${name}`) as HTMLElement;
  }

  open(files: unknown, index?: unknown): void {
    const answer = page.GlobalImageViewer.open(files, index);
    this.note(`열기 · 돌려준 값 ${answer}`);
  }

  close(): void {
    page.GlobalImageViewer.close();
    this.note('닫기');
  }

  fire(target: EventTarget, type: string, more: object = {}): void {
    const event = Object.assign(new Event(type, { bubbles: true, cancelable: true }), more);
    target.dispatchEvent(event);
    this.note(`${type} · 막음 ${event.defaultPrevented}`);
  }

  click(name: string): void { this.fire(this.part(name), 'click'); }
  key(key: string): void { this.fire(document, 'keydown', { key }); }
  mouse(target: EventTarget, type: string, [clientX, clientY]: Spot, deltaY = 0): void { this.fire(target, type, { clientX, clientY, deltaY }); }

  /** 화면에 닿아 있는 손가락과, 방금 떼거나 댄 손가락을 넘긴다. */
  touch(type: 'start' | 'move' | 'end' | 'cancel', touches: Spot[], changed: Spot[] = touches): void {
    const fingers = (spots: Spot[]): object[] => spots.map(([clientX, clientY]) => ({ clientX, clientY }));
    this.fire(this.part('stage'), `touch${type}`, { touches: fingers(touches), changedTouches: fingers(changed) });
  }

  swipe(from: Spot, to: Spot, ms: number): void {
    this.touch('start', [from]);
    this.touch('move', [to]);
    this.pass(ms);
    this.touch('end', [], [to]);
  }

  tap(at: Spot): void {
    this.touch('start', [at]);
    this.touch('end', [], [at]);
  }

  /** 두 손가락을 벌리거나 오므린다. 손은 떼지 않는다. */
  pinch([x, y]: Spot, from: number, to: number, [endX, endY]: Spot = [x, y]): void {
    this.touch('start', [[x - from / 2, y], [x + from / 2, y]]);
    this.touch('move', [[endX - to / 2, endY], [endX + to / 2, endY]]);
  }

  pass(ms: number): void {
    vi.advanceTimersByTime(ms);
    this.note(`${ms}ms 지남`);
  }
}

async function play(markup: string, load: () => unknown, script: Script, before: Script): Promise<Player> {
  clear();
  vi.resetModules();
  vi.setSystemTime(START);
  const player = new Player();
  document.body.innerHTML = `${plainHtml(markup).replace(/<!--[\s\S]*?-->/g, '')}${EXTRAS}`;
  before(player);
  await load();
  document.dispatchEvent(new Event('DOMContentLoaded'));
  player.note('처음');
  script(player);
  return player;
}

/** 옛것과 새것이 적은 것이 똑같은지 보고, 새것이 적은 것을 돌려준다. */
export async function sameAsOld(script: Script, before: Script = () => {}): Promise<Player> {
  const old = await play(oldMarkup, () => { new Function(oldScript)(); }, script, before);
  const now = await play(newTemplate, () => import('../../../frontend/frame/viewer/index'), script, before);
  expect(now.log).toEqual(old.log);
  return now;
}
