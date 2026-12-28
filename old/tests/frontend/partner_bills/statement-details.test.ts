/** 명세서 한 장에서 상태마다 보이는 것과, 그만두었을 때 아무것도 보내지 않는 것. */

import { expect, it } from 'vitest';
import { need, settled, textOf, textsOf } from '../support/screen';
import { delayed, json } from '../support/server';
import { answerWith, buttonNamed, line, pressNamed, statement, type, watchLeaving } from './bills-screen';
import { answer, cut, ONE, openStatement, SAVE, STATUS } from './statement-screen';

const META = '[data-pse-meta]';
const group = (values: Parameters<typeof line>[0]) => [{ ...statement().groups[0]!, lines: [line(values)] }];

it('초안에는 날짜와 확인할 것만 보인다', async () => {
  const { root } = await openStatement(statement({ needs: ['선반 금액'], date: '' }));

  expect(textOf(root, META)).toBe('주문 101 · 일자 출고일 없음');
  expect(need(root, '[data-pse-needs]').hidden).toBe(false);
  expect(textsOf(root, '[data-pse-needs] div')).toEqual(['선반 금액']);
});

it('확인할 것이 없으면 그 칸을 숨긴다', async () => {
  const { root } = await openStatement();

  expect(need(root, '[data-pse-needs]').hidden).toBe(true);
  expect(root.querySelector('[data-pse-actions] a')?.getAttribute('href')).toBe('/print');
});

it('수정본이면 옛 명세서와 이유, 발행과 확인한 때를 보인다', async () => {
  const { root } = await openStatement(statement({ status: 'ISSUED', status_text: '발행', doc_no: 'S-7', revision_of: 5, reason: '수가 틀림',
    issued_at: '12-16 10:00', issued_by: '시험직원', partner_ack_at: '12-17 09:00' }));

  expect(textOf(root, '[data-pse-title]')).toBe('협력사 명세서 · S-7 · 발행');
  expect(textOf(root, META)).toBe('주문 101 · 일자 2026-12-16 · 수정본 — 옛 명세서 5 · 수가 틀림 · 발행 12-16 10:00 · 시험직원 · 협력사 확인 12-17 09:00');
});

it('취소한 명세서는 이유를 보이고 고치는 단추를 두지 않는다', async () => {
  const { root } = await openStatement(statement({ status: 'VOID', status_text: '취소', reason: '두 번 만듦' }));

  expect(textOf(root, META)).toBe('주문 101 · 일자 2026-12-16 · 취소 이유: 두 번 만듦');
  expect(root.querySelectorAll('[data-pse-actions] button')).toHaveLength(0);
  expect(root.querySelector('[data-pse-actions] a')).not.toBeNull();
});

it('이유 없이 취소한 명세서에는 이유를 적지 않는다', async () => {
  const { root } = await openStatement(statement({ status: 'VOID', status_text: '취소' }));

  expect(textOf(root, META)).toBe('주문 101 · 일자 2026-12-16');
});

it('묻는 창에서 그만두면 발행하지도 지우지도 않는다', async () => {
  const asked = answerWith('confirm', false);
  const { root, server } = await openStatement();

  await pressNamed(root, '발행');
  await pressNamed(root, '초안 지우기');

  expect(asked).toHaveLength(2);
  expect(server.requests).toHaveLength(1);
});

it('이유를 적지 않으면 수정본도 취소도 하지 않는다', async () => {
  const asked = answerWith('prompt', '');
  const { root, server } = await openStatement(statement({ status: 'ISSUED' }));

  await pressNamed(root, '수정본 만들기');
  await pressNamed(root, '취소');

  expect(asked).toHaveLength(2);
  expect(server.requests).toHaveLength(1);
});

it('이유를 적으면 취소하고 취소한 명세서를 보인다', async () => {
  answerWith('prompt', '두 번 만듦');
  const { root, server } = await openStatement(statement({ status: 'ISSUED' }),
    (s) => s.on(`POST ${ONE}/void`, answer(statement({ version: 4, status: 'VOID', status_text: '취소', reason: '두 번 만듦' }))));

  await pressNamed(root, '취소');

  expect(server.sentTo(`POST ${ONE}/void`).map((sent) => sent.body)).toEqual([{ version: 3, reason: '두 번 만듦' }]);
  expect(textOf(root, '[data-pse-title]')).toBe('협력사 명세서 · 취소');
});

it('보내는 동안에는 단추를 또 누를 수 없다', async () => {
  const went = watchLeaving();
  const late = delayed();
  answerWith('confirm', true);
  const { root, server } = await openStatement(statement(), (s) => s.on(`POST ${ONE}/discard`, () => late.reply));

  await pressNamed(root, '초안 지우기');
  expect(buttonNamed(root, '초안 지우기').disabled).toBe(true);
  await pressNamed(root, '초안 지우기');
  late.send(json({ success: false, error: '이미 발행했습니다' }));
  await settled();

  expect(server.sentTo(`POST ${ONE}/discard`)).toHaveLength(1);
  expect(buttonNamed(root, '초안 지우기').disabled).toBe(false);
  expect(went).toEqual([]);
});

it('단가만 고치면 전에 적은 이유를 그대로 보낸다', async () => {
  const groups = group({ source: 'edited', orig_unit_price: 100000, unit_price: 90000, reason: '할인' });
  const { root, server, field } = await openStatement(statement({ groups }), (s) => s.on(SAVE, answer(statement({ version: 4 }))));

  expect(textOf(root, '.foms-pse__orig')).toBe('원래 100,000 · 할인');
  await pressNamed(root, '단가 고치기');
  await type(field('슬라이딩 단가'), '80000');
  await pressNamed(root, '저장');

  expect(server.sentTo(SAVE).map((sent) => sent.body)).toEqual([{ version: 3, edits: [{ ref: '1-1', unit_price: '80000', reason: '할인' }] }]);
});

it('폭 칸이 없던 때의 줄은 근거 글에서 도면 가로를 읽는다', async () => {
  const { root, width } = await openStatement(statement({ groups: group({ width: null, basis: '가로 3,700 ÷ 300' }) }));

  await pressNamed(root, '가로 고치기');
  await type(width('minus'), '300');

  expect(textOf(root, '.foms-pse__wcalc')).toContain('= 계산 가로 3,400');
});

it('뺀 폭의 이유를 짚어 보이고, 저장된 값에서 시작한다', async () => {
  const { root, width } = await openStatement(cut(300, '기둥', 3));

  expect(need(root, '.foms-pse__badge').title).toBe('기둥');
  await pressNamed(root, '가로 고치기');

  expect([width('minus').value, width('reason').value]).toEqual(['300', '기둥']);
});

it('저장된 값과 같으면 다시 보내지 않는다', async () => {
  const { root, server, width } = await openStatement(cut(300, '기둥', 3));
  await pressNamed(root, '가로 고치기');

  await type(width('minus'), '300', 'change');

  expect(server.sentTo(SAVE)).toEqual([]);
});

it('폭을 저장하는 동안에만 세는 중이라고 보인다', async () => {
  const late = delayed();
  const { root, width } = await openStatement(statement(), (s) => s.on(SAVE, () => late.reply));
  await pressNamed(root, '가로 고치기');
  const busy = (): boolean => need(root, '[data-pse-wbusy]').hidden === true;

  expect(busy()).toBe(true);
  await type(width('minus'), '300', 'change');
  expect(busy()).toBe(false);
  late.send(json({ success: false, error: '막힘' }));
  await settled();

  expect(busy()).toBe(true);
  expect(textOf(root, STATUS)).toBe('막힘');
});

it('옵션 칸을 그만두면 표를 다시 보이고, 빈 채로는 저장하지 않는다', async () => {
  const items = [{ uid: 'u1', no: 1, title: '슬라이딩', current: { state: 'chosen', lines: [{ key: 'r8', name: '거울', qty: 1 }] },
    partner: { state: 'chosen', lines: [{ key: 'r8', name: '거울', qty: 2 }], customs: [{ text: '선반' }] } }];
  const { root, server } = await openStatement(statement(), (s) => s.on(`GET ${ONE}/options`, () => json({ success: true, data: { items, catalog: [] } })));
  const table = need(root, '.foms-pse__group table');

  await pressNamed(root, '옵션 고치기');
  expect(table.hidden).toBe(true);
  expect(textOf(root, '.foms-pse__optfix')).toContain('협력사가 처음 고른 것: 거울 2개 · 커스텀: 선반');
  await pressNamed(root, '거울 지우기');
  await pressNamed(root, '옵션 저장 · 다시 계산');
  expect(textOf(root, STATUS)).toBe('옵션을 골라 주세요. 없으면 "옵션 없음"을 고르면 됩니다.');
  await pressNamed(root, '그만두기');

  expect(table.hidden).toBe(false);
  expect(root.querySelector('.foms-pse__optfix')).toBeNull();
  expect(server.requests.filter((sent) => sent.method === 'POST')).toEqual([]);
});
