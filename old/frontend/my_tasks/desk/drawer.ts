/** 서랍 하나의 상태: 여닫기 · 탭 바꾸기 · 다시 그리기. */
import { setHtml } from '../../shell/html';
import { currentBoard, refreshOnOpen } from '../lib/board';
import { deskHtml, type Tab, type View } from './frame';

/** 다시 그려도 초점이 남아야 하는 단추. */
const FOCUS_KEYS = ['data-mytask-desk', 'data-mytask-fold'];

export class Drawer {
  readonly element = document.createElement('div');
  private view: View = { isOpen: false, tab: 'todo', opened: new Set() };
  private drawn = '';
  private openedAt = '';

  constructor() {
    this.element.className = 'dwrd mytask-desk';
  }

  get isOpen(): boolean {
    return this.view.isOpen;
  }

  /** 목록이 그대로면 손대지 않는다. 고르던 날짜 칸과 보던 자리가 남는다. */
  draw(isFromTop = false): void {
    const next = deskHtml(this.view, currentBoard());
    if (next.text === this.drawn) return;
    this.drawn = next.text;
    const top = isFromTop ? 0 : this.element.querySelector('.dwrd-body')?.scrollTop ?? 0;
    const hadFocus = this.element.contains(document.activeElement);
    const focused = this.focusedSelector();
    setHtml(this.element, next);
    const list = this.element.querySelector<HTMLElement>('.dwrd-body');
    if (list) list.scrollTop = top;
    if (hadFocus) ((focused && this.element.querySelector<HTMLElement>(focused)) || list)?.focus({ preventScroll: true });
  }

  private focusedSelector(): string {
    const active = document.activeElement;
    if (!active || !this.element.contains(active)) return '';
    const key = FOCUS_KEYS.find((name) => active.hasAttribute(name));
    return key ? `[${key}="${active.getAttribute(key) ?? ''}"]` : '';
  }

  toggle(): void {
    if (this.view.isOpen) this.close();
    else this.open();
  }

  open(): void {
    this.view.isOpen = true;
    this.openedAt = window.location.pathname;
    this.draw();
    refreshOnOpen();
  }

  close(): void {
    if (!this.view.isOpen) return;
    this.view.isOpen = false;
    this.draw();
  }

  /** 처리한 줄이 없어져 초점을 잃었으면 목록에 둔다. */
  takeFocus(): void {
    if (this.view.isOpen && document.activeElement === document.body) {
      this.element.querySelector<HTMLElement>('.dwrd-body')?.focus({ preventScroll: true });
    }
  }

  /** ✕ 와 Esc 로 닫으면 초점을 손잡이로 돌려준다. */
  closeToHandle(): void {
    this.close();
    this.element.querySelector<HTMLElement>('[data-mytask-desk="handle"]')?.focus({ preventScroll: true });
  }

  /** 다른 화면으로 넘어갔으면 닫는다. 같은 화면을 새로 그린 것이면 그대로 둔다. */
  closeIfMoved(): void {
    if (window.location.pathname !== this.openedAt) this.close();
  }

  show(tab: Tab): void {
    if (this.view.tab === tab) return;
    this.view.tab = tab;
    this.draw(true);
  }

  toggleFold(name: string): void {
    if (this.view.opened.delete(name)) {
      this.draw();
      return;
    }
    this.view.opened.add(name);
    this.draw();
    // 아래쪽 줄을 펼치면 처리 단추가 화면 밖에 있을 수 있다.
    this.element.querySelector(`[data-mytask-key="${CSS.escape(name)}"]`)?.scrollIntoView({ block: 'nearest' });
  }
}
