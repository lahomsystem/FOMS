/** 보류 창의 틀. 제목 · 닫기 · 아래 단추 줄을 그리고, 키보드와 초점을 맡는다. 창은 한 번에 하나만 뜬다. */
import { html, NOTHING, setHtml, type Html } from '../../shell/html';
import { hideToast } from '../lib/toast';

export interface Content {
  title: string;
  /** 제목 아래의 작은 글. */
  about: string;
  body: Html;
  foot: Html;
  /** 아래 단추를 눌렀다. `name` 은 단추의 data-press 값이다. */
  onPress: (name: string) => void;
  /** 칸을 고치거나 골랐다. */
  onInput?: (target: Element) => void;
}

export interface Frame {
  readonly box: HTMLElement;
  show(content: Content): void;
  /** 창 안에 한 줄로 알린다. */
  tell(message: string): void;
  /** 보내는 동안 단추를 잠근다. 잠긴 동안에는 닫히지 않는다. */
  lock(isBusy: boolean): void;
  /** 일이 끝나 닫는다. `onClosed` 를 부르지 않는다. */
  finish(): void;
}

const CLOSE = html`<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M2 2l12 12M14 2L2 14"/></svg>`;
/** 뒤에 떠 있는 다른 창이 우리 창의 누름과 초점을 자기 일로 여기지 않게 막는다. */
const KEPT_INSIDE = ['focusin', 'pointerdown', 'mousedown', 'touchstart', 'change', 'keyup'];
const SWAPPED = 'foms:main-content-swapped';

let closeOpened: (() => void) | null = null;


/** 떠 있는 창을 닫는다. */
function closeFrame(): void {
  closeOpened?.();
}

export function openFrame(returnTo: () => HTMLElement | null, onClosed: () => void): Frame {
  closeFrame();
  hideToast();
  const box = document.createElement('div');
  box.className = 'hd-ov';
  let content: Content | null = null;
  let isBusy = false;

  const remove = (): void => {
    document.removeEventListener('keydown', onKey, true);
    document.removeEventListener(SWAPPED, close);
    box.remove();
    closeOpened = null;
  };
  const close = (): void => {
    remove();
    returnTo()?.focus({ preventScroll: true });
    onClosed();
  };
  const onKey = (event: KeyboardEvent): void => {
    if (event.key === 'Escape' && !event.isComposing) {
      event.preventDefault();
      if (!isBusy) close();
    } else if (event.key === 'Tab') keepTabInside(box, event);
    else if (box.contains(event.target as Node)) return;
    event.stopPropagation();
  };
  box.addEventListener('keydown', (event) => event.stopPropagation());
  for (const type of KEPT_INSIDE) box.addEventListener(type, (event) => event.stopPropagation());
  box.addEventListener('input', (event) => {
    event.stopPropagation();
    content?.onInput?.(event.target as Element);
  });
  box.addEventListener('click', (event) => {
    event.stopPropagation();
    if (isBusy) return;
    const target = event.target as Element;
    const name = target.closest<HTMLElement>('[data-press]')?.dataset.press;
    if (target === box || target.closest('.hd-x')) close();
    else if (name) content?.onPress(name);
  });
  document.addEventListener('keydown', onKey, true);
  document.addEventListener(SWAPPED, close);
  document.body.append(box);
  closeOpened = close;

  return {
    box,
    show(next) {
      content = next;
      isBusy = false;
      setHtml(box, draw(next));
      box.querySelector<HTMLElement>('.hd-dlg')?.focus({ preventScroll: true });
    },
    tell(message) {
      const line = box.querySelector<HTMLElement>('.hd-err');
      if (!line) return;
      line.textContent = message;
      line.hidden = false;
      line.scrollIntoView?.({ block: 'nearest' });
    },
    lock(busy) {
      isBusy = busy;
      box.querySelector('.hd-dlg')?.setAttribute('aria-busy', String(busy));
    },
    finish: remove,
  };
}

function draw({ title, about, body, foot }: Content): Html {
  return html`<div class="hd-dlg" tabindex="-1" role="dialog" aria-modal="true" aria-labelledby="hd-title">
    <div class="hd-dlg__h"><div><h2 id="hd-title">${title}</h2>${about ? html`<p>${about}</p>` : NOTHING}</div>
      <button type="button" class="hd-x" aria-label="닫기">${CLOSE}</button></div>
    <div class="hd-dlg__b">${body}<p class="hd-err" role="alert" hidden></p></div>
    <div class="hd-dlg__f">${foot}</div></div>`;
}

function keepTabInside(box: HTMLElement, event: KeyboardEvent): void {
  const stops = [...box.querySelectorAll<HTMLElement>('button:not(:disabled), input, select')].filter((stop) => stop.offsetParent);
  const at = stops.indexOf(document.activeElement as HTMLElement);
  const isLeaving = event.shiftKey ? at <= 0 : at === stops.length - 1 || at < 0 && !box.contains(document.activeElement);
  if (!isLeaving) return;
  event.preventDefault();
  stops[event.shiftKey ? stops.length - 1 : 0]?.focus();
}
