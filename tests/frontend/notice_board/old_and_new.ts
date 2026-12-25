/** 옛 공지 스크립트와 새 것을 같은 문서에 차례로 실어, 같은 일을 시켰을 때 적힌 것이 같은지 본다. */
import { expect, onTestFinished, vi } from 'vitest';
import galleryText from '../../../static/js/foms/foms-notice-gallery.js?raw';
import zoomText from '../../../static/js/foms/foms-notice-gallery-zoom.js?raw';
import popupText from '../../../static/js/foms/foms-notice-popup.js?raw';
import { nextTurn } from '../support/turn';

type Answer = () => Response | Promise<Response>;
type Page = Window & { FomsNoticeGallery?: unknown; FomsNoticeGalleryZoom?: unknown };
export type Script = (player: Player) => Promise<void>;

/** 문서 하나. 화면이 보낸 요청과 그때그때의 화면을 적는다. */
export class Player {
  readonly log: unknown[] = [];
  readonly sent: string[] = [];
  /** 다음 요청부터 차례로 줄 답. */
  readonly answers: Answer[] = [];

  find(selector: string): HTMLElement {
    const node = document.querySelector<HTMLElement>(selector);
    if (!node) throw new Error(`${selector} 이(가) 없습니다.`);
    return node;
  }

  async fetch(url: string, init: RequestInit): Promise<Response> {
    this.sent.push(url);
    this.log.push(['보냄', url, init]);
    const answer = this.answers.shift();
    if (!answer) throw new Error(`답을 정하지 않은 요청입니다: ${url}`);
    return answer();
  }

  note(word: string): void {
    const at = document.activeElement;
    this.log.push([word, document.body.innerHTML, at?.outerHTML.slice(0, 80), document.documentElement.className]);
  }

  /** 문서를 다 읽은 뒤 돌던 일까지 마친다. */
  async ready(): Promise<void> {
    document.dispatchEvent(new Event('DOMContentLoaded'));
    await this.settle('준비');
  }

  async settle(word: string): Promise<void> {
    for (let i = 0; i < 5; i += 1) await nextTurn();
    this.note(word);
  }

  async click(selector: string): Promise<void> {
    this.find(selector).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
    this.note(`${selector} 누른 바로 뒤`);
    await this.settle(`${selector} 누름`);
  }

  key(key: string, shiftKey = false): boolean {
    const event = new KeyboardEvent('keydown', { key, shiftKey, bubbles: true, cancelable: true });
    let isPassed = false;
    const target = document.activeElement ?? document.body;
    const pass = (): void => { isPassed = true; };
    target.addEventListener('keydown', pass);
    target.dispatchEvent(event);
    target.removeEventListener('keydown', pass);
    this.note(`${key} ${shiftKey} 막음 ${event.defaultPrevented} 내려옴 ${isPassed}`);
    return isPassed;
  }

  focus(selector: string): void {
    this.find(selector).focus();
    this.note(`${selector} 초점`);
  }
}

export async function loadOld(): Promise<void> {
  for (const text of [zoomText, galleryText, popupText]) new Function(text.replace(/\r\n/g, '\n'))();
}

export async function loadNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/notice_board/main');
}

let undo: (() => void)[] = [];

function trackListeners(): void {
  for (const target of [window, document]) {
    const original = target.addEventListener;
    const add = original.bind(target) as Window['addEventListener'];
    target.addEventListener = ((type: string, listener: EventListener, options?: boolean) => {
      add(type, listener, options);
      undo.push(() => target.removeEventListener(type, listener, options));
    }) as typeof target.addEventListener;
    undo.push(() => { target.addEventListener = original; });
  }
}

function clear(): void {
  undo.reverse().forEach((act) => act());
  undo = [];
  delete (window as Page).FomsNoticeGallery;
  delete (window as Page).FomsNoticeGalleryZoom;
  document.body.innerHTML = '';
  document.documentElement.className = '';
}

export async function play(load: () => Promise<void>, markup: string, script: Script): Promise<Player> {
  clear();
  trackListeners();
  document.body.innerHTML = markup;
  const player = new Player();
  vi.stubGlobal('fetch', (url: string, init: RequestInit) => player.fetch(url, init));
  await load();
  await script(player);
  return player;
}

/** 옛것과 새것에 같은 일을 시켜 적힌 것이 모두 같은지 보고, 새것을 돌려준다. */
export async function same(markup: string, script: Script): Promise<Player> {
  onTestFinished(() => { clear(); vi.unstubAllGlobals(); });
  const old = await play(loadOld, markup, script);
  const now = await play(loadNew, markup, script);
  expect(now.log).toEqual(old.log);
  return now;
}
