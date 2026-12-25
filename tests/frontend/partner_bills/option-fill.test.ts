/** 옵션 채우기. 단가표 제품과 옵션을 골라 저장하고 목록으로 돌아간다. */

import { expect, it, onTestFinished } from 'vitest';
import type { SpecPicker } from '../../../frontend/partner_bills/lib/option-pick';
import template from '../../../templates/partner_bills/option_fill.html?raw';
import { need, press, textOf, textsOf } from '../support/screen';
import { json } from '../support/server';
import type { Server } from '../support/server';
import { API, mount, open, pressNamed, type, watchLeaving } from './bills-screen';

const URL = `${API}/orders/101/options`;
const STATUS = '[data-pof-status]';
const order = {
  customer_name: '시험손님가', stage: '도면', confirmed: false, tree: [], products: [{ label: '붙박이장', items: ['슬라이딩', '여닫이'] }],
  items: [{ uid: 'u1', no: 1, title: '옛 이름', base: '' }, { uid: 'u2', no: 2, title: '이미 고른 것', base: '여닫이', filled: true }],
  catalog: [{ label: '도어', items: [{ key: 'r8', name: '거울', unit: '짝', only: ['슬라이딩'] }, { key: 'r9', name: '손잡이' }] }],
};

type Multi = Parameters<SpecPicker['openMulti']>[0];

/** 고르기 창 흉내. 제품은 `base`, 옵션은 이름이 `names` 에 든 것을 고른다. */
function choose(base: string, names: string[]): Multi[] {
  const opened: Multi[] = [];
  const picker: SpecPicker = {
    openSingle: (opts) => opts.onPick(base),
    openMulti: (opts) => {
      opened.push(opts);
      opts.onConfirm(opts.groups.flatMap((g) => g.items).filter((it) => names.includes(it.label)).map((it) => it.payload));
    },
  };
  Reflect.set(window, 'ErpSpecPicker', picker);
  onTestFinished(() => { Reflect.deleteProperty(window, 'ErpSpecPicker'); });
  return opened;
}

async function openFill(values: object = {}, prepare: (server: Server) => void = () => undefined) {
  const root = mount(template, '[data-pof-root]', { 'data-api': API, 'data-order': '101', 'data-list': '/list' });
  const server = await open(() => import('../../../frontend/partner_bills/option-fill/main'), (s) => {
    s.on(`GET ${URL}`, () => json({ success: true, data: { ...order, ...values } }));
    prepare(s);
  });
  return { root, server };
}

it('이미 옵션이 있는 품목은 그대로 두고 빈 품목만 고르게 한다', async () => {
  const { root } = await openFill();

  expect(textsOf(root, '.pp-opt-item__head')).toEqual(['항목 1 · 옛 이름', '항목 2 · 이미 고른 것']);
  expect(root.querySelectorAll('.foms-pof__base')).toHaveLength(1);
  expect(need(root, '[data-pof-save]').hidden).toBe(false);
});

it('덜 고르고 저장하면 보내지 않고 무엇이 비었는지 알린다', async () => {
  choose('슬라이딩', []);
  const { root, server } = await openFill();

  await press(root, '[data-pof-save]');
  expect(textOf(root, STATUS)).toBe('항목 1: 단가표 제품을 골라 주세요.');
  await press(root, '.foms-pof__base');
  await press(root, '[data-pof-save]');

  expect(textOf(root, STATUS)).toBe('항목 1 옵션을 골라 주세요. 없으면 "옵션 없음"을 고르면 됩니다.');
  expect(server.requests).toHaveLength(1);
});

it('고른 제품과 옵션을 빈 품목 것만 보내고 목록으로 간다', async () => {
  const went = watchLeaving();
  choose('슬라이딩', ['거울']);
  const { root, server } = await openFill({}, (s) => s.on(`POST ${URL}`, () => json({ success: true, data: {} })));

  await press(root, '.foms-pof__base');
  await pressNamed(root, '+ 옵션 고르기');
  await pressNamed(root, '거울 수 늘리기');
  await press(root, '[data-pof-save]');

  expect(server.sentTo(`POST ${URL}`).map((sent) => sent.body)).toEqual([{ items: { u1: {
    base: '슬라이딩', state: 'chosen', lines: [{ key: 'r8', name: '거울', qty: '2', memo: '' }], customs: [] } } }]);
  expect(went).toEqual(['/list']);
});

it('다른 제품에만 있는 옵션과, 확정한 주문의 상담 후 정함은 고를 수 없다', async () => {
  const opened = choose('여닫이', ['옵션 없음']);
  const { root } = await openFill({ confirmed: true });

  await press(root, '.foms-pof__base');
  await pressNamed(root, '+ 옵션 고르기');

  expect(opened[0]!.groups.flatMap((g) => g.items.map((it) => it.label))).toEqual(['옵션 없음', '손잡이', '커스텀(직접 적기)']);
  expect(textOf(root, '.pp-optline--special')).toBe('옵션 없음');
});

it('커스텀을 고르고 비워 두면 적어 달라고 알린다', async () => {
  choose('슬라이딩', ['커스텀(직접 적기)']);
  const { root } = await openFill();

  await press(root, '.foms-pof__base');
  await pressNamed(root, '+ 옵션 고르기');
  await press(root, '[data-pof-save]');

  expect(textOf(root, STATUS)).toBe('항목 1 커스텀 내용을 적어 주세요.');
});

it('수는 하나 아래로 줄지 않고, 다 지우면 다시 골라 달라고 한다', async () => {
  choose('슬라이딩', ['거울']);
  const { root } = await openFill();
  await press(root, '.foms-pof__base');
  await pressNamed(root, '+ 옵션 고르기');

  await pressNamed(root, '거울 수 늘리기');
  await pressNamed(root, '거울 수 늘리기');
  await pressNamed(root, '거울 수 줄이기');
  expect(textOf(root, '.pp-optline__qty b')).toBe('2');
  await pressNamed(root, '거울 수 줄이기');
  await pressNamed(root, '거울 수 줄이기');
  expect(textOf(root, '.pp-optline__qty b')).toBe('1');

  await pressNamed(root, '거울 지우기');
  await press(root, '[data-pof-save]');
  expect(textOf(root, STATUS)).toBe('항목 1 옵션을 골라 주세요. 없으면 "옵션 없음"을 고르면 됩니다.');
});

it('옵션을 더 골라도 이미 적은 수와 위치, 커스텀 글은 남는다', async () => {
  const names = ['거울', '커스텀(직접 적기)'];
  choose('슬라이딩', names);
  const { root, server } = await openFill({}, (s) => s.on(`POST ${URL}`, () => json({ success: false, error: '막힘' })));
  await press(root, '.foms-pof__base');
  await pressNamed(root, '+ 옵션 고르기');
  await pressNamed(root, '거울 수 늘리기');
  await type(need<HTMLInputElement>(root, '.pp-optline__memo'), '왼쪽');
  await type(need<HTMLInputElement>(root, '.pp-optline--custom input'), ' 선반 하나 ');

  names.push('손잡이');
  await press(root, '.pp-optmore');
  expect(need<HTMLInputElement>(root, '.pp-optline--custom input').value).toBe(' 선반 하나 ');
  await press(root, '[data-pof-save]');

  expect(server.sentTo(`POST ${URL}`).map((sent) => sent.body)).toEqual([{ items: { u1: { base: '슬라이딩', state: 'chosen',
    lines: [{ key: 'r8', name: '거울', qty: '2', memo: '왼쪽' }, { key: 'r9', name: '손잡이', qty: '1', memo: '' }], customs: [{ text: '선반 하나' }] } } }]);
});

it('제품을 바꾸면 새 제품에 없는 옵션만 빠진다', async () => {
  choose('슬라이딩', ['거울', '손잡이']);
  const { root } = await openFill();
  await press(root, '.foms-pof__base');
  await pressNamed(root, '+ 옵션 고르기');
  expect(textsOf(root, '.pp-optline__name')).toEqual(['거울', '손잡이']);

  choose('여닫이', []);
  await press(root, '.foms-pof__base');

  expect(textsOf(root, '.pp-optline__name')).toEqual(['손잡이']);
});

it('분류가 있으면 세 단 고르기 창으로 제품을 고른다', async () => {
  choose('슬라이딩', []);
  Reflect.set(window, 'PartnerProductPicker', { open: (opts: { onPick: (value: string) => void }) => opts.onPick('여닫이') });
  onTestFinished(() => { Reflect.deleteProperty(window, 'PartnerProductPicker'); });
  const { root } = await openFill({ tree: [{ label: '붙박이장' }] });

  await press(root, '.foms-pof__base');

  expect(textOf(root, '.foms-pof__base')).toContain('여닫이');
});

it('분류가 없으면 단가표의 묶음대로 제품을 보인다', async () => {
  const shown: unknown[] = [];
  Reflect.set(window, 'ErpSpecPicker', { openSingle: (opts: { groups: unknown }) => shown.push(opts.groups), openMulti: () => undefined });
  onTestFinished(() => { Reflect.deleteProperty(window, 'ErpSpecPicker'); });
  const { root } = await openFill();

  await press(root, '.foms-pof__base');

  expect(shown).toEqual([[{ label: '붙박이장', items: [{ value: '슬라이딩', text: '슬라이딩' }, { value: '여닫이', text: '여닫이' }] }]]);
});
