/** 고친 도면을 보내기 전에 묻고 보내기. 같은 시험을 옛 스크립트와 새 엔트리에 함께 건다. */
import { describe, expect, it, vi } from 'vitest';
import type { SendPlan } from '../../../frontend/drawing_base/fix/send';
import { need, press, settled, textsOf } from '../support/screen';
import { json, page, type Reply, startServer } from '../support/server';
import { answer, named, run, runAgain } from './fix-screen';

const HOTFIX = '생산·시공 단계라 영업 확인 없이 바로 최종 도면이 되고 생산팀에 알림이 갑니다. 전달 취소로 되돌릴 수 없습니다.';
const PREVIEW = '/api/orders/7/drawing/fix/progress';
const SEND = '/api/orders/7/drawing/transfer';
const NO_ACK = { idents: [], orderMade: false };
const WARN = { ident: 'sheet:s1', text: '도면 2는 재단이 끝났어요.', line: '도면 2 · 재단 완료' };
const planOf = (plan: unknown) => json({ success: true, data: { plan } });
const askAgain = (code: string, warnings?: unknown, more = {}) => json({ success: false, ...more, data: { code, warnings } }, 409);
const GO = '.dfx-btn--go';
const CANCEL = '.dfx-btn--cancel';

describe.each(['옛', '새'] as const)('%s 고친 도면 보내기', (side) => {
  async function open(...replies: ReturnType<Reply>[]) {
    const server = startServer();
    const fix = await run(side, 'FomsFixSend');
    const next: Reply = () => {
      const reply = replies.shift();
      if (!reply) throw new Error('답을 정하지 않은 요청입니다.');
      return reply;
    };
    server.on(`GET ${PREVIEW}`, next);
    server.on(`POST ${SEND}`, next);
    return { fix, server, bodies: () => server.sentTo(`POST ${SEND}`).map((sent) => sent.body) };
  }

  it('옛 스크립트가 쓰는 글을 내놓는다', async () => {
    const { NOTE_MSG, PICK_MSG, HOTFIX_TEXT, noAck } = await run(side, 'FomsFixSend');
    expect([NOTE_MSG, PICK_MSG, HOTFIX_TEXT]).toEqual(['공장에 남길 메모를 적어 주세요.', '바꿀 도면을 골라 주세요.', HOTFIX]);
    expect(noAck()).toEqual(NO_ACK);
    expect(noAck()).not.toBe(noAck());
  });

  it.each<[string, SendPlan | null, string]>([
    ['보낼 것이 없음', null, 'sheet='],
    ['고른 것이 모두 빔', { sheets: [], picks: [], targets: ['k/1'] }, 'target=k%2F1&sheet='],
    ['여럿', { sheets: ['s1', 's 2'], picks: ['', 'NEW'], targets: ['k/1', 'k/2'], mode: 'REPLACE_ALL', retransfer: true },
      'sheet=s1&sheet=s%202&pick=&pick=NEW&target=k%2F1&target=k%2F2&mode=REPLACE_ALL&retransfer=1'],
    ['마법사 도면만', { sheets: ['s1'] }, 'sheet=s1'],
    ['마법사 도면의 자리', { sheets: ['s1', 's2'], sheetPicks: ['s1:k/1', 's2:NEW'] }, 'sheet=s1&sheet=s2&sheetpick=s1%3Ak%2F1&sheetpick=s2%3ANEW'],
    ['파일만', { picks: ['가&나'], mode: '', retransfer: false }, 'pick=%EA%B0%80%26%EB%82%98'],
  ])('미리 보기 주소에 보낼 것을 적는다: %s', async (_, plan, query) => {
    const { fix } = await open();
    const calls: unknown[][] = [];
    vi.stubGlobal('fetch', async (...args: unknown[]) => { calls.push(args); return planOf({ changed_line: '줄' })(); });
    expect(await fix.preview(7, plan)).toEqual({ changed_line: '줄' });
    expect(calls).toEqual([[`${PREVIEW}?${query}`, { credentials: 'same-origin', headers: { Accept: 'application/json' } }]]);
  });

  it.each([
    ['거절', json({ success: false, data: { plan: {} } }, 403)],
    ['참이 아닌 성공', json({ success: 1, data: { plan: {} } })],
    ['계획 없음', json({ success: true, data: {} })],
    ['내용 없음', json({ success: true, data: null })],
    ['빈 답', json(null)],
  ])('미리 보기를 쓸 수 없으면 null 이다: %s', async (_, reply) => {
    const { fix } = await open(reply);
    expect(await fix.preview(7, {})).toBeNull();
  });

  it.each([
    ['JSON 이 아닌 답', page(502)],
    ['끊긴 인터넷', () => { throw new TypeError('Failed to fetch'); }],
  ])('미리 보기를 읽지 못하면 기록에 남기고 null 이다: %s', async (_, reply) => {
    const { fix } = await open(reply);
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    expect(await fix.preview(7, {})).toBeNull();
    expect(warn).toHaveBeenCalledWith('[drawing-fix] preview', expect.anything());
  });

  it('바뀐 도면 줄은 글이 있을 때만 보인다', async () => {
    const { setChanged } = await run(side, 'FomsFixSend');
    const line = document.createElement('div');
    line.hidden = true;
    setChanged(line, { changed_line: '바뀐 도면: 도면 2' });
    expect([line.textContent, line.hidden]).toEqual(['바뀐 도면: 도면 2', false]);
    setChanged(line, null);
    expect([line.textContent, line.hidden]).toEqual(['', true]);
    expect(() => { setChanged(null, {}); }).not.toThrow();
  });

  it('확인 창에 경고와 진행 줄과 아래 글을 적는다', async () => {
    const { ask } = await run(side, 'FomsFixSend');
    document.body.innerHTML = '<div id="host"></div>';
    const asked = ask([WARN, { text: '시공을 기다려요.' }, { text: '' }], '아래 글', need(document, '#host'));
    expect(need(document, '#host').innerHTML).toBe(
      '<dialog class="dfx-dialog" aria-labelledby="dfx-dialog-head" open="">'
      + '<div class="dfx-dialog__head" id="dfx-dialog-head">보내기 전 확인</div><div class="dfx-dialog__body">'
      + '<div class="dfx-warn"><div class="dfx-warn__text">도면 2는 재단이 끝났어요.</div><div class="dfx-warn__line">도면 2 · 재단 완료</div></div>'
      + '<div class="dfx-warn"><div class="dfx-warn__text">시공을 기다려요.</div></div><p class="dfx-dialog__note mb-0">아래 글</p></div>'
      + '<div class="dfx-dialog__foot"><button class="dfx-btn dfx-btn--cancel" type="button">취소</button>'
      + '<button class="dfx-btn dfx-btn--go" type="button">그래도 보내기</button></div></dialog>');
    expect(document.activeElement).toBe(need(document, GO));
    await press(document, GO);
    expect(await asked).toBe(true);
    expect(document.querySelector('dialog')).toBeNull();
  });

  it('확인 창을 취소하거나 Esc 로 닫으면 보내지 않는다', async () => {
    const { ask } = await run(side, 'FomsFixSend');
    const cancelled = ask([WARN], '');
    expect(document.body.lastElementChild?.tagName).toBe('DIALOG');
    expect(document.querySelector('.dfx-dialog__note')).toBeNull();
    await press(document, CANCEL);
    expect(await cancelled).toBe(false);
    const closed = ask(null, '');
    need<HTMLDialogElement>(document, 'dialog').close();
    expect(await closed).toBe(false);
  });

  it('확인 창을 모르는 브라우저에서는 같은 글로 묻는다', async () => {
    const { ask } = await run(side, 'FomsFixSend');
    const { showModal } = HTMLDialogElement.prototype;
    Object.assign(HTMLDialogElement.prototype, { showModal: undefined });
    try {
      const asked = answer('confirm', true, false);
      expect(await ask([WARN, { text: '둘째' }], '아래 글')).toBe(true);
      expect(await ask([{ text: '하나' }], '')).toBe(false);
      expect(asked).toEqual(['도면 2는 재단이 끝났어요.\n도면 2 · 재단 완료\n\n둘째\n\n아래 글', '하나']);
      expect(document.querySelector('dialog')).toBeNull();
    } finally {
      Object.assign(HTMLDialogElement.prototype, { showModal });
    }
  });

  it('물어본 경고에서 도면 열쇠와 시공 대기를 모은다', async () => {
    const { ackOf } = await run(side, 'FomsFixSend');
    expect(ackOf([WARN, { ident: 'file:2' }, WARN, { text: '열쇠 없음' }])).toEqual({ idents: ['sheet:s1', 'file:2'], orderMade: false });
    expect(ackOf([{ order_made: true }, WARN])).toEqual({ idents: ['sheet:s1'], orderMade: true });
    expect(ackOf(null)).toEqual(NO_ACK);
  });

  it('경고가 있으면 확인 창으로만 묻고 물어본 것을 싣는다', async () => {
    const { fix } = await open(planOf({ warnings: [WARN, { text: '대기', order_made: true }] }));
    const asked = answer('confirm');
    const gate = fix.gate(7, Promise.resolve({ sheets: ['s1'] }), '글');
    await settled();
    expect(textsOf(document, '.dfx-dialog__note')).toEqual([HOTFIX]);
    await press(document, GO);
    expect(await gate).toEqual({ ok: true, ack: { idents: ['sheet:s1'], orderMade: true } });
    expect(asked).toEqual([]);
  });

  it('경고 창에서 취소하면 싣는 것이 없다', async () => {
    const { fix } = await open(planOf({ warnings: [WARN] }));
    document.body.innerHTML = '<div id="host"></div>';
    const gate = fix.gate(7, { sheets: ['s1'] }, '글', need(document, '#host'));
    await settled();
    await press(need(document, '#host'), CANCEL);
    expect(await gate).toEqual({ ok: false, ack: NO_ACK });
  });

  it('경고가 없으면 부른 쪽 글로 한 번 묻는다', async () => {
    const { fix } = await open(planOf({ changed_line: '도면 3', warnings: [] }), planOf({}));
    const asked = answer('confirm', true, false);
    expect(await fix.gate(7, {}, (plan) => `${plan.changed_line}을 보낼까요?`, null, '옛 글')).toEqual({ ok: true, ack: NO_ACK });
    expect(await fix.gate(7, {}, '그냥 글', null, '옛 글')).toEqual({ ok: false, ack: NO_ACK });
    expect(asked).toEqual(['도면 3을 보낼까요?', '그냥 글']);
  });

  it('미리 보기를 받지 못해도 묻고 지나간다', async () => {
    const refused = json({ success: false }, 500);
    const { fix, server } = await open(refused, refused, refused);
    const asked = answer('confirm', true, false, true, true);
    expect(await fix.gate(7, {}, '글', null, '옛 글')).toEqual({ ok: true, ack: NO_ACK });
    expect(await fix.gate(7, {}, '글')).toEqual({ ok: false, ack: NO_ACK });
    expect(await fix.gate(7, {}, () => '만든 글')).toEqual({ ok: true, ack: NO_ACK });
    expect(await fix.gate(7, null, '모르는 글')).toEqual({ ok: true, ack: NO_ACK });
    expect(asked).toEqual(['옛 글', '글', HOTFIX, '모르는 글']);
    expect(server.requests).toHaveLength(3);
  });

  it('서버가 거절할 계획이면 묻지 않는다', async () => {
    const { fix } = await open(planOf({ error: 'PICK_TARGET', warnings: [WARN] }));
    const asked = answer('confirm');
    expect(await fix.gate(7, {}, '글')).toEqual({ ok: true, ack: NO_ACK });
    expect(asked).toEqual([]);
    expect(document.querySelector('dialog')).toBeNull();
  });

  it('바로 받아 주면 적은 그대로 한 번 보낸다', async () => {
    const { fix } = await open();
    const calls: unknown[][] = [];
    vi.stubGlobal('fetch', async (...args: unknown[]) => { calls.push(args); return json({ success: true, data: { code: 'ORDER_MADE' } })(); });
    expect(await fix.post(SEND, { note: '메모' })).toEqual({ success: true, data: { code: 'ORDER_MADE' } });
    expect(calls).toEqual([[SEND, {
      method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: '{"note":"메모"}',
    }]]);
  });

  it('서버가 되물으면 앞서 물은 것에 더해 다시 보낸다', async () => {
    const { fix, bodies } = await open(askAgain('WORKED_DRAWING', [WARN, { ident: 'a', text: '이미 물음' }]), json({ success: true }));
    const body = { note: '메모', ack_worked: ['a'] };
    document.body.innerHTML = '<div id="host"></div>';
    const sent = fix.post(SEND, body, need(document, '#host'));
    await settled();
    expect(textsOf(need(document, '#host'), '.dfx-warn__text, .dfx-dialog__note')).toEqual([WARN.text, '이미 물음', HOTFIX]);
    await press(document, GO);
    expect(await sent).toEqual({ success: true });
    expect(bodies()).toEqual([body, { note: '메모', ack_worked: ['a', 'sheet:s1'], ack_order_made: false }]);
    expect(body).toEqual({ note: '메모', ack_worked: ['a'] });
  });

  it('시공 대기는 한 번 알고 보내면 다음에도 싣는다', async () => {
    const { fix, bodies } = await open(
      askAgain('ORDER_MADE', [{ text: '대기', order_made: true }]), askAgain('WORKED_DRAWING', [WARN]), json({ success: true }));
    const sent = fix.post(SEND, {});
    await settled();
    await press(document, GO);
    await press(document, GO);
    expect(await sent).toEqual({ success: true });
    expect(bodies().slice(1)).toEqual([{ ack_worked: [], ack_order_made: true }, { ack_worked: ['sheet:s1'], ack_order_made: true }]);
  });

  it('되묻는 창에서 취소하면 다시 보내지 않는다', async () => {
    const { fix, bodies } = await open(askAgain('WORKED_DRAWING', undefined, { error: '작업된 도면이에요.' }));
    const sent = fix.post(SEND, {});
    await settled();
    expect(textsOf(document, '.dfx-warn')).toEqual(['작업된 도면이에요.']);
    await press(document, CANCEL);
    expect(await sent).toEqual({ success: false, cancelled: true, message: '' });
    expect(bodies()).toHaveLength(1);
  });

  it('세 번까지만 되묻고 그다음 답은 그대로 돌려준다', async () => {
    const again = askAgain('WORKED_DRAWING', undefined, { message: '또 바뀌었어요.' });
    const { fix, bodies } = await open(again, again, again, again);
    const sent = fix.post(SEND, {});
    await settled();
    expect(textsOf(document, '.dfx-warn')).toEqual(['또 바뀌었어요.']);
    for (let turn = 0; turn < 3; turn += 1) await press(document, GO);
    expect(document.querySelector('dialog')).toBeNull();
    expect(await sent).toEqual({ success: false, message: '또 바뀌었어요.', data: { code: 'WORKED_DRAWING' } });
    expect(bodies()).toHaveLength(4);
  });

  it.each([
    ['다른 거절', json({ success: false, data: { code: 'PICK_TARGET' } }, 400), { success: false, data: { code: 'PICK_TARGET' } }],
    ['내용 없는 거절', json({ success: false, message: '안 돼요.' }, 403), { success: false, message: '안 돼요.' }],
    ['빈 답', json(null), {}],
    ['JSON 이 아닌 답', page(502), { success: false, message: '응답을 해석할 수 없습니다. (502)' }],
  ])('되묻지 않는 답은 그대로 돌려준다: %s', async (_, reply, result) => {
    const { fix, bodies } = await open(reply);
    expect(await fix.post(SEND, {})).toEqual(result);
    expect(document.querySelector('dialog')).toBeNull();
    expect(bodies()).toHaveLength(1);
  });

  it('인터넷이 끊기면 부르는 쪽에 그대로 던진다', async () => {
    const { fix } = await open(() => { throw new TypeError('Failed to fetch'); });
    await expect(fix.post(SEND, {})).rejects.toThrow('Failed to fetch');
  });

  it('이름이 이미 있으면 덮지 않는다', async () => {
    await run(side, 'FomsFixSend');
    const first = named('FomsFixSend');
    await runAgain(side, 'FomsFixSend');
    expect(window.FomsFixSend).toBe(first);
  });
});
