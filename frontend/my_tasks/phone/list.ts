/** 창 안의 목록. 다시 그려도 보던 자리와 자판 초점을 지킨다. */
import { html, NOTHING, setHtml, type Html } from '../../shell/html';
import { currentBoard } from '../lib/board';
import { openRow } from '../lib/open-row';
import { staleLine } from '../lib/parts';
import type { Tab } from './history';
import { scheduleList } from './schedule';
import { todoList } from './todo';
import { uiZoom } from './zoom';

/** 단계 이름을 적은 머리 줄. 목록 위에 붙어 있어 그 밑에 들어간 줄은 가려진다. */
const HEAD = '.mytask-cols-head';
const FOCUSABLE = 'button, a[href], input';

function content(tab: Tab, opened: ReadonlySet<string>): Html {
  const { status, data } = currentBoard();
  const retry = html`<button type="button" class="foms-drawing-action-bar__btn" data-mytask-retry>다시 불러오기</button>`;
  if (data) return html`${status === 'failed' ? staleLine(retry) : NOTHING}${tab === 'todo' ? todoList(data, opened) : scheduleList(data, opened)}`;
  if (status === 'loading') return html`<div class="foms-tower__empty">불러오는 중입니다.</div>`;
  return html`<div class="foms-tower__empty">
    <p>목록을 불러오지 못했습니다.</p>
    ${retry}
  </div>`;
}

export class List {
  private drawn = '';
  /** 도면이 다 떠서 줄 높이가 정해지면 한 번 더 할 자리 맞춤. */
  private later: (() => void) | null = null;

  constructor(private readonly box: HTMLElement) {
    box.addEventListener('load', () => {
      this.later?.();
      this.later = null;
    }, true);
    // 손으로 움직이기 시작했으면 그 자리를 따른다.
    ['touchmove', 'wheel', 'keydown'].forEach((name) => {
      box.addEventListener(name, () => { this.later = null; }, { passive: true });
    });
  }

  get top(): number {
    return this.box.scrollTop;
  }

  private settle(move: () => void): void {
    move();
    const isWaiting = [...this.box.querySelectorAll('img')].some((image) => !image.complete);
    this.later = isWaiting ? move : null;
  }

  goTo(top: number): void {
    this.settle(() => { this.box.scrollTop = top; });
  }

  private rowOf(key: string): HTMLElement | null {
    return key ? this.box.querySelector<HTMLElement>(`[data-mytask-key="${CSS.escape(key)}"]`) : null;
  }

  /** 펼친 줄의 도면과 단추가 한 화면에 다 들어오게 맞춘다. */
  showRow(key: string): void {
    this.settle(() => {
      const found = this.rowOf(key);
      if (!found) return;
      const row = found.getBoundingClientRect();
      const { top: boxTop, bottom } = this.box.getBoundingClientRect();
      const top = boxTop + (found.parentElement?.querySelector(HEAD)?.getBoundingClientRect().height ?? 0);
      if (row.top >= top && (openRow() !== key || row.bottom <= bottom - 6)) return;
      this.box.scrollTop += (row.top - top - 8) / uiZoom();
    });
  }

  draw(tab: Tab, opened: ReadonlySet<string>): void {
    const next = content(tab, opened);
    if (next.text === this.drawn) return;
    const { top } = this;
    const backToFocus = this.keepFocus();
    this.drawn = next.text;
    setHtml(this.box, next);
    backToFocus();
    this.goTo(top);
  }

  /** 초점이 있던 자리를 적어 두었다가, 다시 그린 뒤 같은 줄의 같은 칸으로 돌려놓는다. 그 줄이 없어졌으면 목록에 둔다. */
  private keepFocus(): () => void {
    const active = document.activeElement;
    if (!(active instanceof HTMLElement) || active === this.box || !this.box.contains(active)) return () => undefined;
    const placeOf = (key: string) => [...(this.rowOf(key) ?? this.box).querySelectorAll<HTMLElement>(FOCUSABLE)];
    const key = active.closest<HTMLElement>('[data-mytask-key]')?.dataset.mytaskKey ?? '';
    const index = placeOf(key).indexOf(active);
    return () => {
      const isGone = key !== '' && !this.rowOf(key);
      const target = isGone ? this.box : placeOf(key)[index] ?? placeOf(key)[0] ?? this.box;
      target.focus({ preventScroll: true });
    };
  }
}
