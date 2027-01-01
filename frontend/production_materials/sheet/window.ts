/** 자재 입력 창. 열고, 도면을 한 장씩 옮겨 가며 고치고, 지금 도면만 저장한다. */
import { fill } from '../lib/dom';
import { T } from '../lib/words';
import { firstOf, paintCells } from './cells';
import { draw } from './draw';
import { Picker, closePicker } from './picker';
import { type Answer, fetchSheets, putSheet } from './requests';
import { editedSince, emptyState, fromSheet, isDirty, payload, sheetOf, signature, stateOf } from './state';
import type { OpenSheet, OrderSheets, Sheet, SheetState } from './types';

const TOAST_MS = 2600;
const BOUND = 'data-foms-mat-bound';

/** 화면을 갈아 끼운 뒤 옛 창이 남아 있을 수 있어 마지막 것을 쓴다. */
function lastModal(): HTMLElement | undefined {
  return Array.from(document.querySelectorAll<HTMLElement>('[data-foms-mat-modal]')).pop();
}

function thumbUrl(oid: string, sheet: Sheet): string {
  return '/erp/production/parts/thumb/' + encodeURIComponent(oid) + '?key=' + encodeURIComponent(sheet.key || '');
}

function factoriesOf(sheets: Sheet[]): string {
  return [...new Set(sheets.map((sheet) => T('{n}공장', { n: sheet.factory || 1 })))].join(' · ');
}

function savedText(data: Partial<OrderSheets>): string {
  const total = data.total || 0;
  const left = total - (data.done || 0);
  if (!left) return T('저장했어요. 목록의 자재 칸이 민트색으로 바뀌어요');
  return T('저장했어요. 아직 안 넣은 도면이 {left}장 남아서 목록에 "도면 {k}/{n} 넣음"으로 보여요', { left, k: total - left, n: total });
}

/** `keep` 은 서버 값으로 덮지 않을 도면. 저장하지 않은 것으로 남는다. */
function load(ctx: OpenSheet, data: Partial<OrderSheets>, keep?: Map<string, SheetState>): void {
  ctx.sheets = (data.sheets || []).map((sheet) => ({ ...sheet, thumb: thumbUrl(ctx.oid, sheet) }));
  ctx.st = ctx.sheets.map((sheet) => fromSheet(ctx, sheet));
  ctx.base = ctx.st.map((_, i) => signature(ctx, i));
  ctx.st = ctx.st.map((s, i) => keep?.get(ctx.sheets[i]?.ident ?? '') ?? s);
  ctx.cur = Math.min(ctx.cur, Math.max(0, ctx.sheets.length - 1));
  fill(ctx.root.querySelector('[data-mat-list]') as Element);
  (ctx.root.querySelector('[data-mat-count]') as HTMLElement).textContent = T('도면 {n}장 — 한 장씩 넣어 주세요', { n: ctx.sheets.length });
}

/** 답을 기다리는 동안 보일 빈 창. 앞 주문의 내용을 지우고, 쓰기 단추는 보기 전용 꼴(is-ro)로 감춘다. */
function showLoading(ctx: OpenSheet, head: string): void {
  const find = (name: string): HTMLElement => ctx.root.querySelector(`[data-mat-${name}]`) as HTMLElement;
  find('head').textContent = head;
  find('count').textContent = T('불러오는 중…');
  for (const name of ['list', 'cur', 'rows', 'extras', 'sum']) fill(find(name));
  find('toast').hidden = true;
  closePicker(ctx);
  ctx.root.classList.add('is-ro');
  ctx.root.hidden = false;
  find('close').focus();
}

export class SheetWindow {
  private ctx: OpenSheet | null = null;
  private toastTimer = 0;
  private readonly picker = new Picker();

  private toast(text: string): void {
    const box = this.ctx?.root.querySelector<HTMLElement>('[data-mat-toast]');
    if (!box) return;
    window.clearTimeout(this.toastTimer);
    box.textContent = text;
    box.hidden = false;
    this.toastTimer = window.setTimeout(() => {
      box.hidden = true;
    }, TOAST_MS);
  }

  private newSheet(root: HTMLElement, oid: string): OpenSheet {
    const ctx: OpenSheet = {
      root, oid, write: root.getAttribute('data-foms-mat-write') === '1',
      mats: [], sheets: [], st: [], base: [], cur: 0,
      toast: (text) => this.toast(text),
      redraw: () => draw(ctx),
    };
    return ctx;
  }

  /** 저장하지 않은 것이 있는지. 화면을 갈아 끼워 사라진 창은 세지 않는다. */
  hasUnsaved(): boolean {
    return this.ctx !== null && this.ctx.root.isConnected && isDirty(this.ctx);
  }

  private shut(ctx: OpenSheet): void {
    ctx.root.hidden = true;
    this.ctx = null;
  }

  async open(oid: string, head = '#' + oid, day: string | null = null): Promise<void> {
    const root = lastModal();
    if (!root) return;
    this.bind(root);
    const ctx = this.newSheet(root, oid);
    this.ctx = ctx;
    showLoading(ctx, head);
    const got = await fetchSheets(ctx);
    if (this.ctx !== ctx) return;
    if (!got.ok || !got.data.sheets?.length) {
      this.shut(ctx);
      window.alert(got.ok ? T('확정 도면이 아직 없어요') : got.error);
      return;
    }
    (root.querySelector('[data-mat-head]') as HTMLElement).textContent = head + ' · ' + factoriesOf(got.data.sheets);
    root.classList.toggle('is-ro', !ctx.write);
    ctx.cur = firstOf(got.data, day);
    load(ctx, got.data);
    draw(ctx);
  }

  /** 저장하지 않은 것이 있으면 묻는다. 넘어가면 이 도면을 저장된 내용으로 되돌린다. */
  private mayLeave(ctx: OpenSheet): boolean {
    if (!isDirty(ctx)) return true;
    if (!window.confirm(T('저장하지 않은 자재가 있어요. 저장하지 않고 넘어갈까요?'))) return false;
    ctx.st[ctx.cur] = { ...fromSheet(ctx, sheetOf(ctx)), back: true };
    return true;
  }

  private close(): void {
    if (this.ctx && this.mayLeave(this.ctx)) this.shut(this.ctx);
  }

  private show(ctx: OpenSheet, data: Partial<OrderSheets>, keep?: Map<string, SheetState>): void {
    load(ctx, data, keep);
    draw(ctx);
    paintCells(ctx.oid, data);
  }

  private async save(ctx: OpenSheet): Promise<void> {
    const button = ctx.root.querySelector('[data-mat-save]') as HTMLButtonElement;
    const { ident } = sheetOf(ctx);
    const at = ctx.cur;
    const sent = signature(ctx);
    button.disabled = true;
    const got = await putSheet(ctx.oid, ident, payload(ctx));
    button.disabled = false;
    if (this.ctx !== ctx) return;
    if (!got.ok) {
      await this.refused(ctx, got);
      return;
    }
    const keep = editedSince(ctx, at, sent);
    this.show(ctx, got.data, keep);
    // 기다리는 동안 더 고쳤으면 마저 저장한 뒤에 알린다.
    if (keep.has(ident) && sheetOf(ctx).ident === ident && isDirty(ctx)) {
      await this.save(ctx);
      return;
    }
    this.toast(savedText(got.data));
  }

  /** 그사이 도면이 바뀌었거나 없어졌으면 다시 불러온다. */
  private async refused(ctx: OpenSheet, got: Extract<Answer<OrderSheets>, { ok: false }>): Promise<void> {
    this.toast(got.error);
    if (got.status !== 409 && got.status !== 404) return;
    const again = await fetchSheets(ctx);
    if (again.ok && this.ctx === ctx) this.show(ctx, again.data);
  }

  private copyPrevious(ctx: OpenSheet): void {
    if (ctx.cur === 0) {
      this.toast(T('첫 도면이라 가져올 앞 도면이 없어요'));
      return;
    }
    ctx.st[ctx.cur] = JSON.parse(JSON.stringify(stateOf(ctx, ctx.cur - 1))) as SheetState;
    draw(ctx);
    this.toast(T('앞 도면과 똑같이 넣었어요. 다른 곳만 고치세요'));
  }

  private markNone(ctx: OpenSheet): void {
    ctx.st[ctx.cur] = emptyState(true);
    closePicker(ctx);
    draw(ctx);
    this.toast(T('이 도면은 자재 없음으로 셀게요. 목록에서는 "넣음"으로 쳐요'));
  }

  private goTo(ctx: OpenSheet, target: EventTarget | null): void {
    const card = (target as Element).closest('.dwg');
    if (!card) return;
    const to = Number(card.getAttribute('data-d'));
    if (to === ctx.cur || !this.mayLeave(ctx)) return;
    ctx.cur = to;
    closePicker(ctx);
    draw(ctx);
  }

  private onKey(ev: KeyboardEvent): void {
    if (ev.key === 'Escape') {
      ev.preventDefault();
      this.close();
      return;
    }
    const card = (ev.target as Element).closest<HTMLElement>('.dwg');
    if (!card || (ev.key !== 'Enter' && ev.key !== ' ')) return;
    ev.preventDefault();
    card.click();
  }

  private bind(root: HTMLElement): void {
    if (root.getAttribute(BOUND) === '1') return;
    root.setAttribute(BOUND, '1');
    const on = (selector: string, type: string, run: (ctx: OpenSheet, ev: Event) => void): void => {
      root.querySelector(selector)?.addEventListener(type, (ev) => {
        if (this.ctx?.sheets.length) run(this.ctx, ev);
      });
    };
    root.querySelector('[data-mat-close]')?.addEventListener('click', () => this.close());
    on('[data-mat-save]', 'click', (ctx) => {
      if (ctx.write) void this.save(ctx);
    });
    on('[data-mat-add]', 'click', (ctx) => this.picker.open(ctx));
    on('[data-mat-copy]', 'click', (ctx) => this.copyPrevious(ctx));
    on('[data-mat-none]', 'click', (ctx) => this.markNone(ctx));
    on('[data-pk-cancel]', 'click', closePicker);
    on('[data-pk-free]', 'input', (ctx) => this.picker.onTyped(ctx));
    on('[data-pk-ok]', 'click', (ctx) => void this.picker.confirm(ctx));
    on('[data-mat-list]', 'click', (ctx, ev) => this.goTo(ctx, ev.target));
    root.addEventListener('keydown', (ev) => this.onKey(ev));
    root.addEventListener('click', (ev) => {
      // 불러오는 중에는 두 번 누른 손이 바깥에 닿아도 닫지 않는다.
      if (ev.target === root && this.ctx?.sheets.length) this.close();
    });
  }
}
