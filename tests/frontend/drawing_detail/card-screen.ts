/** 작업실 상세의 카드를 옛 스크립트와 새 엔트리로 눌러 보는 도구. 보낸 요청 · 확인 창 · 새로 읽기를 차례대로 적는다. */

import { readFileSync } from 'node:fs';
import { vi } from 'vitest';
import { type json, cut } from '../support/server';
import { need, plainHtml } from '../support/screen';
import { calm, hung, same, type Side } from './document';

type Answer = ReturnType<typeof json>;

const MAINS: Record<string, () => Promise<unknown>> = {
  'drawing/workbench-as': () => import('../../../frontend/drawing_detail/cards/as-main'),
  'drawing/workbench-as-files': () => import('../../../frontend/drawing_detail/cards/as-files-main'),
  'drawing/order-change-banner': () => import('../../../frontend/drawing_detail/cards/order-change-banner-main'),
  'foms/drawing-stray-files': () => import('../../../frontend/drawing_detail/cards/stray-files-main'),
};

const NAMES = [
  '__FOMS_DW_ORDER_CHANGE_BOUND', '__FOMS_DRAWING_AS_BOUND', '__FOMS_DRAWING_AS_FILES_BOUND', '__FOMS_DRAWING_STRAY_FILES_BOUND',
  'FomsDrawingAsCard', 'FomsAsRoomPush', 'compressImageFile', 'openDrawingGatewayImageViewer', 'showToast',
];

/** 서버 오류의 까닭은 글이 아니라 묶음으로 온다. 옛 화면은 `[object Object]` 를 보이고 새 화면은 글을 보인다. */
export const BUNDLE = { code: 'INTERNAL', message: '서버가 잠시 바빠요' };

export const file = (name: string, size = 3, lastModified = 5): File => {
  const made = new File(['abc'], name, { lastModified });
  Object.defineProperty(made, 'size', { value: size });
  return made;
};

/** 옛 화면에 남은 `[object Object]` 를 새 화면이 보일 글로 바꾼다. 일부러 다르게 둔 이것만 빼고 견주려는 것이다. */
export const bundleText = (text: string): string => text.replace('[object Object]', BUNDLE.message);

function showBundleText(): void {
  document.querySelectorAll('[role="status"], [data-dw-stray-status]').forEach((line) => {
    if (line.textContent?.includes('[object Object]')) line.textContent = bundleText(line.textContent);
  });
}

/**
 * 옛 스크립트를 싣는다. 답을 기다리는 사이 카드가 사라지면 옛 스크립트는 오류를 내고 거기서 멈춘다.
 * 멈춘 뒤의 화면을 새것과 견주려고, 시험 틀이 실패로 치지 않게 그 오류만 받아 둔다.
 */
function runOld(name: string): void {
  const source = readFileSync(`static/js/${name}.js`, 'utf8')
    .replace(/^( *(?:if \(.*\) )?)((?:act|start|drop)\(.*btn\));$/gm, '$1$2.catch(function () {});');
  (new Function(source) as () => void)();
}

/** 한 장면에서 직원이 하는 일과, 그동안 적힌 것. */
export class Screen {
  readonly log: unknown[] = [];
  /** 차례대로 줄 답. 비면 인터넷이 끊긴 것으로 친다. */
  readonly replies: (Answer | Promise<Answer>)[] = [];
  /** 확인 창에서 고를 것. */
  agrees = true;

  constructor(readonly side: Side) {
    let key = 0;
    vi.stubGlobal('fetch', async (url: string, options: RequestInit) => {
      this.log.push(['보낸다', url, plainOptions(options)]);
      return (await this.replies.shift() ?? cut)();
    });
    vi.spyOn(window.crypto, 'randomUUID').mockImplementation(() => `열쇠-${key += 1}` as never);
    window.confirm = (text) => { this.log.push(['묻는다', text]); return this.agrees; };
    window.open = (...args) => { this.log.push(['새 탭', ...args]); return null; };
    vi.spyOn(window.location, 'reload').mockImplementation(() => { this.log.push(['새로 읽는다']); });
    Element.prototype.scrollIntoView = function scroll(this: Element, options) { hung.scrolled = [this.id || this.className, options]; };
  }

  /** 스크립트를 싣는다. 화면을 갈아 끼울 때처럼 다시 실을 수 있다. */
  async run(...names: string[]): Promise<void> {
    for (const name of names) await this.load(this.side, name);
  }

  /** 스위치를 바꾼 탭처럼 한쪽 스크립트를 골라 싣는다. 빌드한 파일처럼 저마다 모듈 값을 새로 갖는다. */
  async load(side: Side, name: string): Promise<void> {
    vi.resetModules();
    if (side === '옛') runOld(name);
    else await MAINS[name]?.();
  }

  /** 화면에 남은 것을 적는다. */
  look(name: string): void {
    const { activeElement } = document;
    if (this.side === '옛') showBundleText();
    this.log.push([name, document.body.innerHTML, activeElement?.id || activeElement?.tagName, hung.scrolled]);
  }

  async press(selector: string): Promise<void> {
    const event = new MouseEvent('click', { bubbles: true, cancelable: true });
    need(document, selector).dispatchEvent(event);
    this.log.push(['누른다', selector, event.defaultPrevented]);
    await calm();
    this.look(selector);
  }

  /** 미뤄 둔 일이 돌 만큼 시간을 보낸다. */
  wait(ms: number): void {
    vi.advanceTimersByTime(ms);
    this.log.push([`${ms}ms 뒤`]);
  }

  /** 앞에서부터 요청만 고른다. */
  sent(): unknown[][] {
    return (this.log as unknown[][]).filter(([what]) => what === '보낸다').map((line) => line.slice(1));
  }

  count(what: string): number {
    return (this.log as unknown[][]).filter(([name]) => name === what).length;
  }
}

function plainOptions({ body, ...rest }: RequestInit): unknown {
  if (!(body instanceof FormData)) return { ...rest, body };
  return { ...rest, body: Array.from(body, ([name, value]) => [name, value instanceof File ? value.name : value]) };
}

/** 장면을 옛것과 새것으로 돌려 적은 것이 같은지 본다. */
export async function sameScreen<T>(scene: (screen: Screen) => Promise<T>): Promise<T> {
  const { read } = await same([...NAMES, 'scrolled'], async (side) => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    const screen = new Screen(side);
    const read = await scene(screen);
    screen.look('끝');
    return { log: screen.log, read };
  });
  return read;
}

const CARD = plainHtml(readFileSync('templates/drawing/partials/workbench_as_card.html', 'utf8')).replace(/<(script|link)[^>]*>(<\/script>)?/g, '');

/** 템플릿 갈래가 모두 펼쳐진 AS 도면 카드. 보낼 도면은 넷이고 하나는 ERP 에서 그린 것이라 뺄 수 없다. */
export function asCard(orderId = '7/가'): string {
  const holder = document.createElement('div');
  holder.innerHTML = `${CARD}<button type="button" data-dw-as-start-open><i id="open-start"></i></button>`;
  need(holder, '#dw-as-card').setAttribute('data-order-id', orderId);
  need(holder, '[data-dw-as-act="transfer"]').setAttribute('data-count', '4');
  const list = need(holder, '[data-dw-as-send] ul');
  list.innerHTML = ['a', 'b/2', 'c'].map((id) => `<li><button type="button" data-dw-as-file-drop="${id}">빼기</button></li>`).join('') + '<li>ERP에서 그림</li>';
  const photo = need(holder, '[data-dw-as-media]');
  photo.setAttribute('data-dw-as-media', '2');
  photo.setAttribute('data-view-url', '/files/2');
  return holder.innerHTML;
}

/** 파일 칸에서 고른다. 브라우저처럼 칸의 값을 비우면 고른 것도 사라진다. */
export function choose(selector: string, files: File[]): void {
  const input = need<HTMLInputElement>(document, selector);
  let chosen: File[] = files;
  Object.defineProperty(input, 'files', { get: () => chosen, configurable: true });
  Object.defineProperty(input, 'value', { set: () => { chosen = []; }, get: () => chosen[0]?.name ?? '', configurable: true });
}
