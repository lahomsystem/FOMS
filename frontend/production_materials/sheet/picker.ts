/**
 * "+ 자재 추가" 고르기 칸. 본사 목록 가운데 아직 안 넣은 자재를 종류별로 보이고, 목록에 없으면 직접 적게 한다.
 * 여기서는 줄만 넣는다. 저장은 창 아래 [저장] 이 한다.
 */
import { html, setHtml } from '../../shell/html';
import { fill } from '../lib/dom';
import { T } from '../lib/words';
import { CATEGORIES, categoryColor, categoryWord } from './categories';
import { addToList } from './requests';
import { amountOf, materialOf, sheetOf, stateOf } from './state';
import type { Material, OpenSheet } from './types';

const UNITS = ['장', 'm', '개', '롤', '통'];

const find = <T extends HTMLElement>(ctx: OpenSheet, selector: string): T => ctx.root.querySelector(selector) as T;
const freeInput = (ctx: OpenSheet): HTMLInputElement => find(ctx, '[data-pk-free]');
const toListBox = (ctx: OpenSheet): HTMLInputElement => find(ctx, '[data-pk-tolist]');

function chip(on: boolean, run: () => void): HTMLButtonElement {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'chip' + (on ? ' on' : '');
  b.addEventListener('click', run);
  return b;
}

export function closePicker(ctx: OpenSheet): void {
  find(ctx, '[data-mat-picker]').classList.remove('on');
}

export class Picker {
  private pid: number | null = null;
  private unit = '장';
  /** 본사 목록에 넣는 중인 창. 화면을 갈아 끼우면 창이 새로 생겨, 앞 화면의 답을 기다리지 않고 바로 넣을 수 있다. */
  private busyRoot: HTMLElement | null = null;

  open(ctx: OpenSheet): void {
    this.pid = null;
    this.unit = '장';
    freeInput(ctx).value = '';
    toListBox(ctx).checked = false;
    this.draw(ctx);
    find(ctx, '[data-mat-picker]').classList.add('on');
  }

  private pick(ctx: OpenSheet, p: Material): void {
    this.pid = p.id;
    freeInput(ctx).value = '';
    this.draw(ctx);
  }

  private group(ctx: OpenSheet, category: string, list: Material[]): HTMLElement {
    const g = document.createElement('div');
    g.className = 'pkgrp';
    setHtml(g, html`<div class="pkcat"><span class="pill ${categoryColor(category)}">${categoryWord(category)}</span></div><div class="chips"></div>`);
    for (const p of list) {
      const b = chip(this.pid === p.id, () => this.pick(ctx, p));
      setHtml(b, html`${p.name} <span class="cu">${p.unit}</span>`);
      g.lastElementChild?.appendChild(b);
    }
    return g;
  }

  private drawNames(ctx: OpenSheet): void {
    const box = find(ctx, '[data-pk-names]');
    const { added } = stateOf(ctx);
    const available = ctx.mats.filter((p) => p.active && !p.pinned && !added.includes(p.id));
    fill(box);
    for (const c of CATEGORIES) {
      const list = available.filter((p) => (CATEGORIES.includes(p.category) ? p.category : 'ETC') === c);
      if (list.length) box.appendChild(this.group(ctx, c, list));
    }
    if (!available.length) setHtml(box, html`<div class="lbl">${T('본사 목록의 자재를 이미 다 넣었어요')}</div>`);
  }

  private drawUnits(ctx: OpenSheet): void {
    const chips = UNITS.map((unit) => {
      const b = chip(this.unit === unit, () => {
        this.unit = unit;
        this.draw(ctx);
      });
      b.textContent = unit;
      return b;
    });
    fill(find(ctx, '[data-pk-units]'), chips);
    find(ctx, '[data-pk-unitrow]').hidden = !freeInput(ctx).value.trim();
  }

  private draw(ctx: OpenSheet): void {
    this.drawNames(ctx);
    this.drawUnits(ctx);
  }

  /** 직접 적기 시작하면 고른 자재를 푼다. */
  onTyped(ctx: OpenSheet): void {
    this.pid = null;
    this.draw(ctx);
  }

  /** 본사 목록에 넣지 못하면 줄도 넣지 않는다. */
  private async addListed(ctx: OpenSheet, name: string): Promise<boolean> {
    const { ident } = sheetOf(ctx);
    this.busyRoot = ctx.root;
    const added = await addToList(name, this.unit);
    if (this.busyRoot === ctx.root) this.busyRoot = null;
    if (typeof added === 'string') {
      ctx.toast(added);
      return false;
    }
    // 기다리는 사이 저장이 끝나면 도면의 상태가 새것으로 바뀐다.
    const at = ctx.sheets.findIndex((sheet) => sheet.ident === ident);
    if (at < 0) return false;
    const s = stateOf(ctx, at);
    if (!materialOf(ctx, added.id)) ctx.mats.push(added);
    if (!s.added.includes(added.id)) s.added.push(added.id);
    amountOf(ctx, added, at).n = 1;
    ctx.toast(T('{name} 를 자재 목록에도 넣었어요', { name }));
    s.none = false;
    return true;
  }

  private addRow(ctx: OpenSheet, name: string): boolean {
    const s = stateOf(ctx);
    if (name) {
      s.free.push({ name, unit: this.unit, model: '', n: 1 });
      ctx.toast(T('{name} 줄을 넣었어요 · 본사에 "직접 적은 자재"로 알려져요', { name }));
    } else if (this.pid !== null) {
      s.added.push(this.pid);
      const picked = materialOf(ctx, this.pid);
      // 고른 뒤에 목록을 다시 받아 그 자재가 없어졌다. 알리지 않고 고르기 칸을 그대로 둔다.
      if (!picked) return false;
      amountOf(ctx, picked).n = 1;
      ctx.toast(T('{name} 줄을 넣었어요', { name: picked.name }));
    } else {
      ctx.toast(T('자재를 고르거나 이름을 적어 주세요'));
      return false;
    }
    s.none = false;
    return true;
  }

  async confirm(ctx: OpenSheet): Promise<void> {
    if (this.busyRoot === ctx.root) return;
    const name = freeInput(ctx).value.trim().slice(0, 40);
    const done = name && toListBox(ctx).checked ? await this.addListed(ctx, name) : this.addRow(ctx, name);
    if (!done) return;
    closePicker(ctx);
    ctx.redraw();
  }
}
