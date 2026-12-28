/** 작업실 목록에 태블릿 카드 모음을 함께 띄우고, 손가락으로 누르고 끄는 일을 대신한다. */
import { readFileSync } from 'node:fs';
import { onTestFinished, vi } from 'vitest';
import galleryBody from '../../../templates/drawing/partials/tablet_gallery_body.html?raw';
import sheetBody from '../../../templates/drawing/partials/tablet_sheet_body.html?raw';
import { need, plainHtml } from '../support/screen';
import { listHtml, type Options, runNew as runNewList, runOld as runOldList, same, type Tab } from './dashboard-screen';

export const SIZE_KEY = 'foms:drawing-gallery-size';
export const BAR = '.foms-tablet-bulk-bar';
export const BAR_ASSIGN = '[data-foms-drawing-select-assign]';
export const BAR_CLEAR = '[data-foms-drawing-select-clear]';
export const BULK = '[data-foms-drawing-bulk-assign]';
export const SEND = '[data-foms-drawing-transfer]';
export const cardOf = (id: number): string => `.foms-drawing-gallery-card[data-order-id="${id}"]`;

const OLD = ['drawing/drawing-fix-send', 'drawing/pen-final-ask', 'foms/tablet-drawing-gallery'].map((name) => readFileSync(`static/js/${name}.js`, 'utf8'));
const TABLET = '(min-width: 992px) and (orientation: landscape) and (pointer: coarse)';

/** 카드 모음의 스크립트만 싣는다. */
export async function runOldGallery(): Promise<void> {
  await Promise.resolve();
  OLD.forEach((source) => { (new Function(source) as () => void)(); });
}

export async function runNewGallery(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/drawing_base/fix/send-main');
  await import('../../../frontend/drawing_base/fix/pen-final-main');
  await import('../../../frontend/drawing_workbench/list/tablet-gallery-main');
}

/** 목록 화면의 스크립트까지 템플릿이 싣는 차례대로 싣는다. */
async function runOld(): Promise<void> {
  await runOldGallery();
  await runOldList();
}

async function runNew(): Promise<void> {
  await runNewGallery();
  await runNewList();
}

const CARD = /<a class="foms-drawing-gallery-card\{%[\s\S]*?<\/a>/;
const withoutFiles = (html: string): string => html.replace(/<link[^>]*>|<script[\s\S]*?<\/script>/g, '');

export function galleryHtml(ids: readonly number[]): string {
  const piece = CARD.exec(galleryBody)![0];
  const cards = ids.map((id) => plainHtml(piece.replace(/\{\{ r\.id \}\}/g, String(id))).replace(/href="[^"]*"/, `href="/erp/drawing-workbench/${id}"`));
  return plainHtml(withoutFiles(galleryBody).replace(CARD, '@카드@')).replace('@카드@', () => cards.join(''));
}

export const galleryPage = (ids: readonly number[], fresh: boolean): string => listHtml(ids, fresh) + galleryHtml(ids);

/** 관리 시트. `fix` 는 생산으로 넘어간 주문의 시트다. */
export function openSheet(id: string, { fix = false } = {}): HTMLElement {
  const FIX_ATTRIBUTES = 'data-foms-drawing-fix data-foms-fix-sheets="s1,,s 2" data-foms-fix-mode="add"';
  const source = sheetBody.replace(/\{% if fix %\} data-foms-drawing-fix [^{]*\{\{[^}]*\}\}[^{]*\{\{[^}]*\}\}"\{% endif %\}/, fix ? ` ${FIX_ATTRIBUTES}` : '')
    .replace(/\{% if transfer_block_reason %\}disabled[\s\S]*?\{% endif %\}>/, '>').replace(/\{\{ order_id \}\}/g, id);
  const sheet = document.createElement('aside');
  sheet.innerHTML = plainHtml(source);
  if (!fix) sheet.querySelector('[data-foms-drawing-fix-box]')!.remove();
  document.body.append(sheet);
  return sheet;
}

/** 가로로 든 태블릿 흉내. */
export interface Tablet {
  /** 태블릿을 돌리거나 마우스를 꽂는다. */
  turn(isTablet: boolean): void;
}

interface TabletOptions {
  isTablet?: boolean;
  /** 태블릿 모양 파일이 실렸는지. */
  styled?: boolean;
  /** 화면이 바뀌면 알리는 함수의 이름. 옛 사파리는 `addListener` 만 안다. */
  tells?: 'addEventListener' | 'addListener';
}

export function markStyled(isStyled: boolean): void {
  if (isStyled) document.body.style.setProperty('--foms-tablet-ui', ' ready ');
  else document.body.removeAttribute('style');
}

export function holdTablet({ isTablet = true, styled = true, tells = 'addEventListener' }: TabletOptions = {}): Tablet {
  const listeners: (() => void)[] = [];
  const query = { matches: isTablet, [tells]: (...told: unknown[]) => { listeners.push(told.pop() as () => void); } };
  vi.stubGlobal('matchMedia', (text: string) => (text === TABLET ? query : { matches: false }));
  markStyled(styled);
  return {
    turn: (next) => {
      query.matches = next;
      listeners.forEach((listener) => { listener(); });
    },
  };
}

export interface GalleryOptions extends Options {
  tablet?: TabletOptions;
  /** 이 기기에 기억해 둔 크기. */
  size?: string;
}

/** 목록 없이 카드 모음과 그 스크립트만 싣는다. */
export const GALLERY_ONLY: GalleryOptions = { page: galleryHtml, runs: [runOldGallery, runNewGallery] };

/** 옛 스크립트와 새 엔트리에 같은 일을 시켜 견준다. */
export function sameGallery(scenario: (tab: Tab, tablet: Tablet) => unknown, options: GalleryOptions = {}): ReturnType<typeof same> {
  let tablet: Tablet;
  onTestFinished(() => {
    markStyled(false);
    window.localStorage.clear();
  });
  return same((tab) => scenario(tab, tablet), {
    page: galleryPage,
    runs: [runOld, runNew],
    ...options,
    before: (main) => {
      window.localStorage.clear();
      if (options.size !== undefined) window.localStorage.setItem(SIZE_KEY, options.size);
      tablet = holdTablet(options.tablet);
      options.before?.(main);
    },
  });
}

/** 카드가 고른 꼴인지, 고르기 칸이 켜졌는지, 막대가 무엇을 보이는지. */
export function picked(): { cards: string[]; boxes: string[]; bar: string | null } {
  const cards = Array.from(document.querySelectorAll('.foms-drawing-gallery-card.is-selected'), (card) => card.getAttribute('data-order-id')!);
  const boxes = Array.from(document.querySelectorAll<HTMLInputElement>('.order-checkbox:checked'), (box) => box.value);
  const bar = document.querySelector<HTMLElement>(BAR);
  return { cards, boxes, bar: bar && !bar.hidden ? bar.querySelector('span')!.textContent : null };
}

/** 문서 어디에 있든 누른다. 막대와 시트는 화면 바깥에 붙는다. */
export function tap(selector: string): void {
  need(document, selector).click();
}

export function pointer(name: string, selector: string, init: PointerEventInit = {}): void {
  const event = new PointerEvent(`pointer${name}`, { bubbles: true, pointerType: 'touch', clientX: 100, clientY: 100, ...init });
  need(document, selector).dispatchEvent(event);
}

/** 손가락으로 톡 누른다. */
export function touch(selector: string): void {
  pointer('down', selector);
  pointer('up', selector);
  tap(selector);
}

/** 길게 눌렀다 뗀다. 손을 떼면 브라우저가 누름을 한 번 더 보낸다. */
export function longPress(selector: string, { ms = 500 } = {}): void {
  pointer('down', selector);
  vi.advanceTimersByTime(ms);
  pointer('up', selector);
  tap(selector);
}
