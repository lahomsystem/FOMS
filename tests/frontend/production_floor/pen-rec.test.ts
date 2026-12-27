/** 펜 녹화 띠(`pen/rec.ts`)를 옛 `foms-production-pen-rec.js` 와 견준다. 앱의 글은 다리를 거쳐 들어온다. */
import { describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import { type Answer, type Shot, type Step, last, old, play, ready, requests, same, say, toApp, wait } from './native-scene';

const SID = 'abc123def456';
const YES: Answer = { status: 200, body: { success: true, data: { allowed: true } } };
const OK: Answer = { status: 200, body: { success: true } };
const refuse = (status: number): Answer => ({ status, body: { success: false } });

const editing = (yes: boolean): Step => () => { need(document, '[data-pp-pedit]').hidden = !yes; };
const press = (text: string): Step => () => {
  const button = Array.from(document.querySelectorAll<HTMLButtonElement>('.pp-rec button')).find((node) => node.textContent === text);
  if (!button || button.hidden) throw new Error(`[${text}]가 보이지 않는다`);
  button.click();
};
const rec = (op: string, more: object = {}): Step => say({ t: 'rec', op, ...more });
const running = (ms: number): Step => rec('state', { on: true, sid: SID, ms });
const stopped = (chunks: number, why = 'user'): Step => rec('state', { on: false, sid: SID, ms: 9000, chunks, why });
const chunk = (seq: number, more: object = {}): Step => rec('chunk', { sid: SID, seq, total: 2, rows: 5, gz: `조각${seq}`, ...more });
const asked = [ready({ rec: 1 }), editing(true)];
const recorded = [...asked, press('펜 녹화'), running(1200), press('멈춤')];

const run = (steps: Step[], answers: Answer[] = [YES]) => same({ noBoard: true, answers, steps });
type Seen = Awaited<ReturnType<typeof run>>;

/** 띠에 보이는 글. 띠가 없거나 숨었으면 null 이다. */
function words({ page }: Shot): string | null {
  const holder = document.createElement('div');
  holder.innerHTML = page;
  const band = holder.querySelector('.pp-rec');
  if (!band || band.hasAttribute('hidden')) return null;
  return Array.from(band.children).filter((node) => !node.hasAttribute('hidden')).map((node) => node.textContent).join(' | ');
}
const shown = ({ shots }: Seen): (string | null)[] => shots.map(words);
const ops = (seen: Seen): string[] => toApp(seen).filter(({ t }) => t === 'rec').map(({ op, n, seq }) => [op, n ?? seq].filter((part) => part !== undefined).join(' '));
const sent = (seen: Seen) => requests(seen).slice(1);

describe('띠 보이기', () => {
  it('허락된 계정이 쓰는 동안에만 보인다', async () => {
    const seen = await run([ready({ rec: 1 }), editing(true), editing(false), ready({ rec: 1 })]);
    expect(shown(seen)).toEqual([null, '펜 녹화', null, null]);
    expect(requests(seen).map(({ url }) => url)).toEqual(['/api/production/pen-rec/state']);
  });

  it('녹화를 모르는 앱이거나 허락되지 않았으면 띠가 없다', async () => {
    expect(requests(await run([ready(), ready({ rec: 2 }), editing(true)]))).toEqual([]);
    for (const answer of [refuse(403), { status: 200, body: { success: true, data: { allowed: 'yes' } } }, 'odd'] as Answer[]) {
      const seen = await run([...asked, running(10), stopped(2), ready({ rec: 1 })], [answer]);
      expect(shown(seen).filter(Boolean)).toEqual([]);
      expect(requests(seen)).toHaveLength(1);
    }
  });

  it('서버에 닿지 못했으면 앱이 다시 답할 때 또 묻는다', async () => {
    const seen = await run([...asked, ready({ rec: 1 })], ['cut', YES]);
    expect(last(shown(seen))).toBe('펜 녹화');
  });

  it('머리 줄이 없는 화면이면 붙이지 않는다', async () => {
    const seen = await run([() => need(document, '[data-pp-pbar]').removeAttribute('data-pp-pbar'), ready({ rec: 1 }), stopped(0)]);
    expect(shown(seen)).toEqual([null, null, null]);
  });
});

describe('녹화', () => {
  it('할 일을 차례로 보이고 마지막에서는 넘어가지 않는다', async () => {
    const seen = await run([...asked, press('펜 녹화'), running(1200), press('다음'), press('다음'), press('다음'), running(61999)]);
    expect(ops(seen)).toEqual(['start', 'step 1', 'step 2', 'step 3']);
    expect(last(shown(seen))).toBe('펜 녹화 중 | 3/3 \'가구 도면\'을 손날 떼고 한 번, 붙이고 한 번 | 다음 | 멈춤 | 61초');
  });

  it('쓰기를 끝내도 녹화하는 동안에는 보인다', async () => {
    const seen = await run([...asked, press('펜 녹화'), editing(false), running(1000), stopped(0)]);
    expect(shown(seen).map(Boolean)).toEqual([false, true, true, true, true, false]);
  });

  it('멈추라고 했는데 앱이 답하지 않으면 열다섯 초 뒤에 기다리지 않는다', async () => {
    const seen = await run([...recorded, wait(14000), press('멈춤'), wait(14999), wait(1), wait(20000)]);
    expect(shown(seen).map((text) => text?.includes('정리하는 중'))).toEqual([undefined, false, false, false, true, true, true, true, false, false]);
    expect(ops(seen).filter((op) => op === 'stop')).toHaveLength(2);
  });

  it('앱이 스스로 멈추면 까닭을 보인다', async () => {
    for (const [why, text] of [['time', '시간이 다 돼서 멈췄어요'], ['full', '기록이 가득 차서 멈췄어요'], ['user', '펜 녹화']] as const) {
      const seen = await run([...asked, press('펜 녹화'), running(1200), stopped(0, why), stopped(0, why)]);
      expect(last(shown(seen))).toContain(text);
    }
  });

  it('녹화하는 중에는 새로 시작하지 않는다', async () => {
    const twice: Step = () => { const start = need(document, '.pp-rec button'); start.click(); start.click(); };
    const pressAll: Step = () => document.querySelectorAll<HTMLButtonElement>('.pp-rec button').forEach((node) => node.click());
    expect(ops(await run([...asked, twice]))).toEqual(['start', 'step 1']);
    expect(ops(await run([...asked, stopped(0), pressAll]))).toEqual(['start', 'step 1', 'step 2', 'stop']);
  });
});

describe('보내기', () => {
  it('조각을 하나씩 받아 보내고 다 보내면 앱의 것을 지운다', async () => {
    const seen = await run([...recorded, stopped(2), chunk(0), chunk(1), stopped(2), press('펜 녹화')], [YES, OK, OK]);
    expect(ops(seen)).toEqual(['start', 'step 1', 'stop', 'pull 0', 'pull 1', 'drop', 'start', 'step 1']);
    expect(shown(seen).slice(5, 9)).toEqual(['보내는 중 1/2', '보내는 중 2/2', '펜 녹화 | 다 보냈어요', '펜 녹화 | 다 보냈어요']);
    expect(sent(seen).map(({ url, body }) => [url, body])).toEqual([0, 1].map((seq) => ['/api/production/pen-rec', { sid: SID, seq, total: 2, rows: 5, dev: 'tablet', gz: `조각${seq}` }]));
  });

  it('기다리지 않는 조각과 다른 녹화의 조각은 버린다', async () => {
    const seen = await run([...recorded, stopped(1), chunk(4), chunk(0, { sid: 'zzz999zzz999' }), chunk(0, { gz: 5 }), running(5), stopped(1), chunk(0, { rows: 'x' }), chunk(0)], [YES, OK]);
    expect(sent(seen).map(({ body }) => body.rows)).toEqual([0]);
  });

  it('조각이 오지 않으면 세 번까지 부탁하고, 다시 보내기로 이어 보낸다', async () => {
    const seen = await run([...recorded, stopped(2), chunk(0), wait(7999), wait(1), wait(599), wait(1), wait(8000), wait(1200), wait(8000), wait(9000), stopped(2), press('다시 보내기'), chunk(1)], [YES, OK, OK]);
    expect(ops(seen).slice(3)).toEqual(['pull 0', 'pull 1', 'pull 1', 'pull 1', 'pull 1', 'drop']);
    expect(shown(seen)).toContain('펜 녹화 | 못 보냈어요 | 다시 보내기');
    expect(last(shown(seen))).toBe('펜 녹화 | 다 보냈어요');
  });

  it('서버가 거절하면 까닭을 보이고 되풀이하지 않는다', async () => {
    for (const [status, why] of [[400, '내용이 맞지 않아요'], [403, '권한이 없어요'], [413, '너무 커요']] as const) {
      const seen = await run([...recorded, stopped(1), chunk(0), wait(9000)], [YES, refuse(status)]);
      expect(last(shown(seen))).toBe(`펜 녹화 | 못 보냈어요 (${why}) | 다시 보내기`);
      expect(sent(seen)).toHaveLength(1);
    }
  });

  it('끊기거나 답을 읽지 못하면 다시 보내 본다', async () => {
    const seen = await run([...recorded, stopped(1), chunk(0), wait(600), chunk(0), wait(1200), chunk(0)], [YES, 'cut', 'odd', { status: 200, body: { success: false } }]);
    expect(sent(seen)).toHaveLength(3);
    expect(last(shown(seen))).toBe('펜 녹화 | 못 보냈어요 | 다시 보내기');
  });

  it('앱에 남은 녹화가 없으면 그렇다고 알리고 다시 보내기를 두지 않는다', async () => {
    const seen = await run([...recorded, stopped(1), rec('err', { code: 'no_chunk' }), wait(600), rec('err'), wait(1200), rec('err'), rec('err')]);
    expect(last(shown(seen))).toBe('펜 녹화 | 앱에 남은 녹화가 없어요');
    expect(ops(seen).filter((op) => op === 'pull 0')).toHaveLength(3);
  });

  it('보안 표를 함께 보내고, 모르는 글은 흘려듣는다', async () => {
    const token = (): void => { old.fomsCsrfToken = () => '표'; };
    const steps = [...recorded, rec('what'), rec('state', { on: false, sid: '틀림', chunks: 1 }), chunk(0)];
    const seen = await same({ noBoard: true, answers: [YES, OK], steps, before: token });
    expect(requests(seen).map(({ headers }) => headers['X-CSRFToken'])).toEqual(['표', '표']);
    expect(vi.isFakeTimers()).toBe(false);
  });
});

it('띠를 붙이는 단추가 없는 새 화면에서도 띠가 나온다', async () => {
  const seen = await play('new', { noBoard: true, answers: [YES], steps: [() => need(document, '[data-pp-pen-rec]').remove(), ...asked] });
  expect(last(shown(seen))).toBe('펜 녹화');
});
