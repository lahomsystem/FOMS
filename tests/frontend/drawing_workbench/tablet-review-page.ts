/** 태블릿 카드 모음 위에 틀의 진짜 큰 그림 창을 띄우고, 도면을 보며 판정하는 일을 대신한다. */
import { readFileSync } from 'node:fs';
import { onTestFinished, vi } from 'vitest';
import layout from '../../../templates/partials/shared/layout_scripts.html?raw';
import { need } from '../support/screen';
import { answered, type Options, type Run, same, type Tab } from './dashboard-screen';
import { cardOf, galleryHtml, holdTablet, openSheet, type Tablet, tap } from './tablet-gallery-page';

const OLD = readFileSync('static/js/foms/tablet-drawing-review.js', 'utf8');
const LAYOUT = readFileSync('static/js/runtime/layout-scripts-core.js', 'utf8');
const VIEWER = /<div id="global-image-viewer"[\s\S]*?<div id="global-viewer-footer"><\/div>\s*<\/div>/;
const NAMES = ['GlobalImageViewer', '__FOMS_LAYOUT_SCRIPTS_CORE_BOUND', '__FOMS_DRAWING_REVIEW_BOUND', 'fomsShowToast'];

export const HINT_KEY = 'fomsDrawingLongpressHintSeen';
export const HINT = '.foms-drawing-gallery-hint';
export const BAR = '.foms-viewer-actions';
export const act = (name: string): string => `[data-act="${name}"]`;
export const chip = (reason: string): string => `[data-chip="${reason}"]`;
export const thumb = (id: number): string => `${cardOf(id)} .foms-drawing-gallery-card__thumb`;
export const confirmUrl = (id: number): string => `POST /api/orders/${id}/confirm-drawing-receipt`;
export const returnUrl = (id: number): string => `POST /api/orders/${id}/request-revision`;

export function runOldReview(): Promise<void> {
  (new Function(OLD) as () => void)();
  return Promise.resolve();
}

export async function runNewReview(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/drawing_workbench/list/tablet-review-main');
}

export interface CardSpec {
  status?: string;
  confirm?: boolean;
  revise?: boolean;
  change?: boolean;
  customer?: string;
  dday?: string;
  install?: string;
  /** 카드에 적힌 도면 글. null 이면 그림이 없는 카드다. */
  files?: string | null;
}

export function filesText(id: number, count = 2): string {
  return JSON.stringify(Array.from({ length: count }, (_, i) => {
    const key = `d${id}/${i + 1}.png`;
    return { key, view_url: `/api/files/view/${key}`, download_url: `/api/files/download/${key}`, filename: `도면 ${i + 1}` };
  }));
}

/** 서버가 카드에 채우는 값을 적는다. */
function fillCard(card: HTMLElement, spec: CardSpec): void {
  const id = Number(card.getAttribute('data-order-id'));
  const { status = 'TRANSFERRED', confirm = true, revise = true, change = false, customer = `CLAUDE-TEST-${id}`, dday = 'D-3', install = '12/28 · 12/29' } = spec;
  const files = spec.files === undefined ? filesText(id) : spec.files;
  const values = {
    'drawing-status': status, 'can-confirm': confirm ? '1' : '', 'can-revise': revise ? '1' : '', 'order-change': change ? '1' : '', customer, dday, install,
  };
  Object.entries(values).forEach(([name, value]) => { card.setAttribute(`data-foms-${name}`, value); });
  if (status !== 'RETURNED') card.querySelector('.foms-drawing-gallery-chip.is-urgent')!.remove();
  const place = need(card, '.foms-drawing-gallery-card__thumb');
  if (files !== null) place.setAttribute('data-foms-drawing-files', files);
  else ['data-foms-drawing-files', 'data-foms-drawing-viewer'].forEach((name) => { place.removeAttribute(name); });
}

export interface ReviewOptions extends Options {
  cards?: Record<number, CardSpec>;
  isTablet?: boolean;
  /** 이 기기에 남은 '안내를 봤다' 표시. */
  seen?: string;
  /** 큰 그림 창의 스크립트가 실렸는지. */
  hasViewer?: boolean;
  /** 토스트를 띄우는 스크립트가 실렸는지. */
  hasToast?: boolean;
  /** 탭을 연 뒤 스크립트를 싣기 전에 할 일. */
  prepare?: () => void;
}

function forgetTab(): void {
  NAMES.forEach((name) => { delete (window as unknown as Record<string, unknown>)[name]; });
  window.localStorage.clear();
}

/** 틀이 문서마다 한 번 싣는 것. 토스트와 경고도 일어난 일에 함께 적는다. */
function openTab({ seen = '1', hasViewer = true, hasToast = true, isTablet = true, prepare }: ReviewOptions): Tablet {
  forgetTab();
  if (seen) window.localStorage.setItem(HINT_KEY, seen);
  const tablet = holdTablet({ isTablet, styled: false });
  vi.spyOn(console, 'warn').mockImplementation((...told: unknown[]) => { console.error('경고', ...told); });
  if (hasToast) window.fomsShowToast = (text) => { window.alert(`토스트 ${text}`); };
  document.body.insertAdjacentHTML('beforeend', VIEWER.exec(layout)![0]);
  if (hasViewer) (new Function(LAYOUT) as () => void)();
  prepare?.();
  return tablet;
}

/** 옛 스크립트와 새 엔트리에 같은 일을 시켜 견준다. */
export function sameReview(scenario: (tab: Tab, tablet: Tablet) => unknown, options: ReviewOptions = {}): ReturnType<typeof same> {
  let tablet: Tablet;
  onTestFinished(forgetTab);
  return same((tab) => scenario(tab, tablet), { runs: [runOldReview, runNewReview], ...options, ...reviewPage(options, (opened) => { tablet = opened; }) });
}

/** 카드를 채운 화면. 탭을 처음 열 때만 틀의 스크립트를 싣는다. */
export function reviewPage(options: ReviewOptions = {}, onOpen: (tablet: Tablet) => void = () => undefined): Options {
  return {
    page: galleryHtml,
    before: (main) => {
      main.querySelectorAll<HTMLElement>('.foms-drawing-gallery-card[data-order-id]').forEach((card) => {
        fillCard(card, options.cards?.[Number(card.getAttribute('data-order-id'))] ?? {});
      });
      if (!document.getElementById('global-image-viewer')) onOpen(openTab(options));
      options.before?.(main);
    },
  };
}

export type { Run };

/** 큰 그림 창에 무엇이 보이는지. */
export interface Shown {
  image: string | null;
  line: string[];
  counter: string | null;
  buttons: string[];
  status: string | null;
}

/** 닫혀 있으면 null 이다. */
export function shown(): Shown | null {
  const viewer = document.getElementById('global-image-viewer')!;
  if (viewer.getAttribute('aria-hidden') === 'true') return null;
  const texts = (selector: string): string[] => Array.from(viewer.querySelectorAll(selector), (each) => each.textContent ?? '');
  const isPanelOpen = viewer.querySelector<HTMLElement>('.foms-viewer-actions__panel')?.hidden === false;
  const row = isPanelOpen ? '.foms-viewer-actions__panel button' : `${BAR} > .foms-viewer-actions__row button`;
  return {
    image: viewer.querySelector('#global-viewer-image')!.getAttribute('src'),
    line: texts('.foms-viewer-context > span'),
    counter: texts('.foms-viewer-actions__counter')[0] ?? null,
    buttons: texts(row),
    status: texts('.foms-viewer-actions__status')[0] ?? null,
  };
}

export const imageOf = (id: number, sheet = 1): string => `/api/files/view/d${id}/${sheet}.png`;

export async function press(selector: string): Promise<void> {
  tap(selector);
  await answered();
}

export const note = (): HTMLTextAreaElement => document.querySelector<HTMLTextAreaElement>('.foms-viewer-actions__note')!;

/** 막대의 단추가 몇 개 잠겼는지. */
export function locked(): string {
  const buttons = Array.from(document.querySelectorAll<HTMLButtonElement>(`${BAR} button`));
  return `${buttons.filter((button) => button.disabled).length}/${buttons.length}`;
}

/** 관리 시트에 저장만 해 둔 그림들. */
export function openStrip(images: readonly { url?: string; name?: string }[]): HTMLElement {
  const sheet = openSheet('7');
  const strip = need(sheet, '.foms-drawing-sheet__strip');
  const figure = need(strip, 'figure');
  strip.replaceChildren(...images.map(({ url, name }) => {
    const made = figure.cloneNode(true) as HTMLElement;
    const image = need(made, 'img');
    if (url === undefined) image.removeAttribute('data-view-url');
    else image.setAttribute('data-view-url', url);
    image.setAttribute('data-filename', name ?? '');
    return made;
  }));
  return sheet;
}
