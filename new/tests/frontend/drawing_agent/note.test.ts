/** AI 도면팀원 노트에서 답 단추를 누를 때. 화면은 진짜 템플릿을 쓴다. */

import { expect, it, onTestFinished, vi } from 'vitest';
import template from '../../../templates/drawing_agent/agent_note.html?raw';
import { need, plainHtml, press, settled, textOf } from '../support/screen';
import { cut, delayed, json, page, startServer } from '../support/server';
import type { Server } from '../support/server';

const CARD = '.dan-q';
const LEFT = '.dan-btn[data-choice="a"]';
const RIGHT = '.dan-btn[data-choice="b"]';
const SAID = '.dan-q-answer';
const ANSWER = 'POST /api/drawing-agent/notes/2026-W51%2F1/answer';

/** 질문 카드 하나에 단추 둘을 둔다. 템플릿의 반복은 한 번씩만 남으므로 단추를 하나 더 만든다. */
async function openNote(canAnswer = '1'): Promise<{ root: HTMLElement; server: Server }> {
  document.body.innerHTML = plainHtml(template);
  const root = need(document, '.dan-page');
  onTestFinished(() => root.remove());
  root.dataset.canAnswer = canAnswer;
  const card = need(root, CARD);
  card.dataset.note = '2026-W51/1';
  card.dataset.q = 'q1';
  need(card, SAID).textContent = '';
  const left = need(card, '.dan-btn');
  left.after(left.cloneNode(true));
  card.querySelectorAll('.dan-btn').forEach((button, order) => {
    button.setAttribute('data-choice', 'ab'.charAt(order));
    button.setAttribute('aria-pressed', 'false');
  });
  const server = startServer();
  vi.resetModules();
  await import('../../../frontend/drawing_agent/note/main');
  return { root, server };
}

const answered = (answer: object | null) => () => json({ success: true, data: { question: { id: 'q1', answer } } });
const pressedOf = (root: HTMLElement): (string | null)[] => (
  Array.from(root.querySelectorAll('.dan-btn'), (button) => button.getAttribute('aria-pressed')));
const isFailed = (root: HTMLElement): boolean => need(root, CARD).classList.contains('dan-q-failed');
const areOff = (root: HTMLElement): boolean[] => Array.from(root.querySelectorAll<HTMLButtonElement>('.dan-btn'), (button) => button.disabled);

it('고른 답을 보내고 단추와 글로 보여 준다', async () => {
  const { root, server } = await openNote();
  server.on(ANSWER, answered({ choice: 'b', text: '오른쪽이 맞아요', name: '시험직원' }));

  await press(root, RIGHT);

  expect(server.requests).toEqual([
    { method: 'POST', path: '/api/drawing-agent/notes/2026-W51%2F1/answer', query: {}, body: { qid: 'q1', choice: 'b' } }]);
  expect(pressedOf(root)).toEqual(['false', 'true']);
  expect(textOf(root, SAID)).toBe('답: 오른쪽이 맞아요 — 시험직원');
});

it('스크립트가 두 번 돌아도 누르면 한 번만 보낸다', async () => {
  const { root, server } = await openNote();
  server.on(ANSWER, answered({ choice: 'a', text: '왼쪽이 맞아요' }));
  vi.resetModules();
  await import('../../../frontend/drawing_agent/note/main');

  await press(root, LEFT);

  expect(server.requests).toHaveLength(1);
});

it('답한 사람의 이름이 없으면 답만 적고, 답이 비어 오면 글을 지운다', async () => {
  const { root, server } = await openNote();
  server.on(ANSWER, answered({ choice: 'a', text: '왼쪽이 맞아요' }));
  await press(root, LEFT);
  expect(textOf(root, SAID)).toBe('답: 왼쪽이 맞아요');

  server.on(ANSWER, answered(null));
  await press(root, LEFT);

  expect(textOf(root, SAID)).toBe('');
  expect(pressedOf(root)).toEqual(['false', 'false']);
});

it('답을 기다리는 동안에는 단추를 끄고, 끝나면 다시 켠다', async () => {
  const { root, server } = await openNote();
  const { reply, send } = delayed();
  server.on(ANSWER, () => reply);

  await press(root, LEFT);
  expect(areOff(root)).toEqual([true, true]);
  send(answered({ choice: 'a', text: '왼쪽이 맞아요' })());
  await settled();

  expect(areOff(root)).toEqual([false, false]);
});

it.each([
  ['서버가 까닭을 적어 거절하면 그 까닭을', () => json({ success: false, message: '이미 닫힌 질문이에요.' }, 400), '이미 닫힌 질문이에요.'],
  ['서버가 까닭 없이 거절하면 정해 둔 글을', () => json({ success: false }), '답을 남기지 못했어요.'],
  ['성공이라고 적혀 있어도 상태가 오류면 정해 둔 글을', () => json({ success: true }, 500), '답을 남기지 못했어요.'],
  ['답이 비어 있으면 정해 둔 글을', () => json(null), '답을 남기지 못했어요.'],
  ['연결이 끊기면 브라우저가 준 글을', () => cut, 'Failed to fetch'],
  ['까닭 없는 오류면 다시 눌러 달라는 글을', () => () => { throw new Error(''); }, '답을 남기지 못했어요. 잠시 뒤 다시 눌러 주세요.'],
])('%s 보여 주고 단추를 다시 켠다', async (_name, reply, shown) => {
  const { root, server } = await openNote();
  server.on(ANSWER, reply);

  await press(root, LEFT);

  expect(textOf(root, SAID)).toBe(shown);
  expect(isFailed(root)).toBe(true);
  expect(areOff(root)).toEqual([false, false]);
});

it('JSON 이 아닌 답도 실패로 알린다', async () => {
  const { root, server } = await openNote();
  server.on(ANSWER, () => page(502));

  await press(root, LEFT);

  expect(isFailed(root)).toBe(true);
  expect(textOf(root, SAID)).not.toBe('');
});

it('실패한 뒤에 다시 눌러 되면 실패 표시를 지운다', async () => {
  const { root, server } = await openNote();
  server.on(ANSWER, () => cut);
  await press(root, LEFT);
  server.on(ANSWER, answered({ choice: 'a', text: '왼쪽이 맞아요' }));

  await press(root, LEFT);

  expect(isFailed(root)).toBe(false);
});

it('답할 수 없는 사람의 화면과 단추 밖을 누른 것은 아무것도 보내지 않는다', async () => {
  const reader = await openNote('0');
  await press(reader.root, LEFT);
  expect(reader.server.requests).toEqual([]);

  const { root, server } = await openNote();
  await press(root, '.dan-q-text');

  expect(server.requests).toEqual([]);
});
