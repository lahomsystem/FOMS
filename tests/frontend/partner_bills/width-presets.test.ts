/** 빼는 폭 단추 관리. 협력사마다 불러와 고치고 저장한다. */

import { beforeEach, expect, it, onTestFinished } from 'vitest';
import template from '../../../templates/partner_bills/width_presets.html?raw';
import { need, press, settled, textOf, textsOf } from '../support/screen';
import { delayed, json } from '../support/server';
import type { Server } from '../support/server';
import { API, mount, open, type } from './bills-screen';

const PRESETS = `${API}/width-presets`;
const STATUS = '[data-pwp-status]';
const saved = { version: 2, presets: [{ name: '기둥', minus: 300, product: '' }], product_names: ['슬라이딩'] };

/** happy-dom 에는 브라우저의 `new Option(글, 값)` 이 없다. */
beforeEach(() => {
  Reflect.set(window, 'Option', function Option(text: string, value: string) {
    const option = document.createElement('option');
    option.textContent = text;
    option.value = value;
    return option;
  });
  onTestFinished(() => { Reflect.deleteProperty(window, 'Option'); });
});

async function openPresets(prepare: (server: Server) => void = () => undefined) {
  const root = mount(template, '[data-pwp-root]', { 'data-api': PRESETS, 'data-page': '/presets' });
  const org = need<HTMLSelectElement>(root, '[data-pwp-org]');
  org.innerHTML = '<option value="3" selected>시험협력사 가</option><option value="4">시험협력사 나</option>';
  const server = await open(() => import('../../../frontend/partner_bills/width-presets/main'), (s) => {
    s.on(`GET ${PRESETS}/3`, () => json({ success: true, data: saved }));
    s.on(`GET ${PRESETS}/4`, () => json({ success: true, data: { version: 0, presets: [] } }));
    prepare(s);
  });
  const go = (value: string): Promise<void> => type(org as unknown as HTMLInputElement, value, 'change');
  const names = (): string[] => Array.from(root.querySelectorAll<HTMLInputElement>('[data-pwp-name]'), (node) => node.value);
  return { root, server, org, go, names };
}

it('줄을 더해 읽은 판과 함께 저장한다', async () => {
  const { root, server } = await openPresets((s) => s.on(`POST ${PRESETS}/3`, () => json({ success: true, data: { ...saved, version: 3 } })));

  await press(root, '[data-pwp-add]');
  const row = need(root, '[data-pwp-rows] tr:last-child');
  need<HTMLInputElement>(row, '[data-pwp-name]').value = '스타일러';
  need<HTMLInputElement>(row, '[data-pwp-minus]').value = '680';
  need<HTMLSelectElement>(row, '[data-pwp-product]').value = '슬라이딩';
  await press(root, '[data-pwp-save]');

  expect(server.sentTo(`POST ${PRESETS}/3`).map((sent) => sent.body)).toEqual([{ version: 2, presets: [
    { name: '기둥', minus: '300', product: '' }, { name: '스타일러', minus: '680', product: '슬라이딩' }] }]);
  expect(textOf(root, STATUS)).toBe('✓ 저장했습니다.');
});

it('저장 안 한 줄이 있으면 한 번 말리고 같은 협력사를 다시 고르면 넘어간다', async () => {
  const { root, org, go, names } = await openPresets();
  await press(root, '[data-pwp-add]');

  await go('4');
  expect(org.value).toBe('3');
  expect(textOf(root, STATUS)).toContain('저장 안 한 줄이 있습니다');
  expect(names()).toEqual(['기둥', '']);
  await go('4');

  expect(names()).toEqual([]);
  expect(textsOf(root, '[data-pwp-rows] tr')).toEqual(['만든 단추가 없습니다. [단추 더하기]를 눌러 주세요.']);
});

it('저장이 막히면 까닭을 보이고 적은 줄을 남긴다', async () => {
  const { root, names } = await openPresets((s) => s.on(`POST ${PRESETS}/3`, () => json({ success: false, error: '폭을 확인해 주세요' })));

  await press(root, '[data-pwp-add]');
  await press(root, '[data-pwp-save]');

  expect(textOf(root, STATUS)).toBe('폭을 확인해 주세요');
  expect(names()).toEqual(['기둥', '']);
});

it('지우는 단추는 무엇을 지우는지 이름으로 알린다', async () => {
  const { root } = await openPresets();

  await press(root, '[data-pwp-add]');

  expect(Array.from(root.querySelectorAll('[data-pwp-rows] .foms-ps__btn--danger'), (drop) => drop.getAttribute('aria-label')))
    .toEqual(['기둥 지우기', '이 단추 지우기']);
});

it('저장하는 동안에는 저장과 줄 더하기를 누를 수 없다', async () => {
  const late = delayed();
  const { root, server } = await openPresets((s) => s.on(`POST ${PRESETS}/3`, () => late.reply));
  const locked = (): boolean[] => ['[data-pwp-save]', '[data-pwp-add]'].map((name) => need<HTMLButtonElement>(root, name).disabled);

  await press(root, '[data-pwp-save]');
  expect(locked()).toEqual([true, true]);
  await press(root, '[data-pwp-save]');
  late.send(json({ success: true, data: { ...saved, version: 3 } }));
  await settled();

  expect(server.sentTo(`POST ${PRESETS}/3`)).toHaveLength(1);
  expect(locked()).toEqual([false, false]);
});
