/**
 * 자재 목록을 불러오고 고친다.
 * 고칠 때마다 바로 저장하면서 보던 때의 `updated_at` 을 함께 보내고, 그사이 다른 사람이 고쳤으면 목록을 새로 불러온다.
 */
import { byId, safeJsonParse } from '../lib/dom';
import { call, toast, type Answer } from './api';
import { countText, filterBar, freeTable, messageRow, table } from './tables';
import type { Actions, AdminState, Changes, FreeName, Material } from './types';

const SAVED = '저장했어요 · 공장 태블릿에 바로 반영돼요';

interface MaterialList {
  materials: Material[];
}

export interface NewMaterial {
  name: string;
  category: string;
  unit: string;
  models: string[];
  pinned: boolean;
}

/** 서버가 주는 차례와 같다. 켜진 것이 앞이고 끈 것은 맨 아래다. */
function tidy(items: Material[]): Material[] {
  return items.slice().sort((a, b) => (b.active ? 1 : 0) - (a.active ? 1 : 0) || a.sort_order - b.sort_order || a.id - b.id);
}

/**
 * 자리를 바꿀 상대를 찾는다. 종류로 거른 표에서는 보이는 이웃과만 바꾼다. 숨은 줄과 바꾸면 눌러도 아무것도 안 움직인 것처럼 보인다.
 * 켜진 것과 끈 것은 서로 바꾸지 않는다.
 */
function neighbor(state: AdminState, idx: number, dir: number): number | null {
  const on = state.items[idx]?.active;
  for (let j = idx + dir; ; j += dir) {
    const other = state.items[j];
    if (!other || other.active !== on) return null;
    if (state.cat === 'ALL' || other.category === state.cat) return j;
  }
}

export class Desk implements Actions {
  readonly state: AdminState;
  private readonly base: string;
  private busy = false;

  constructor(root: HTMLElement) {
    this.base = root.getAttribute('data-fpm-api') || '/api/production/materials';
    this.state = {
      items: [],
      free: [],
      cat: 'ALL',
      canEdit: root.getAttribute('data-can-edit') === 'true',
      cats: safeJsonParse<string[]>(root.getAttribute('data-fpm-cats'), []) || [],
      units: safeJsonParse<string[]>(root.getAttribute('data-fpm-units'), []) || [],
      on: this,
    };
  }

  private draw(): void {
    byId('fpmAdmCount').textContent = countText(this.state);
    filterBar(byId('fpmCatFilter'), this.state);
    table(byId('fpmAdmBody'), this.state);
    freeTable(byId('fpmFreeBody'), this.state);
  }

  /** 자재 목록과 공장이 직접 적은 자재를 함께 새로 읽는다. */
  async load(first: boolean): Promise<void> {
    if (first) messageRow(byId('fpmAdmBody'), '불러오는 중이에요', 8);
    const [list, free] = await Promise.all([call<MaterialList>('GET', this.base), call<{ names: FreeName[] }>('GET', this.base + '/free-names')]);
    if (!list.ok) {
      if (first) messageRow(byId('fpmAdmBody'), '불러오지 못했어요. 화면을 새로 열어 주세요.', 8);
      toast(list.message);
      return;
    }
    this.state.items = list.data.materials || [];
    if (free.ok) this.state.free = free.data.names || [];
    this.draw();
  }

  private async failed(res: Answer<unknown>): Promise<void> {
    if (res.code === 'MATERIAL_CHANGED') {
      toast('다른 사람이 먼저 고쳤어요. 새로 불러올게요');
      await this.load(false);
      return;
    }
    toast(res.code === 'NAME_DUPLICATE' ? '같은 이름이 이미 있어요' : res.message);
    this.draw();
  }

  /** 한 번에 하나만 저장한다. 저장하는 동안 누른 것은 버리고 화면을 원래대로 그린다. */
  private async save<T>(method: string, path: string, body: unknown, saved: (data: Partial<T>) => void | Promise<void>): Promise<void> {
    if (this.busy) {
      this.draw();
      return;
    }
    this.busy = true;
    try {
      const res = await call<T>(method, this.base + path, body);
      if (res.ok) await saved(res.data);
      else await this.failed(res);
      this.busy = false;
    } catch {
      this.busy = false;
      this.draw();
    }
  }

  private show(items: Material[]): void {
    this.state.items = items;
    this.draw();
    toast(SAVED);
  }

  async patch(item: Material, fields: Changes): Promise<void> {
    await this.save<{ material: Material }>('PATCH', '/' + item.id, { updated_at: item.updated_at, ...fields }, ({ material }) =>
      this.show(tidy(this.state.items.map((p) => (p.id === item.id ? (material as Material) : p)))));
  }

  async move(idx: number, dir: number): Promise<void> {
    const j = neighbor(this.state, idx, dir);
    if (j === null) return;
    const ids = this.state.items.map((p) => p.id);
    [ids[idx], ids[j]] = [ids[j] as number, ids[idx] as number];
    await this.save<MaterialList>('POST', '/reorder', { ids }, ({ materials }) => this.show(materials || this.state.items));
  }

  pick(cat: string): void {
    this.state.cat = cat;
    this.draw();
  }

  async promote(entry: FreeName): Promise<void> {
    await this.save('POST', '/promote', { name: entry.name, unit: entry.unit, category: 'ETC', pinned: false }, async () => {
      await this.load(false);
      toast(SAVED);
    });
  }

  async add(entry: NewMaterial, clearForm: () => void): Promise<void> {
    await this.save<{ material: Material }>('POST', '', entry, ({ material }) => {
      this.state.items = tidy(this.state.items.concat([material as Material]));
      clearForm();
      this.show(this.state.items);
    });
  }
}
