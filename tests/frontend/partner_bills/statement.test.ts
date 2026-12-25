/** 명세서 한 장. 금액을 고치고, 발행하고, 가로에서 폭을 뺀다. */

import { expect, it } from 'vitest';
import template from '../../../templates/partner_bills/statement_edit.html?raw';
import type { Statement } from '../../../frontend/partner_bills/statement/types';
import { need, settled, textOf, textsOf } from '../support/screen';
import { delayed, json } from '../support/server';
import type { Server } from '../support/server';
import { answerWith, API, buttonNamed, customLine, line, mount, open, pressNamed, statement, type, watchLeaving } from './bills-screen';

const ONE = `${API}/7`;
const SAVE = `POST ${ONE}/save`;
const STATUS = '[data-pse-status]';

async function openStatement(stmt: Statement = statement(), prepare: (server: Server) => void = () => undefined) {
  const root = mount(template, '[data-pse-root]', { 'data-api': API, 'data-id': '7', 'data-list': '/list', 'data-print': '/print' });
  const server = await open(() => import('../../../frontend/partner_bills/statement/main'), (s) => {
    s.on(`GET ${ONE}`, () => json({ success: true, data: stmt }));
    prepare(s);
  });
  return { root, server, field: (label: string) => need<HTMLInputElement>(root, `[aria-label="${label}"]`),
    width: (name: string) => need<HTMLInputElement>(root, `[data-pse-w="${name}"]`) };
}

const answer = (stmt: Statement) => () => json({ success: true, data: stmt });
const cut = (minus: number, reason: string, version: number): Statement =>
  statement({ version, groups: [{ ...statement().groups[0]!, lines: [line({ width_minus: minus, width_reason: reason })] }] });

it('서버가 준 금액을 그대로 보인다', async () => {
  const { root } = await openStatement(statement({ prev_balance: 1000, after_balance: 1251000 }));

  expect(textsOf(root, '[data-pse-groups] tbody tr:first-child td')).toEqual(
    ['슬라이딩', '3700', '12.5 자', '100,000', '1,250,000', '가로 3,700 ÷ 300']);
  expect(textOf(root, '[data-pse-totals]')).toContain('합계 1,250,000원 · 공급가액 1,136,364 · 세액 113,636 · 전일 잔액 1,000 → 금일 잔액 1,251,000');
});

it('커스텀 금액과 단가를 고쳐 보고 있는 판과 함께 저장한다', async () => {
  const { root, server, field } = await openStatement(statement(), (s) => s.on(SAVE, answer(statement({ version: 4 }))));

  await pressNamed(root, '단가 고치기');
  await type(field('슬라이딩 단가'), '90000');
  await type(field('슬라이딩 단가를 바꾼 이유'), '할인');
  await type(field(`${customLine.name} 금액`), '30000');
  await pressNamed(root, '저장');

  expect(server.sentTo(SAVE).map((sent) => sent.body)).toEqual([{ version: 3,
    edits: [{ ref: '1-1', unit_price: '90000', reason: '할인' }, { ref: '1-2', amount: '30000' }] }]);
  expect(textOf(root, STATUS)).toBe('저장했습니다.');
});

it('고친 값을 저장하지 않았으면 발행을 막는다', async () => {
  const asked = answerWith('confirm', true);
  const { root, server, field } = await openStatement();

  await type(field(`${customLine.name} 금액`), '30000');
  await pressNamed(root, '발행');

  expect(textOf(root, STATUS)).toBe('고친 값을 먼저 저장해 주세요.');
  expect(asked).toEqual([]);
  expect(server.requests).toHaveLength(1);
});

it('적은 일자로 발행하면 잠긴 명세서를 보인다', async () => {
  answerWith('confirm', true);
  const { root, server, field } = await openStatement(statement(), (s) => s.on(`POST ${ONE}/issue`,
    answer(statement({ version: 4, status: 'ISSUED', status_text: '발행', doc_no: 'S-7' }))));

  await type(field('명세서 일자'), '2026-12-20');
  await pressNamed(root, '발행');

  expect(server.sentTo(`POST ${ONE}/issue`).map((sent) => sent.body)).toEqual([{ version: 3, date: '2026-12-20' }]);
  expect(textOf(root, STATUS)).toBe('S-7 발행했습니다.');
  expect(textsOf(root, '[data-pse-actions] button')).toEqual(['수정본 만들기', '취소']);
  expect(root.querySelector('[data-pse-groups] input')).toBeNull();
});

it('누가 먼저 고쳤으면 까닭을 보이고 적은 값을 남긴다', async () => {
  const { root, field } = await openStatement(statement(), (s) => s.on(SAVE, () => json({ success: false, error: '다른 분이 먼저 고쳤습니다' }, 409)));

  await type(field(`${customLine.name} 금액`), '30000');
  await pressNamed(root, '저장');

  expect(textOf(root, STATUS)).toBe('다른 분이 먼저 고쳤습니다');
  expect(field(`${customLine.name} 금액`).value).toBe('30000');
});

it('다시 계산하면서 풀린 값을 알린다', async () => {
  const { root } = await openStatement(statement(), (s) => s.on(`POST ${ONE}/recalc`, answer(statement({ version: 4, lost_edits: ['슬라이딩 단가'] }))));

  await pressNamed(root, '다시 계산');

  expect(textOf(root, STATUS)).toBe('다시 계산하면서 확인할 값이 있습니다:슬라이딩 단가');
});

it('까닭을 적어 수정본을 만들고 그 명세서로 간다', async () => {
  const went = watchLeaving();
  answerWith('prompt', '수가 틀림');
  const { root, server } = await openStatement(statement({ status: 'ISSUED' }),
    (s) => s.on(`POST ${ONE}/revise`, () => json({ success: true, data: { id: 8 } })));

  await pressNamed(root, '수정본 만들기');

  expect(server.sentTo(`POST ${ONE}/revise`).map((sent) => sent.body)).toEqual([{ version: 3, reason: '수가 틀림' }]);
  expect(went).toEqual(['/list/8']);
});

it('고른 도면에 묶인 제품만 보이고 전체를 고르면 모두 보인다', async () => {
  const groups = [statement().groups[0]!, { ref: '2', title: '여닫이', subtotal: 0, item_uid: 'u2', lines: [] }];
  const drawings = [{ no: 1, name: '가.png', url: '/a', is_image: true, uids: ['u1'] }, { no: 2, name: '나.pdf', url: '/b', is_image: false, uids: ['u2'] }];
  const { root } = await openStatement(statement({ groups, drawings }));
  const hidden = (): boolean[] => Array.from(root.querySelectorAll<HTMLElement>('.foms-pse__group'), (card) => card.hidden === true);

  expect(hidden()).toEqual([false, true]);
  expect(textOf(root, '[data-pse-scope]')).toContain('1번 도면의 제품 1개만 보는 중 · 전체 제품 2개');
  need(root, '[data-pse-drawings] button').click();
  expect(hidden()).toEqual([false, false]);
});

it('뺄 폭을 치는 동안에는 뺀 가로만 보이고 다 적으면 저장한다', async () => {
  const { root, server, width } = await openStatement(statement(), (s) => s.on(SAVE, answer(cut(300, '', 4))));

  await pressNamed(root, '가로 고치기');
  await type(width('minus'), '300');
  expect(textOf(root, '.foms-pse__wcalc')).toBe('= 계산 가로 3,400 → 저장하면 자수를 셉니다');
  expect(server.sentTo(SAVE)).toEqual([]);
  await type(width('minus'), '300', 'change');

  expect(server.sentTo(SAVE).map((sent) => sent.body)).toEqual([{ version: 3, edits: [{ ref: '1-1', width_minus: 300, width_reason: '' }] }]);
  expect(textOf(root, '.foms-pse__badge')).toBe('가로 −300');
  expect(textOf(root, STATUS)).toBe('가로 300 뺀 값으로 다시 셌습니다.');
});

it('정해 둔 폭 단추는 그 품목의 것만 보이고 누르면 바로 저장한다', async () => {
  const width_presets = [{ name: '기둥', minus: 300, product: '' }, { name: '스타일러', minus: 680, product: '여닫이' }];
  const { root, server } = await openStatement(statement({ width_presets }), (s) => s.on(SAVE, answer(cut(300, '기둥', 4))));

  await pressNamed(root, '가로 고치기');
  expect(textsOf(root, '.foms-pse__chip')).toEqual(['기둥 −300']);
  await pressNamed(root, '기둥 −300');

  expect(server.sentTo(SAVE).map((sent) => sent.body)).toEqual([{ version: 3, edits: [{ ref: '1-1', width_minus: 300, width_reason: '기둥' }] }]);
});

it('저장하는 사이에 또 고치면 마지막 값만 새 판으로 이어 보낸다', async () => {
  const first = delayed();
  const answers = [first.reply, json({ success: true, data: cut(500, '', 5) })];
  const { root, server, width } = await openStatement(statement(), (s) => s.on(SAVE, () => answers.shift()!));
  await pressNamed(root, '가로 고치기');

  await type(width('minus'), '300', 'change');
  await type(width('minus'), '400', 'change');
  await type(width('minus'), '500', 'change');
  expect(server.sentTo(SAVE)).toHaveLength(1);
  first.send(json({ success: true, data: cut(300, '', 4) }));
  await settled();

  expect(server.sentTo(SAVE).map((sent) => sent.body)).toEqual([
    { version: 3, edits: [{ ref: '1-1', width_minus: 300, width_reason: '' }] },
    { version: 4, edits: [{ ref: '1-1', width_minus: 500, width_reason: '' }] }]);
});

it('이유에 한글을 조합하는 동안에는 표를 다시 그리지 않는다', async () => {
  const { root, server, width } = await openStatement(statement(), (s) => s.on(SAVE, answer(cut(0, '기둥', 4))));
  await pressNamed(root, '가로 고치기');
  const reason = width('reason');

  reason.dispatchEvent(new Event('compositionstart'));
  await type(reason, '기두', 'change');
  expect(server.sentTo(SAVE)).toEqual([]);
  reason.value = '기둥';
  reason.dispatchEvent(new Event('compositionend'));
  await settled();

  expect(server.sentTo(SAVE).map((sent) => sent.body)).toEqual([{ version: 3, edits: [{ ref: '1-1', width_minus: 0, width_reason: '기둥' }] }]);
});

it('물은 글에 답을 보낸다', async () => {
  const questions = [{ id: 2, line: '슬라이딩', text: '왜 비싼가요', asked_by: '시험직원', asked_at: '12-16' }];
  const { root, server, field } = await openStatement(statement({ questions }), (s) => s.on(`POST ${ONE}/questions/2/answer`, answer(statement({ questions }))));

  field('문의 답').value = '자수대로입니다';
  await pressNamed(root, '답 보내기');

  expect(server.sentTo(`POST ${ONE}/questions/2/answer`).map((sent) => sent.body)).toEqual([{ version: 3, text: '자수대로입니다' }]);
  expect(textOf(root, STATUS)).toBe('답을 보냈습니다.');
});

it('옵션 수를 고치고 까닭과 함께 저장한다', async () => {
  const items = [{ uid: 'u1', no: 1, title: '슬라이딩', current: { state: 'chosen', lines: [{ key: 'r8', name: '거울', qty: 2, unit: '짝' }] },
    partner: { state: 'none' } }];
  const { root, server, field } = await openStatement(statement(), (s) => {
    s.on(`GET ${ONE}/options`, () => json({ success: true, data: { items, catalog: [] } }));
    s.on(`POST ${ONE}/options`, answer(statement({ version: 4 })));
  });

  await pressNamed(root, '옵션 고치기');
  expect(textOf(root, '.foms-pse__optfix')).toContain('협력사가 처음 고른 것: 옵션 없음');
  await pressNamed(root, '거울 수 늘리기');
  field('옵션을 바꾼 이유').value = ' 한 짝 더 ';
  buttonNamed(root, '옵션 저장 · 다시 계산').click();
  await settled();

  expect(server.sentTo(`POST ${ONE}/options`).map((sent) => sent.body)).toEqual([{ version: 3, items: { u1: {
    reason: '한 짝 더', state: 'chosen', lines: [{ key: 'r8', name: '거울', qty: '3', memo: '' }], customs: [] } } }]);
  expect(root.querySelector('.foms-pse__optfix')).toBeNull();
});

it('초안을 지우면 목록으로 가고, 막히면 그대로 남는다', async () => {
  const went = watchLeaving();
  answerWith('confirm', true);
  const answers = [json({ success: false, error: '이미 발행했습니다' }), json({ success: true, data: {} })];
  const { root } = await openStatement(statement(), (s) => s.on(`POST ${ONE}/discard`, () => answers.shift()!));

  await pressNamed(root, '초안 지우기');
  expect(textOf(root, STATUS)).toBe('이미 발행했습니다');
  expect(went).toEqual([]);
  await pressNamed(root, '초안 지우기');

  expect(went).toEqual(['/list']);
});
