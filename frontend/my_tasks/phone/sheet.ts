/** 단추를 누르면 아래에서 올라오는 창: 틀 · 탭 · 여닫기. */
import { html, setHtml } from '../../shell/html';
import { currentBoard, refreshBoard, refreshOnOpen, watchBoard } from '../lib/board';
import { HOLD_SAVED } from '../lib/live';
import { closeRow, openRow, toggleRow } from '../lib/open-row';
import { isCovered } from '../lib/overlays';
import type { Tab, View } from './history';
import { List } from './list';
import { closeByPull } from './pull';

/** 뒤 화면을 멈추고, 창을 보는 동안 새 배포로 화면이 새로 열리지 않게 하는 이름. */
const OPEN_CLASS = 'mytask-sheet-open';
/** 창 위에 뜨는 것. 뒤 화면과 함께 막으면 누를 수 없다. */
const ABOVE = '#global-image-viewer, .foms-lightbox, .modal, .offcanvas, .toast-container, .mytask-toast,'
  + ' .foms-notice-popup, .foms-notice-gallery, .foms-drawing-alert, .foms-drawing-notices, .foms-reason-modal, .hd-toast';
const NOT_SEEN = 'script, style, link, template';

const FRAME = html`<button type="button" class="foms-tower__sheet-backdrop" data-mytask-close aria-label="닫기"></button>
  <section class="foms-tower__sheet-panel" role="dialog" aria-modal="true" aria-label="내 할 일" tabindex="-1">
    <div class="foms-tower__sheet-head">
      <span class="foms-tower__sheet-handle"></span>
      <div class="foms-tower__sheet-bar">
        <span class="foms-tower__sheet-icon" aria-hidden="true"></span>
        <div class="foms-tower__sheet-titlebox"><h2 class="foms-tower__sheet-title">내 할 일</h2></div>
        <button type="button" class="foms-tower__sheet-icon" data-mytask-close aria-label="닫기">
          <i class="fas fa-times" aria-hidden="true"></i>
        </button>
      </div>
      <div class="foms-tower__daytabs mytask-tabs" role="tablist">
        <button type="button" role="tab" id="mytask-tab-todo" class="foms-tower__daytab" data-mytask-tab="todo" aria-controls="mytask-list">할 일 <span class="foms-tower__daytab-n" data-mytask-count="todo" hidden></span></button>
        <button type="button" role="tab" id="mytask-tab-schedule" class="foms-tower__daytab" data-mytask-tab="schedule" aria-controls="mytask-list">내 일정 <span class="foms-tower__daytab-n is-late" data-mytask-count="risky" hidden></span></button>
      </div>
    </div>
    <div class="foms-tower__sheet-body mytask-list" id="mytask-list" role="tabpanel" tabindex="-1"></div>
  </section>`;

/** `node` 에서 막을 것. 위에 뜨는 것이나 우리 창이 들어 있으면 통째로 막지 않고 그 안에서 나머지만 고른다. */
function toStop(node: Element, ours: Element): Element[] {
  if (node === ours || node.matches(`${ABOVE}, ${NOT_SEEN}`) || node.hasAttribute('inert')) return [];
  const isMixed = node.contains(ours) || node.querySelector(ABOVE) !== null;
  return isMixed ? [...node.children].flatMap((child) => toStop(child, ours)) : [node];
}

export class Sheet {
  private element: HTMLElement | null = null;
  private list: List | null = null;
  private tab: Tab = 'todo';
  /** 접어 두는 줄 가운데 펼친 것. */
  private readonly opened = new Set<string>();
  /** 다시 연 창에서 목록을 받으면 돌아갈 스크롤 자리. */
  private wantedTop = 0;
  private stopped: Element[] = [];

  /** @param onClose 창 안의 닫기 · 바깥 누름 · 쓸어내리기 · Esc. @param onChange 보고 있는 것이 달라졌거나 다른 화면으로 떠난다. */
  constructor(private readonly root: HTMLElement, private readonly onClose: () => void, private readonly onChange: () => void) {
    watchBoard(() => this.draw());
    // 위에 뜬 창이 먼저 닫히고 나면 덮인 것이 없어 보인다. 그래서 그 창보다 먼저 받는다.
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && this.element && !isCovered()) this.onClose();
    }, true);
    ['hidden.bs.modal', HOLD_SAVED].forEach((name) => document.addEventListener(name, () => {
      if (this.element && document.activeElement === document.body) this.focus();
    }));
  }

  get isOpen(): boolean {
    return this.element !== null;
  }

  get view(): View {
    return { tab: this.tab, row: openRow(), top: this.list?.top ?? 0 };
  }

  open({ tab, row, top }: View): void {
    if (this.element) return;
    const element = document.createElement('div');
    element.className = 'foms-tower__sheet mytask-sheet';
    setHtml(element, FRAME);
    this.tab = tab;
    this.wantedTop = top;
    this.opened.clear();
    closeRow();
    if (row) toggleRow(row);
    this.root.append(element);
    this.element = element;
    const box = element.querySelector<HTMLElement>('#mytask-list') ?? element;
    this.list = new List(box);
    closeByPull(element.querySelector<HTMLElement>('.foms-tower__sheet-panel') ?? element, box, () => this.onClose());
    element.addEventListener('click', (event) => this.press(event));
    document.documentElement.classList.add(OPEN_CLASS);
    this.stopBehind();
    this.draw();
    this.focus();
    refreshOnOpen();
  }

  close(): void {
    this.element?.remove();
    this.element = null;
    this.list = null;
    closeRow();
    document.documentElement.classList.remove(OPEN_CLASS);
    this.stopped.forEach((node) => node.removeAttribute('inert'));
    this.stopped = [];
  }

  private focus(): void {
    this.element?.querySelector<HTMLElement>('.foms-tower__sheet-panel')?.focus({ preventScroll: true });
  }

  /** 자판으로 뒤 화면에 넘어가지 않게 막는다. */
  private stopBehind(): void {
    this.stopped = [...document.body.children].flatMap((node) => toStop(node, this.root));
    this.stopped.forEach((node) => node.setAttribute('inert', ''));
  }

  private draw(): void {
    if (!this.element || !this.list) return;
    const { counts, data } = currentBoard();
    this.element.querySelectorAll<HTMLElement>('[role="tab"]').forEach((button) => {
      const isActive = button.dataset.mytaskTab === this.tab;
      button.classList.toggle('is-active', isActive);
      button.setAttribute('aria-selected', String(isActive));
    });
    this.element.querySelector('#mytask-list')?.setAttribute('aria-labelledby', `mytask-tab-${this.tab}`);
    this.showNumber('todo', counts?.todo);
    this.showNumber('risky', counts?.risky || undefined);
    this.list.draw(this.tab, this.opened);
    if (data && this.wantedTop) {
      this.list.goTo(this.wantedTop);
      this.wantedTop = 0;
    }
  }

  private showNumber(name: string, count?: number): void {
    const number = this.element?.querySelector<HTMLElement>(`[data-mytask-count="${name}"]`);
    if (!number) return;
    number.hidden = count === undefined;
    number.textContent = String(count ?? '');
  }

  private press(event: MouseEvent): void {
    const target = event.target instanceof Element ? event.target.closest<HTMLElement>('button, a[href]') : null;
    if (!target) return;
    const { dataset } = target;
    if (dataset.mytaskClose !== undefined) this.onClose();
    else if (dataset.mytaskTab) this.turnTo(dataset.mytaskTab === 'schedule' ? 'schedule' : 'todo');
    else if (dataset.mytaskToggle !== undefined) this.toggle(target.closest<HTMLElement>('[data-mytask-key]')?.dataset.mytaskKey ?? '');
    else if (dataset.mytaskFold) {
      if (!this.opened.delete(dataset.mytaskFold)) this.opened.add(dataset.mytaskFold);
      this.draw();
    } else if (dataset.mytaskRetry !== undefined) void refreshBoard();
    else if (target.matches('a[href]')) this.onChange();
  }

  private turnTo(tab: Tab): void {
    this.tab = tab;
    closeRow();
    this.draw();
    this.list?.goTo(0);
    this.onChange();
  }

  private toggle(key: string): void {
    toggleRow(key);
    this.draw();
    this.list?.showRow(key);
    this.onChange();
  }
}
