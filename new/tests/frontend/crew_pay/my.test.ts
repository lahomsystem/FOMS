/** 내 시공비: 옛 스크립트와 새 스크립트를 같은 화면에 차례로 띄워 화면과 보낸 요청, 커서 자리가 같은지 견준다. */

import { readFileSync } from 'node:fs';
import { afterEach, expect, it, vi } from 'vitest';
import { need, settled } from '../support/screen';

const OLD_SCRIPT = readFileSync('static/js/installer_pay/my-statement.js', 'utf8');
const ASK = 'data-ip-ask data-what1';
const PAGE = `
  <div data-ip-root data-api="/api/q" data-month="2031-03" data-focus-id="FOCUS">
    <p class="outside">바깥</p>
    <details><summary>3/2</summary>
      <div class="ln1" data-inq-id="5"></div>
      <div class="foms-ip__ln ln2" data-inq-ids="7 8">
        <button type="button" class="foms-ip__ask a1" ${ASK}="3/2 붙박이장" data-what2="2통" data-reason="UNITS" data-ref='{"order_id":3}'><i>문의</i></button>
      </div>
      <button type="button" class="foms-ip__ask a2" ${ASK}="3/3" data-ref="[1]">문의</button>
      <button type="button" class="foms-ip__ask a3" ${ASK}="3/4" data-ref="{깨짐" data-reason="OTHER">문의</button>
      <button type="button" class="other a4" data-ip-ask>문의</button>
    </details>
    <div data-ip-month-head hidden>달 문의</div>
    <div data-ip-month-asks hidden><div class="old">옛 문의</div></div>
    <button type="button" class="month" data-ip-month data-ip-ask data-what1="이 달 전체">문의</button>
    <div data-ip-sheet hidden>
      <div class="box">
        <p data-ip-what1></p><p data-ip-what2></p>
        <button type="button" data-ip-reason="UNITS">자수가 다릅니다</button>
        <button type="button" data-ip-reason="OTHER">기타</button>
        <textarea data-ip-message></textarea>
        <p data-ip-error hidden></p>
        <button type="button" data-ip-send>보내기</button>
      </div>
    </div>
  </div>`;

type Answer = { status: number; body: string } | 'offline';
type Step =
  | ['click', string]
  | ['type', string]
  | ['key', string]
  | ['release'];

interface Case {
  answers?: Answer[];
  held?: boolean;
  focus?: string;
  page?: string;
}

const saved = (inquiry: object | null, status = 201): Answer => ({
  status, body: JSON.stringify({ success: true, data: inquiry ? { inquiry } : null, error: null }),
});
const refused = (status: number, error: unknown): Answer => ({ status, body: JSON.stringify({ success: false, data: null, error }) });

async function play(run: () => unknown, steps: Step[], { answers = [], held = false, focus = '', page = PAGE }: Case) {
  document.body.className = '';
  document.body.innerHTML = page.replace('FOCUS', focus);
  const scrolls: unknown[] = [];
  Element.prototype.scrollIntoView = function scroll(this: Element, how?: unknown) {
    scrolls.push([this.className, how]);
  };
  const sent: unknown[] = [];
  const waiting: (() => void)[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, options: RequestInit) => {
    sent.push([url, options.method, options.credentials, options.headers, options.body]);
    const answer = answers.shift() ?? saved(null);
    if (held) await new Promise<void>((release) => { waiting.push(release); });
    if (answer === 'offline') throw new TypeError('offline');
    return new Response(answer.body, { status: answer.status });
  }));
  await run();
  await settled();
  const seen: unknown[] = [];
  for (const step of steps) {
    if (step[0] === 'click') need(document, step[1]).click();
    if (step[0] === 'type') need<HTMLTextAreaElement>(document, '[data-ip-message]').value = step[1];
    if (step[0] === 'key') document.dispatchEvent(new KeyboardEvent('keydown', { key: step[1], bubbles: true }));
    if (step[0] === 'release') waiting.shift()?.();
    await settled();
    seen.push({
      screen: document.body.innerHTML.replace(' data-started="true"', ''), // 새 화면이 두 번 시작하지 않으려고 다는 표시
      body: document.body.className,
      typed: document.querySelector<HTMLTextAreaElement>('[data-ip-message]')?.value,
      sendOff: document.querySelector<HTMLButtonElement>('[data-ip-send]')?.disabled,
      open: document.querySelector('details')?.open,
      cursor: document.activeElement?.className,
    });
  }
  return { seen, sent, scrolls };
}

const stops: (() => void)[] = [];

/** 옛 스크립트는 문서에 귀를 달고 떼지 않는다. 단 것을 적어 두었다가 다음 판 전에 뗀다. */
function runOld(): void {
  const listen = document.addEventListener.bind(document);
  const spy = vi.spyOn(document, 'addEventListener').mockImplementation((type: string, heard: EventListenerOrEventListenerObject) => {
    listen(type, heard);
    stops.push(() => document.removeEventListener(type, heard));
  });
  new Function(OLD_SCRIPT)();
  spy.mockRestore();
}

async function runNew(): Promise<void> {
  const listen = document.addEventListener.bind(document);
  const spy = vi.spyOn(document, 'addEventListener').mockImplementation((type: string, heard: EventListenerOrEventListenerObject) => {
    listen(type, heard);
    stops.push(() => document.removeEventListener(type, heard));
  });
  await import('../../../frontend/crew_pay/my');
  spy.mockRestore();
}

function cleanUp(): void {
  for (const stop of stops.splice(0)) stop();
}

async function expectSame(steps: Step[], how: Case = {}) {
  vi.useFakeTimers({ toFake: ['Date'], now: new Date(2031, 3, 2, 10, 0) });
  const old = await play(runOld, steps, { ...how, answers: [...(how.answers ?? [])] });
  cleanUp();
  vi.resetModules();
  const now = await play(runNew, steps, { ...how, answers: [...(how.answers ?? [])] });
  cleanUp();
  expect(now).toEqual(old);
  return now;
}

afterEach(() => {
  cleanUp();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.resetModules();
});

const send: Step = ['click', '[data-ip-send]'];
const lastScreen = (result: Awaited<ReturnType<typeof play>>): string => JSON.stringify(result.seen[result.seen.length - 1]);

it('문의 단추를 누르면 줄 글과 사유를 채워 열고, 바탕 · Esc 로 닫으면 단추로 돌아간다', async () => {
  const result = await expectSame([
    ['click', '.a1 i'], ['type', '적던 글'], ['key', 'Enter'], ['click', '.box'], ['key', 'Escape'],
    ['click', '.a2'], ['click', '[data-ip-sheet]'], ['key', 'Escape'], ['click', '.a4'], ['click', '.outside'],
  ]);
  expect(result.sent).toEqual([]);
});

it('사유를 고르지 않으면 보내지 않고, 고르면 안내가 지워진다', async () => {
  const result = await expectSame([['click', '.a2'], send, ['click', '[data-ip-reason="OTHER"]']]);
  expect(result.sent).toEqual([]);
});

it('보내면 줄 단추 자리에 문의함 상자가 선다', async () => {
  const result = await expectSame([['click', '.a1'], ['type', '  두 통이 아닙니다  '], send], {
    answers: [saved({ id: 9, message: '<b>두 통</b>', created_at: '2031-04-02 09:30' })],
  });
  expect(result.sent).toHaveLength(1);
  expect(lastScreen(result)).toContain('오늘 09:30');
});

it('지난 날짜 · 짧은 날짜 · 빈 답 · 읽지 못하는 줄 정보', async () => {
  for (const inquiry of [{ created_at: '2031-03-05 08:01' }, { created_at: '방금' }, {}, null]) {
    for (const button of ['.a2', '.a3']) {
      await expectSame([['click', button], ['click', '[data-ip-reason="UNITS"]'], send], { answers: [saved(inquiry, 200)] });
    }
  }
});

it('모양이 다른 단추는 보낸 뒤에도 그대로 둔다', async () => {
  await expectSame([['click', '.a4'], ['click', '[data-ip-reason="UNITS"]'], send]);
});

it('달 전체 문의는 목록 칸에 더하고 단추를 기다림 표시로 바꾼다', async () => {
  for (const inquiry of [{ id: 3, message: '빠졌어요', created_at: '2031-04-02 09:30' }, null]) {
    const result = await expectSame([['click', '.month'], ['click', '[data-ip-reason="OTHER"]'], send], { answers: [saved(inquiry)] });
    expect(result.scrolls).toHaveLength(1);
  }
  const bare = PAGE.replace('data-ip-month-asks hidden', 'hidden').replace('data-ip-month-head hidden', 'hidden');
  await expectSame([['click', '.month'], ['click', '[data-ip-reason="OTHER"]'], send], { page: bare });
});

it('거절 · 이상한 답 · 끊김이면 창을 둔 채 까닭을 적는다', async () => {
  const answers: Answer[] = [
    refused(400, '사유를 확인해 주세요.'), refused(403, ''), refused(409, { code: 'X', message: '겹침' }),
    { status: 500, body: '<html>점검</html>' }, { status: 200, body: 'null' }, refused(200, null), 'offline',
    { status: 500, body: JSON.stringify({ success: true }) },
  ];
  for (const answer of answers) {
    await expectSame([['click', '.a1'], send], { answers: [answer] });
  }
});

it('보내는 중에 겹쳐 눌러도 한 번만 보낸다', async () => {
  const result = await expectSame([['click', '.a1'], send, send, ['release']], { held: true });
  expect(result.sent).toHaveLength(1);
});

it('보내는 중에 창을 닫거나 다른 줄을 연 뒤 늦게 온 답', async () => {
  await expectSame([['click', '.a1'], send, ['key', 'Escape'], ['release'], ['click', '.a2']], { held: true });
  await expectSame([['click', '.a1'], send, ['key', 'Escape'], ['click', '.a3'], send, ['release']], { held: true });
  await expectSame([['click', '.a1'], send, ['key', 'Escape'], ['release']], { held: true, answers: [refused(400, '안 됩니다')] });
});

it('알림에서 들어오면 문의한 줄의 날짜를 펼치고 내려간다', async () => {
  for (const focus of ['5', '8', ' 7번', '99']) {
    await expectSame([['click', '.outside']], { focus });
  }
});

it('문의 창이 없는 화면에서도 문의한 줄로는 내려간다', async () => {
  const page = PAGE.replace('data-ip-sheet hidden', 'hidden');
  const result = await expectSame([['click', '.a1']], { focus: '5', page });
  expect(result.scrolls).toHaveLength(1);
});

it('화면이 갈리면 Esc 귀를 뗀다', async () => {
  document.body.innerHTML = PAGE;
  const removed = vi.spyOn(document, 'removeEventListener');
  await import('../../../frontend/crew_pay/my');
  need(document, '[data-ip-root]').remove();
  document.dispatchEvent(new Event('foms:main-content-swapped'));
  expect(removed.mock.calls.some(([type]) => type === 'keydown')).toBe(true);
  removed.mockRestore();
});
