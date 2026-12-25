/** 옵션 고르기 창을 열고, 고른 것을 품목에 옮긴다. 창은 주문 화면과 같은 것을 빌린다. */
import { ask } from '../../shell/hub';
import type { Chosen, OptionLine } from './option-rows';

type Payload = { kind: string; key?: string; name?: string; unit?: string; only?: string[] };
type Choice = { key: string; label: string; meta: string; payload: Payload };
type SingleGroup = { label: string; items: { value: string; text: string }[] };

export type CatalogGroup = { label: string; items?: { key: string; name: string; unit?: string; only?: string[] }[] };

export type SpecPicker = {
  openSingle(opts: { title: string; anchor: HTMLElement; current: string; groups: SingleGroup[]; onPick: (value: string) => void }): void;
  openMulti(opts: { title: string; groups: { label: string; items: Choice[] }[]; selectedKeys: string[];
    onConfirm: (payloads: (Payload | null)[] | null) => void }): void;
};

/** 창에 보일 것. `special` 은 옵션 대신 고르는 줄이고, `product` 는 그 제품에만 있는 옵션을 가리는 데 쓴다. */
export type Menu = {
  no: number; product: string; catalog?: CatalogGroup[];
  specialLabel: string; special: { kind: string; label: string; meta: string }[];
};

export function specPicker(): SpecPicker | null { return ask<SpecPicker>('ErpSpecPicker'); }

export function openOptions(picker: SpecPicker, item: Chosen, menu: Menu, done: () => void): void {
  picker.openMulti({
    title: '옵션 고르기 — 항목 ' + menu.no, groups: menuGroups(menu), selectedKeys: selectedKeys(item, menu),
    onConfirm: function (payloads) {
      take(item, (payloads || []).filter(function (p): p is Payload { return Boolean(p); }));
      done();
    },
  });
}

function menuGroups(menu: Menu): { label: string; items: Choice[] }[] {
  const groups = [{ label: menu.specialLabel, items: menu.special.map(function (s): Choice {
    return { key: 's:' + s.kind, label: s.label, meta: s.meta, payload: { kind: s.kind } };
  }) }];
  (menu.catalog || []).forEach(function (g) {
    const items = (g.items || []).filter(function (it) { return !(it.only || []).length || it.only!.indexOf(menu.product) !== -1; })
      .map(function (it): Choice {
        return { key: 'o:' + it.name, label: it.name, meta: '단위 ' + (it.unit || '개'),
          payload: { kind: 'opt', key: it.key, name: it.name, unit: it.unit, only: it.only } };
      });
    if (items.length) groups.push({ label: g.label, items });
  });
  groups.push({ label: '목록에 없는 것', items: [{ key: 'c:custom', label: '커스텀(직접 적기)', meta: '', payload: { kind: 'custom' } }] });
  return groups;
}

function selectedKeys(item: Chosen, menu: Menu): string[] {
  const selected = item.lines.map(function (l) { return 'o:' + l.name; });
  if (item.customs.length) selected.push('c:custom');
  if (menu.special.some(function (s) { return s.kind === item.state; })) selected.push('s:' + item.state);
  return selected;
}

/** 이미 있던 줄은 수와 위치를 그대로 잇는다. 옵션이나 커스텀을 하나라도 골랐으면 '옵션 없음'은 버린다. */
function take(item: Chosen, chosen: Payload[]): void {
  const opts = chosen.filter(function (p) { return p.kind === 'opt'; });
  const custom = chosen.some(function (p) { return p.kind === 'custom'; });
  if (opts.length || custom) {
    const before = item.lines;
    item.lines = opts.map(function (p): OptionLine {
      return before.find(function (l) { return l.name === p.name; })
        || { key: p.key || '', name: p.name || '', qty: '1', memo: '', unit: p.unit, only: p.only };
    });
    if (!custom) item.customs = [];
    else if (!item.customs.length) item.customs = [{ text: '' }];
    item.state = 'chosen';
    return;
  }
  item.lines = [];
  item.customs = [];
  item.state = chosen[0]?.kind || '';
}
