/** 재시공 취소. 취소가 끝나면 이어서 AS 접수 창을 연다. */
import { expect, test } from 'vitest';
import old from '../../../static/js/construction/foms-remake-cancel.js?raw';
import { need } from '../support/screen';
import { type Answer, click, didOf, type Log, ok, same, type Scene, type Screen, sentOf, together } from './remake-screen';

const MODAL = '<div id="erpConstructionAsAcceptModal"><textarea id="erp-cons-as-content">앞 글</textarea></div>';
const page = (modal = MODAL): Screen => ({
  html: `<a href="#" id="a" data-remake-cancel="7"><i>취소</i></a><button id="b" data-remake-cancel="8 /9">취소</button>
    <button id="none" data-remake-cancel="">취소</button><button id="other">다른 단추</button>${modal}`,
  old,
  fresh: () => import('../../../frontend/remake/cancel/main'),
  mark: '__FOMS_REMAKE_CANCEL_BOUND',
});

const asks = (agree: boolean, openAs = true) => (log: Log) => ({
  confirm: (text: unknown) => { log.push(['confirm', text]); return agree; },
  ...(openAs ? { openAsAcceptModal: (id: unknown) => { log.push(['open', id]); } } : {}),
});
const hide = () => { need(document, '#erpConstructionAsAcceptModal').dispatchEvent(new Event('hidden.bs.modal')); };
const cancelled = (note: unknown): Answer => ok({ remake: { note } });
const run = (scene: Scene, screen = page()) => same(screen, scene);

test('취소하면 적어 둔 글을 AS 내용에 넣고, AS 창을 닫으면 화면을 다시 읽는다', async () => {
  const seen = await run({ globals: asks(true), answers: [cancelled('  문짝이 휨 ')], steps: [click('#a i'), hide, hide] });
  expect(sentOf(seen)).toMatchObject([['/api/orders/7/remake/cancel', { idempotency_key: 'remake-cancel-7-1797397200000' }]]);
  expect(need<HTMLTextAreaElement>(document, '#erp-cons-as-content').value).toBe('문짝이 휨');
  expect(didOf(seen, 'open', 'reload')).toEqual(['7', 'done']);
});

test.each<[string, Answer]>([['빈 글', cancelled('  ')], ['글 없음', cancelled(null)], ['재시공 없음', ok({})], ['data 없음', ok(null)]])(
  '적어 둔 글이 없으면 AS 내용을 건드리지 않는다: %s', async (_name, answer) => {
    await run({ globals: asks(true), answers: [answer], steps: [click('#b')] });
    expect(need<HTMLTextAreaElement>(document, '#erp-cons-as-content').value).toBe('앞 글');
  });

test('AS 창을 열 수 없으면 바로 다시 읽는다', async () => {
  const noScript = await run({ globals: asks(true, false), answers: [cancelled('글')], steps: [click('#a')] });
  const noModal = await run({ globals: asks(true), answers: [cancelled('글')], steps: [click('#a')] }, page(''));
  expect([didOf(noScript, 'reload'), didOf(noModal, 'reload')]).toEqual([['done'], ['done']]);
});

test('아니라고 하거나 주문이 없으면 보내지 않고, 보내는 동안 또 눌러도 한 번만 보낸다', async () => {
  const no = await run({ globals: asks(false), steps: [click('#a'), click('#none'), click('#other')] });
  expect(sentOf(no)).toEqual([]);
  const twice = await run({ twice: true, globals: asks(true), answers: [cancelled(''), cancelled('')], steps: [together(click('#b'), click('#a')), click('#a')] });
  expect(sentOf(twice)).toHaveLength(2);
});

test.each<[string, Answer, string]>([
  ['message 가 먼저', [409, { success: false, message: '앞', error: '뒤' }], '앞'],
  ['error', [409, { success: false, error: '뒤' }], '뒤'],
  ['까닭 없음', [500, { success: false }], '취소하지 못했습니다. 잠시 뒤 다시 눌러 주세요.'],
  ['JSON 아님', [502, '<html>'], '취소하지 못했습니다. 잠시 뒤 다시 눌러 주세요.'],
  ['끊김', 'cut', '인터넷 연결을 확인해 주세요.'],
])('못 하면 까닭을 띄우고 단추를 다시 푼다: %s', async (_name, answer, text) => {
  const seen = await run({ globals: asks(true), answers: [answer], steps: [click('#b')] });
  expect(didOf(seen, 'alert')).toEqual([text]);
  expect(need<HTMLButtonElement>(document, '#b').disabled).toBe(false);
});
