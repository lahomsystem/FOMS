/** 저장된 담당자 이름을 고르는 목록. 고치는 칸 바로 아래나 위에 띄운다. */

import { listen } from '../../shell/listen';
import { pageZoom } from '../../shell/zoom';

type Picker = {
  names: string[];
  anchor: HTMLElement;
  /** 고치는 칸. 목록 너비를 맞추고, 그 바깥을 누르면 `onDismiss` 를 부른다. */
  editor: HTMLElement;
  onSelect: (name: string) => void;
  onDismiss: () => void;
};

const EDGE = 8;
const GAP = 2;
const NARROWEST = 180;
const TALLEST = 240;
const SMALLEST_SCREEN = 320;

let opened: { close: () => void; onDismiss: () => void } | null = null;

function place(menu: HTMLElement, anchor: HTMLElement, editor: HTMLElement): void {
  const zoom = pageZoom();
  const px = (size: number): string => `${String(size / zoom)}px`;
  const roundPx = (size: number): string => `${String(Math.round(size / zoom))}px`;
  const anchorRect = anchor.getBoundingClientRect();
  const editorRect = editor.getBoundingClientRect();
  const screenWidth = Math.max(window.innerWidth, SMALLEST_SCREEN);
  const screenHeight = Math.max(window.innerHeight, SMALLEST_SCREEN);
  const widest = Math.max(NARROWEST, screenWidth - EDGE * 2);

  Object.assign(menu.style, {
    top: '', bottom: '', width: px(Math.min(Math.max(Math.round(editorRect.width), NARROWEST), widest)), maxWidth: px(widest)
  });
  const { width, height } = menu.getBoundingClientRect();
  menu.style.left = roundPx(Math.max(EDGE, Math.min(editorRect.left, screenWidth - width - EDGE)));

  const tall = Math.min(height, TALLEST);
  const openUpward = screenHeight - anchorRect.bottom - EDGE < tall && anchorRect.top > tall;
  if (openUpward) menu.style.bottom = roundPx(screenHeight - anchorRect.top + GAP);
  else menu.style.top = roundPx(anchorRect.bottom + GAP);
}

export function closeManagerPicker(): void {
  opened?.close();
}

/** 이름을 고르지 않고 목록을 닫는다. 목록이 열려 있었으면 `onDismiss` 를 부른다. */
export function dismissManagerPicker(): void {
  const dismissed = opened;
  closeManagerPicker();
  dismissed?.onDismiss();
}

function nameLink(name: string, onSelect: (name: string) => void): HTMLElement {
  const link = document.createElement('a');
  link.className = 'dropdown-item meas-manager-menu__item';
  link.href = '#';
  link.textContent = name;
  link.addEventListener('click', (event) => {
    event.preventDefault();
    event.stopPropagation();
    closeManagerPicker();
    onSelect(name);
  });
  return link;
}

export function openManagerPicker({ names, anchor, editor, onSelect, onDismiss }: Picker): void {
  closeManagerPicker();
  const menu = document.createElement('div');
  menu.id = 'measurement-manager-dropdown';
  menu.className = 'dropdown-menu show meas-manager-menu';
  menu.append(...names.map((name) => nameLink(name, onSelect)));
  document.body.append(menu);

  const closing = new AbortController();
  const close = (): void => {
    opened = null;
    closing.abort();
    menu.remove();
  };
  opened = { close, onDismiss };

  const placeAgain = (): void => { place(menu, anchor, editor); };
  placeAgain();
  // 목록을 연 그 누름이 곧바로 목록을 닫지 않게 다음 그림부터 듣는다.
  window.requestAnimationFrame(() => {
    if (closing.signal.aborted) return;
    listen(closing.signal, window, 'resize', placeAgain);
    listen(closing.signal, window, 'scroll', placeAgain, { capture: true, passive: true });
    listen(closing.signal, document, 'pointerdown', (event) => {
      const target = event.target as Node;
      if (menu.contains(target) || anchor.contains(target)) return;
      if (editor.contains(target)) closeManagerPicker();
      else dismissManagerPicker();
    }, { capture: true });
  });
}
