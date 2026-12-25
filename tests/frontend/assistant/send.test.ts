/** 손님께 보내는 화면. 옛 스크립트와 새 스크립트를 같은 화면에서 똑같이 눌러, 보낸 요청과 화면에 남은 것을 견준다. */

import { afterEach, expect, it, vi } from 'vitest';
import { cut, json, page } from '../support/server';
import type { Act, Answer } from './send_play';
import { bothDid, byId, click, happened, leave, lockedIds, notice, pass, screenHtml, sentTo, type } from './send_play';

const EDIT = screenHtml();
const SEND = screenHtml({ mode: 'send' });
const ALL = ['text', 'reason', 'note', 'rewrite', 'go', 'discard', 'locked'];
const SENT = json({ success: true, data: { code: 'sent', message: '보냈어요.' } });
const WARNINGS = [{ reason: '금액이 있어요', count: 2 }, { count: 1 }, null, { reason: '약속이 있어요' }];
const CONFIRM = json({ success: false, data: { code: 'needs_confirm', message: '확인해 주세요.', confirm: 'c-1', warnings: WARNINGS } }, 409);

const says = (code: string, more: object = {}, status = 409): Answer => json({ success: false, error: '오류 글', data: { code, message: `${code} 글`, ...more } }, status);
/** 직원이 정할 때까지 답하지 않는 서버. */
function held(answer: Answer): { reply: Answer; release: Act } {
  let open: (() => void)[] = [];
  return {
    reply: async () => { await new Promise<void>((resolve) => { open.push(resolve); }); return answer(); },
    release: () => { open.forEach((one) => { one(); }); open = []; },
  };
}
const bodies = (list: RequestInit[]): unknown[] => list.map((one) => JSON.parse(one.body as string));

afterEach(leave);

it('빠르게 두 번 눌러도, 답이 오기 전에 또 눌러도 한 번만 보낸다', async () => {
  const slow = held(SENT);
  const steps = await bothDid([() => { byId('go').click(); byId('go').click(); }, click('go'), click('discard'), click('rewrite'), slow.release],
    { html: SEND.replace('id="locked"', 'id="rewrite" data-cs-rewrite-go></button><button id="locked"'), answers: { '/send': [slow.reply], '/discard': [SENT] } });
  expect(happened(steps, '보냄')).toHaveLength(1);
});

it('잠긴 표시를 풀고 단추에 바로 신호를 보내도 답이 오기 전에는 또 보내지 않는다', async () => {
  const slow = held(SENT);
  const force: Act = () => {
    ['go', 'discard', 'rewrite'].forEach((id) => { byId<HTMLButtonElement>(id).disabled = false; byId(id).dispatchEvent(new MouseEvent('click')); });
  };
  const steps = await bothDid([type('note', '짧게'), click('go'), force, slow.release, force],
    { html: EDIT, answers: { '/send': [slow.reply], '/discard': [SENT], '/rewrite': [SENT] } });
  expect(happened(steps, '보냄')).toHaveLength(1);
});

it('보내는 동안 단추가 모두 잠기고, 보낸 뒤에는 글 칸까지 잠긴 채로 남는다', async () => {
  const slow = held(SENT);
  let during: string[] = [];
  const steps = await bothDid([click('go'), () => { during = lockedIds(); }, slow.release], { html: EDIT, answers: { '/send': [slow.reply] } });
  expect(during).toEqual(['rewrite', 'go', 'discard', 'locked']);
  expect(lockedIds()).toEqual(ALL);
  expect(notice()).toEqual(['success', '보냈어요.']);
  expect(bodies(sentTo(steps, '/send'))).toEqual([{ token: 't-1', mode: 'edited', confirm: null, shown_ms: 0, text: '합성 초안', edit_reason: null }]);
});

it('그대로 보내기는 글을 싣지 않고, 수정하기는 고친 글과 까닭을 싣는다', async () => {
  const plain = await bothDid([pass(2500), click('go')], { html: SEND, answers: { '/send': [SENT] } });
  expect(bodies(sentTo(plain, '/send'))).toEqual([{ token: 't-1', mode: 'as_is', confirm: null, shown_ms: 2501 }]);
  const edited = await bothDid([type('text', ' 고친 글 '), () => { byId<HTMLSelectElement>('reason').value = 'tone'; }, click('go')],
    { html: EDIT, answers: { '/send': [SENT] } });
  expect(bodies(sentTo(edited, '/send'))[0]).toMatchObject({ mode: 'edited', text: ' 고친 글 ', edit_reason: 'tone' });
});

it('보낼 글이 비면 묻지 않고 알린다', async () => {
  const steps = await bothDid([type('text', ' \n '), click('go')], { html: EDIT });
  expect(happened(steps, '보냄')).toHaveLength(0);
  expect(notice()).toEqual(['warning', '보낼 글이 비었어요.']);
});

/** [이름, 답, 빛깔, 글, 화면이 잠기는가] */
const ANSWERS: [string, Answer, string, string, boolean][] = [
  ['막힌 글(409)', says('blocked', { problems: WARNINGS }), 'danger', 'blocked 글', false],
  ['손님이 더 씀(409)', says('new_message'), 'warning', 'new_message 글', true],
  ['이미 보냄(409)', says('already'), 'warning', 'already 글', true],
  ['열려 있지 않음(409)', says('not_open'), 'warning', 'not_open 글', true],
  ['버린 초안(409)', says('discarded'), 'warning', 'discarded 글', true],
  ['처음 보는 까닭', says('처음 보는 것'), 'danger', '처음 보는 것 글', false],
  ['보내지 못함(502)', says('failed', {}, 502), 'danger', 'failed 글', false],
  ['까닭 없는 거절', json({ success: false, error: '표가 지났어요.' }, 400), 'danger', '표가 지났어요.', false],
  ['아무 말 없는 거절', json({ success: false }, 500), 'danger', '보내지 못했어요.', false],
  ['글이 없는 성공', json({ success: true, data: { code: 'sent' } }), 'success', '', true],
  ['글이 없는 잠금', json({ success: false, error: '오류 글', data: { code: 'already' } }, 409), 'warning', '', true],
  ['서버 오류 화면', page(502), 'danger', '응답을 읽지 못했어요. 화면을 다시 열어 주세요.', false],
  ['빈 답', json(null), 'danger', '응답을 읽지 못했어요. 화면을 다시 열어 주세요.', false],
  ['글자뿐인 답', json('안녕'), 'danger', '응답을 읽지 못했어요. 화면을 다시 열어 주세요.', false],
  ['끊김', cut, 'danger', '서버에 연결하지 못했어요. 네트워크를 확인해 주세요.', false],
];

it.each(ANSWERS)('보내기의 답: %s', async (_name, answer, kind, text, locked) => {
  await bothDid([click('go')], { html: EDIT, answers: { '/send': [answer] } });
  expect(notice()).toEqual([kind, text]);
  expect(lockedIds()).toEqual(locked ? ALL : ['locked']);
});

it.each(ANSWERS)('%s 뒤에 또 누르면 풀려 있을 때만 다시 보낸다', async (_name, answer, _kind, _text, locked) => {
  const steps = await bothDid([click('go'), click('go')], { html: EDIT, answers: { '/send': [answer, SENT] } });
  expect(sentTo(steps, '/send')).toHaveLength(locked ? 1 : 2);
});

it('경고가 있으면 무엇이 걸리는지 보여 주고, 한 번 더 눌러야 확인표를 실어 보낸다', async () => {
  let shown: unknown[] = [];
  const steps = await bothDid([click('go'), () => {
    shown = [byId('go').textContent, ...Array.from(document.querySelectorAll('[data-cs-send-warnings] li'), (one) => one.textContent)];
  }, click('go')], { html: EDIT, answers: { '/send': [CONFIRM, SENT] } });
  expect(shown).toEqual(['확인 후 보내기', '금액이 있어요 (2곳)', '확인 필요', '확인 필요', '약속이 있어요']);
  expect(bodies(sentTo(steps, '/send')).map((one) => (one as { confirm: string }).confirm)).toEqual([null, 'c-1']);
  expect(document.querySelector('[data-cs-send-warnings]')!.children).toHaveLength(0);
});

it('경고를 본 뒤 글을 고치면 확인표를 버리고 처음부터 묻는다', async () => {
  const steps = await bothDid([type('text', '가'), click('go'), type('text', '나'), click('go')], { html: EDIT, answers: { '/send': [CONFIRM, SENT] } });
  expect(bodies(sentTo(steps, '/send')).map((one) => (one as { confirm: string }).confirm)).toEqual([null, null]);
  expect(byId('go').textContent).toBe('보내기');
});

const CHECKING = says('checking', {}, 202);
/** [이름, 맞춰 보기의 답, 물은 횟수, 빛깔, 글, 화면이 잠기는가] */
const CHECKS: [string, Answer[], number, string, string, boolean][] = [
  ['갔음', [CHECKING, SENT], 2, 'success', '보냈어요.', true],
  ['안 갔음', [CHECKING, says('failed')], 2, 'danger', 'failed 글', false],
  ['다른 갈래', [says('already')], 1, 'warning', 'already 글', true],
  ['글이 없는 다른 갈래', [json({ success: false, error: '오류 글', data: { code: 'already' } })], 1, 'warning', '오류 글', true],
  ['끝내 모름', [CHECKING], 20, 'warning', '아직 확인이 안 됐어요. 데스크에서 손님께 갔는지 보고 이 화면을 다시 열어 주세요.', true],
  ['내내 끊김', [cut], 20, 'warning', '아직 확인이 안 됐어요. 데스크에서 손님께 갔는지 보고 이 화면을 다시 열어 주세요.', true],
  ['끊겼다가 갔음', [cut, page(502), SENT], 3, 'success', '보냈어요.', true],
];

it.each(CHECKS)('보냈는지 모를 때는 잠근 채 맞춰 본다: %s', async (_name, answers, times, kind, text, locked) => {
  const steps = await bothDid([click('go'), click('go'), pass(3990), click('go')], { html: EDIT, answers: { '/send': [CHECKING], '/reconcile': answers } });
  expect(sentTo(steps, '/send')).toHaveLength(1);
  expect(bodies(sentTo(steps, '/reconcile'))).toEqual(Array(times).fill({ token: 't-1' }));
  expect(notice()).toEqual([kind, text]);
  // '안 갔음'이면 다시 보낼 수 있어야 한다. 글 칸은 옛 화면도 잠근 채로 둔다.
  expect(lockedIds()).toEqual(locked ? ALL : ['text', 'reason', 'note', 'locked']);
});

it('안 갔다고 확인되면 다시 보낼 수 있다', async () => {
  const steps = await bothDid([click('go'), pass(4100), click('go')], { html: EDIT, answers: { '/send': [CHECKING, SENT], '/reconcile': [says('failed')] } });
  expect(sentTo(steps, '/send')).toHaveLength(2);
});

it('확인 중인 초안을 열면 누르지 않아도 맞춰 보고, 표가 없으면 가만히 있는다', async () => {
  const steps = await bothDid([], { html: screenHtml({ checking: true }), answers: { '/reconcile': [SENT] } });
  expect(happened(steps, '보냄').map((step) => step[1])).toEqual(['/reconcile']);
  expect(happened(await bothDid([], { html: screenHtml({ checking: true, token: '' }) }), '보냄')).toHaveLength(0);
});

/** [이름, 답, 빛깔, 글, 화면이 잠기는가] */
const DISCARDS: [string, Answer, string, string, boolean][] = [
  ['버림', json({ success: true, data: { code: 'discarded', message: '버렸어요.' } }), 'secondary', '버렸어요.', true],
  ['이미 끝남', says('already'), 'warning', 'already 글', true],
  ['거절', says('forbidden', {}, 403), 'warning', 'forbidden 글', false],
  ['아무 말 없는 거절', json({ success: false }, 500), 'warning', '버리지 못했어요.', false],
  ['끊김', cut, 'warning', '서버에 연결하지 못했어요. 네트워크를 확인해 주세요.', false],
];

it.each(DISCARDS)('버리기의 답: %s', async (_name, answer, kind, text, locked) => {
  const steps = await bothDid([click('discard'), click('discard')], { html: EDIT, answers: { '/discard': [answer] } });
  expect(happened(steps, '물음')[0]).toEqual(['물음', '이 초안을 버릴까요? 손님께는 아무것도 안 가요.']);
  expect(sentTo(steps, '/discard')).toHaveLength(locked ? 1 : 2);
  expect(notice()).toEqual([kind, text]);
  expect(lockedIds()).toEqual(locked ? ALL : ['locked']);
});

it('버리기를 취소하면 아무것도 보내지 않는다', async () => {
  expect(happened(await bothDid([click('discard')], { html: EDIT, confirms: [false] }), '보냄')).toHaveLength(0);
});

const ASKED = json({ success: true, data: { code: 'rewrite_requested', message: '다시 쓰고 있어요.' } });
const waiting = (more: object = {}): Answer => json({ success: true, data: { memo_id: 'm-1', ...more } });
/** [이름, 상태의 답, 물은 횟수, 다시 읽는가, 글] */
const REWRITES: [string, Answer[], number, boolean, string][] = [
  ['새 초안이 옴', [waiting(), cut, waiting({ memo_id: 'm-2' })], 3, true, '다시 쓰고 있어요.'],
  ['다시 쓰지 못함', [waiting(), waiting({ rewrite_state: 'failed' })], 2, false, 'AI 가 다시 쓰지 못했어요. 직접 고쳐 보내 주세요.'],
  ['너무 늦음', [waiting()], 40, false, '다시 쓰기가 늦어요. 직접 고쳐 보내거나 잠시 뒤 다시 열어 주세요.'],
];

it.each(REWRITES)('AI 다시 쓰기: %s', async (_name, answers, times, reloaded, text) => {
  const steps = await bothDid([type('note', ' 더 짧게 '), click('rewrite'), click('go'), click('rewrite')],
    { html: EDIT, answers: { '/rewrite': [ASKED], '/status': answers, '/send': [SENT] } });
  expect(bodies(sentTo(steps, '/rewrite'))).toEqual([{ token: 't-1', note: '더 짧게' }]);
  expect(sentTo(steps, '/send')).toHaveLength(0);
  expect(sentTo(steps, '/status')).toHaveLength(times);
  expect(happened(steps, '다시 읽기')).toHaveLength(reloaded ? 1 : 0);
  expect(notice()[1]).toBe(text);
  expect(lockedIds()).toEqual(reloaded ? ['rewrite', 'go', 'discard', 'locked'] : ['locked']);
});

it.each<[string, Answer, string]>([
  ['거절', says('no_left'), 'no_left 글'],
  ['아무 말 없는 거절', json({ success: false }, 500), '요청하지 못했어요.'],
  ['끊김', cut, '서버에 연결하지 못했어요. 네트워크를 확인해 주세요.'],
])('AI 다시 쓰기를 부탁하지 못함: %s', async (_name, answer, text) => {
  await bothDid([type('note', '짧게'), click('rewrite')], { html: EDIT, answers: { '/rewrite': [answer] } });
  expect(notice()).toEqual(['warning', text]);
  expect(lockedIds()).toEqual(['locked']);
});

it('고칠 말이 없으면 부탁하지 않는다', async () => {
  expect(happened(await bothDid([type('note', '  '), click('rewrite')], { html: EDIT }), '보냄')).toHaveLength(0);
  expect(notice()).toEqual(['warning', '고칠 말을 적어 주세요.']);
});

it('글 칸은 글에 맞춰 늘어나다가 최대 높이에서 멈춘다', async () => {
  const resize: Act = () => { window.dispatchEvent(new Event('resize')); window.dispatchEvent(new Event('resize')); };
  const paste: Act = () => { byId<HTMLTextAreaElement>('note').value = '하나\n둘'; byId('note').dispatchEvent(new Event('paste')); };
  const steps = await bothDid([type('text', '1\n2\n3\n4\n5\n6'), paste, resize, pass(20), resize], { html: EDIT, jumpy: true });
  expect([byId('text').style.height, byId('text').className, byId('note').style.height, byId('note').className]).toEqual(['90px', '', '42px', 'is-fit']);
  expect(happened(steps, '다음 그림에 맞춤')).toHaveLength(2);
  expect(happened(steps, '스크롤을 되돌림').length).toBeGreaterThan(0);
});

it('부드럽게 굴리기를 모르는 브라우저에서도 알림이 보이게 굴린다', async () => {
  const steps = await bothDid([click('go')], { html: EDIT, noSmooth: true, answers: { '/send': [SENT] } });
  expect(happened(steps, '보이게 굴림')).toEqual([['보이게 굴림', false], ['보이게 굴림', false]]);
});

it.each([
  ['권한이 없는 사람의 화면', '<main class="cs-send"><h1>AI 상담 초안</h1></main>'],
  ['알림 칸이 없는 화면', SEND.replace(/<div data-cs-send-notice>[\s\S]*?<\/ul>/, '<div>')],
])('%s 에서도 멈추지 않는다', async (_name, html) => {
  const steps = await bothDid(html.includes('id="go"') ? [click('go')] : [], { html, answers: { '/send': [CONFIRM] } });
  expect(happened(steps, '보냄')).toHaveLength(html.includes('id="go"') ? 1 : 0);
});

it('옛 스크립트가 움직이던 화면이면 단추를 겹쳐 잇지 않고 한 번 새로 읽는다', async () => {
  document.body.innerHTML = EDIT;
  (window as unknown as Record<string, boolean>).__FOMS_CS_SEND_BOUND = true;
  const asked = vi.fn();
  vi.stubGlobal('fetch', asked);
  const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => undefined);
  vi.resetModules();
  await import('../../../frontend/assistant/send/send');
  byId('go').click();
  expect([reload.mock.calls.length, asked.mock.calls.length]).toEqual([1, 0]);
});
