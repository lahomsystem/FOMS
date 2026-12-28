/** 옵션 고르기 창을 열고, 고른 것을 품목에 옮긴다. 창은 다른 주문 화면과 같은 것을 빌려 쓴다. */
import { ask } from '../../shell/hub';
import { SPECIAL, catalogGroups, chosenOf, isSpecial, productIn } from './options-state';
import type { Chosen, OptionLine } from './options-state';

type Payload = { kind: 'none' | 'later' | 'custom' } | { kind: 'opt'; key: string; name: string };
interface Choice { key: string; label: string; meta: string; payload: Payload }
interface ChoiceGroup { label: string; items: Choice[] }

interface SpecPicker {
  openMulti(options: {
    title: string; groups: ChoiceGroup[]; selectedKeys: string[];
    onConfirm: (payloads: (Payload | null)[] | null) => void;
  }): void;
}

/** 그 제품에서 고를 수 있는 단가표 옵션. 고를 것이 하나도 없는 묶음은 뺀다. */
function catalogChoices(product: string): ChoiceGroup[] {
  return catalogGroups().map(({ label, items = [] }) => ({
    label,
    items: items.filter(({ only }) => !only?.length || only.includes(product)).map(({ key, name, unit }): Choice => (
      { key: `o:${name}`, label: name, meta: `단위 ${unit || '개'}`, payload: { kind: 'opt', key, name } }
    )),
  })).filter(({ items }) => items.length > 0);
}

function choices(product: string): ChoiceGroup[] {
  const special = (kind: 'none' | 'later'): Choice => ({ key: `s:${kind}`, label: SPECIAL[kind], meta: '', payload: { kind } });
  return [
    { label: '없거나 아직 모를 때', items: [special('none'), special('later')] },
    ...catalogChoices(product),
    { label: '목록에 없는 것', items: [{ key: 'c:custom', label: '커스텀(직접 적기)', meta: '', payload: { kind: 'custom' } }] },
  ];
}

function selectedKeys({ state, lines, customs }: Chosen): string[] {
  return [
    ...lines.map(({ name }) => `o:${name}`),
    ...(customs.length ? ['c:custom'] : []),
    ...(isSpecial(state) ? [`s:${state}`] : []),
  ];
}

/** 이미 있던 줄은 수와 위치를 그대로 잇는다. 옵션이나 커스텀을 하나라도 골랐으면 "옵션 없음"과 "상담 후 정함"은 버린다. */
function take(chosen: Chosen, picked: Payload[]): void {
  const options = picked.filter((payload) => payload.kind === 'opt');
  const custom = picked.some(({ kind }) => kind === 'custom');
  const before = chosen.lines;
  chosen.lines = options.map(({ key, name }): OptionLine => (
    before.find((line) => line.name === name) ?? { key, name, qty: '1', memo: '' }
  ));
  if (!custom) chosen.customs = [];
  else if (!chosen.customs.length) chosen.customs = [{ text: '' }];
  if (options.length || custom) chosen.state = 'chosen';
  else chosen.state = picked.map(({ kind }) => kind).find((kind) => kind === 'none' || kind === 'later') ?? null;
}

export function pickOptions(field: Element, done: () => void): void {
  const chosen = chosenOf(field);
  ask<SpecPicker>('ErpSpecPicker')?.openMulti({
    title: '옵션 고르기',
    groups: choices(productIn(field.closest('.pp-item'))),
    selectedKeys: selectedKeys(chosen),
    onConfirm: (payloads) => {
      take(chosen, (payloads ?? []).filter((payload) => payload !== null));
      done();
    },
  });
}
