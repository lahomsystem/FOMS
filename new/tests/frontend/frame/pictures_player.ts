/** 사진 넘겨 보기와 붙임 미리 보기의 옛 스크립트와 새 스크립트에 같은 손짓을 시키고, 그때마다 화면이 같은지 본다. */
import { expect, vi } from 'vitest';
import oldBridge from '../../../static/js/foms/attachment-preview-modal-bridge.js?raw';
import oldZoom from '../../../static/js/foms/attachment-preview-zoom.js?raw';
import oldOpen from '../../../static/js/foms/erp-attachment-preview-open.js?raw';
import oldLightbox from '../../../static/js/foms/lightbox.js?raw';
import { clearPage, load, page, watchListeners, type Which } from './parts_player';

export type Spot = [x: number, y: number];
export type Script = (player: Player) => void;
export type Piece = keyof typeof PIECES;

const PIECES = {
  lightbox: [oldLightbox, () => import('../../../frontend/frame/pieces/lightbox')],
  zoom: [oldZoom, () => import('../../../frontend/frame/pieces/preview-zoom')],
  open: [oldOpen, () => import('../../../frontend/frame/pieces/preview-open')],
  bridge: [oldBridge, () => import('../../../frontend/frame/pieces/preview-bridge')],
} as const;

const NAMES = ['fomsMountLightboxes', 'fomsOpenLightboxUrl', '__FOMS_LIGHTBOX_BOUND', 'fomsOpenAttachmentPreviewFullscreen',
  'fomsResetAttachmentPreviewZoom', 'fomsApplyAttachmentPreviewZoom', 'fomsBindAttachmentPreviewImageZoom', 'fomsBindAttachmentPreviewModalZoomReset',
  '__FOMS_ERP_ATTACHMENT_PREVIEW_OPEN_BOUND', 'fomsOpenErpAttachmentPreview', 'fomsOpenErpAttachmentPreviewModal', 'fomsMountErpAttachmentPreviewGalleries',
  'openAttachmentPreviewModal', 'fomsOpenAttachmentPreviewFromRecord', 'fomsUiZoom', 'fomsIsMobileImageViewer', 'GlobalImageViewer', 'bootstrap'];

export const VIEWER = '<div id="global-image-viewer" style="display: none" aria-hidden="true"><button id="viewer-button">다음</button></div>';

const call = (name: string, args: unknown[]): unknown => (page[name] as (...given: unknown[]) => unknown)(...args);

/** 문서 하나와 그 앞에 앉은 직원. */
export class Player {
  readonly log: unknown[] = [];
  photo = { width: 300, height: 700 };
  stage = { width: 390, height: 500 };
  held = new Set<number>();

  constructor(readonly which: Which) {
    const player = this;
    const size = (name: 'offsetWidth' | 'offsetHeight' | 'clientWidth' | 'clientHeight', get: () => number): void => {
      vi.spyOn(HTMLElement.prototype, name, 'get').mockImplementation(get);
    };
    size('offsetWidth', () => player.photo.width);
    size('offsetHeight', () => player.photo.height);
    size('clientWidth', () => player.stage.width);
    size('clientHeight', () => player.stage.height);
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(() => player.stage as DOMRect);
    Object.assign(HTMLElement.prototype, {
      setPointerCapture: (id: number) => { player.held.add(id); },
      hasPointerCapture: (id: number) => player.held.has(id),
      releasePointerCapture: (id: number) => { if (!player.held.delete(id)) throw new Error('잡고 있지 않은 손가락'); },
    });
    vi.stubGlobal('alert', (words: string) => { this.log.push(['알림', words]); });
    vi.spyOn(console, 'error').mockImplementation((...words: unknown[]) => { this.log.push(['오류 글', words]); });
    page.fomsUiZoom = () => parseFloat(document.documentElement.getAttribute('data-foms-ui-zoom') || '') || 1;
    page.bootstrap = { Modal: { getOrCreateInstance: (modal: Element) => ({ show: () => modal.classList.add('show') }) } };
  }

  /** 휴대폰이면 사진을 공용 크게 보기 창으로 연다. */
  bigViewer({ phone = false, broken = false } = {}): void {
    const root = (): HTMLElement | null => document.getElementById('global-image-viewer');
    page.fomsIsMobileImageViewer = () => phone;
    page.GlobalImageViewer = {
      open: (files: unknown, index: unknown) => {
        this.log.push(['크게 보기', JSON.parse(JSON.stringify(files)), index]);
        if (broken) throw new Error('열지 못함');
        root()?.setAttribute('style', 'display: flex');
        root()?.setAttribute('aria-hidden', 'false');
        document.body.style.overflow = 'hidden';
      },
      close: () => {
        this.log.push('크게 보기 닫음');
        root()?.setAttribute('style', 'display: none');
        root()?.setAttribute('aria-hidden', 'true');
        document.body.style.overflow = '';
      },
    };
  }

  note(word: string): void {
    this.log.push([word, document.documentElement.className, document.body.style.overflow, document.activeElement?.id, document.body.innerHTML]);
  }

  run(name: string, ...args: unknown[]): void {
    this.note(`${name} · 돌려준 값 ${call(name, args)}`);
  }

  part(selector: string): HTMLElement {
    const found = Array.from(document.querySelectorAll<HTMLElement>(selector)).pop();
    if (!found) throw new Error(`화면에 ${selector} 자리가 없습니다.`);
    return found;
  }

  fire(target: string | EventTarget, type: string, more: object = {}): void {
    const event = Object.assign(new Event(type, { bubbles: true, cancelable: true }), more);
    const node = typeof target === 'string' ? this.part(target) : target;
    const outside = vi.fn();
    document.addEventListener(type, outside);
    node.dispatchEvent(event);
    document.removeEventListener(type, outside);
    this.note(`${type} · 막음 ${event.defaultPrevented} · 밖에서 들음 ${outside.mock.calls.length}`);
  }

  click(selector: string): void { this.fire(selector, 'click'); }
  key(key: string, target: string | EventTarget = document): void { this.fire(target, 'keydown', { key }); }
  wheel(selector: string, deltaY: number): void { this.fire(selector, 'wheel', { deltaY }); }

  /** 화면에 닿아 있는 손가락과, 방금 떼거나 댄 손가락을 넘긴다. */
  touch(selector: string, type: 'start' | 'move' | 'end', touches: Spot[], changed: Spot[] = touches): void {
    const fingers = (spots: Spot[]): object[] => spots.map(([clientX, clientY]) => ({ clientX, clientY }));
    this.fire(selector, `touch${type}`, { touches: fingers(touches), changedTouches: fingers(changed) });
  }

  pointer(selector: string, type: 'down' | 'move' | 'up' | 'cancel', [clientX, clientY]: Spot, pointerId = 1, more: object = {}): void {
    this.fire(selector, `pointer${type}`, { clientX, clientY, pointerId, pointerType: 'touch', button: 0, ...more });
  }

  pass(ms: number): void {
    vi.advanceTimersByTime(ms);
    this.note(`${ms}ms 지남`);
  }
}

export function clearPictures(): void {
  clearPage();
  NAMES.forEach((name) => { delete page[name]; });
  document.documentElement.className = '';
  document.documentElement.removeAttribute('data-foms-ui-zoom');
  // 문서 몸에 달린 듣기도 함께 버린다.
  document.body.replaceWith(document.createElement('body'));
}

interface Scene {
  pieces: Piece[];
  html: string;
  /** 스크립트를 싣기 전에 할 일. */
  before?: Script;
}

async function play(which: Which, { pieces, html, before }: Scene, script: Script): Promise<Player> {
  clearPictures();
  const player = new Player(which);
  watchListeners();
  document.body.innerHTML = html;
  before?.(player);
  for (const piece of pieces) await load(which, PIECES[piece][0], PIECES[piece][1]);
  player.note('처음');
  script(player);
  // 크게 보기 창이 닫힌 것을 지켜보는 일은 한 박자 늦다.
  await Promise.resolve();
  await vi.advanceTimersByTimeAsync(0);
  player.note('끝');
  return player;
}

/** 옛것과 새것이 적은 것이 똑같은지 보고, 새것이 적은 것을 돌려준다. */
export async function sameAsOld(scene: Scene, script: Script): Promise<Player> {
  const old = await play('old', scene, script);
  const now = await play('new', scene, script);
  expect(now.log).toEqual(old.log);
  return now;
}
