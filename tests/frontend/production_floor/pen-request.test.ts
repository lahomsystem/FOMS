/** 크게 보기에서 도면팀에 수정을 요청하는 일을 옛 `drawing-request` 와 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import type { Log } from './browser';
import { type Answer, type Seen, type Step, click, key, ok, refuse, sentOf, together, wait } from './home-screen';
import { SLOW, hangOnce } from './lost-answer';
import {
  CLOSE, REQUEST, SEND, WITH_CALLERS, box, card, errorText, files, mark, pick, reason, request, setConfig, view, windowOpen,
} from './request-scene';

const BLOCK = { kind: 'fix', text: '도면 고치는 중', why: '도면팀이 고치고 있어요.' };
const sent = (order: number, ...numbers: number[]): Answer => ok({
  keys: numbers.map((no) => `orders/${order}/drawing/${no}.png`), block: BLOCK, request: { numbers },
});
const photo = (name: string): Answer => ok({ file: { key: `키/${name}`, filename: name } });
const URL_1 = '/api/orders/1/production/drawing-request';

const keysOf = ({ log }: Seen): unknown[] => log.filter(([kind]) => kind === 'fetch')
  .map(([, , init]) => (init as { headers?: Record<string, string> }).headers?.['Idempotency-Key']);
const noErrors = ({ log }: Seen): void => { expect(log.filter(([kind]) => kind === 'error')).toEqual([]); };
const status = (): string => need(document, '[data-foms-home-status]').textContent;
const behind = ({ log }: Seen): boolean[] => log.filter(([kind]) => kind === 'behind').map(([, list]) => (list as boolean[]).some(Boolean));
const thumbs = (): string[] => Array.from(box('thumbs').children, (cell) => `${cell.className}|${cell.textContent}`);
/** 요청 하나를 채워 보내기 직전까지. */
const ready = (spot = '1/3'): Step[] => [view(spot), REQUEST, reason('문이 안 맞아요')];
const unseen = (): string => need(document, '[data-pp-unseen-text]').textContent;

describe('요청 창 여닫기', () => {
  it('보던 도면을 골라 두고 첫 도면에 초점을 둔다', async () => {
    const seen = await request([view('1/2'), REQUEST]);
    expect(need(document, '.pp-rq__pick.is-on').textContent).toBe('도면 2');
    expect(box('who').textContent).toMatch(/ #1$/);
    expect(document.activeElement).toBe(box('no="1"'));
    expect(behind(seen)).toEqual([false, true]);
    noErrors(seen);
  });

  it('고를 도면이 하나면 보던 도면이 아니어도 골라 둔다', async () => {
    await request([view('1/2'), REQUEST], { before: () => mark('1/2').setAttribute('data-pp-req-opts', '[{"no": 3, "sheet_id": "s1-3"}]') });
    expect(need(document, '.pp-rq__pick.is-on').textContent).toBe('도면 3');
  });

  it('보던 도면을 요청할 수 없거나 적힌 값이 깨졌으면 고르지 않은 채 연다', async () => {
    await request([view('1/2'), REQUEST, SEND], { before: () => mark('1/2').setAttribute('data-pp-req-opts', '[{"no": 1}, {"no": 3}]') });
    expect(errorText()).toBe('수정할 도면을 골라 주세요.');
    await request([view('1/2'), REQUEST], { before: () => mark('1/2').setAttribute('data-pp-req-opts', '[{') });
    expect(box('picks').children).toHaveLength(0);
    expect(windowOpen()).toBe(true);
  });

  it('누른 도면 한 장만 골라지고 다시 눌러도 풀리지 않는다', async () => {
    await request([view('1/2'), REQUEST, pick(3), pick(3)]);
    expect(Array.from(document.querySelectorAll('.pp-rq__pick.is-on'), (node) => node.textContent)).toEqual(['도면 3']);
  });

  it('닫으면 연 단추로 초점이 돌아가고 뒤 화면이 풀린다', async () => {
    const seen = await request([view('1/2'), REQUEST, CLOSE, REQUEST, click('[data-pp-rq]')]);
    expect(document.activeElement).toBe(need(document, '[data-pp-v-req]'));
    expect(behind(seen)).toEqual([false, true, false, true, false]);
  });

  it('그 전부터 막혀 있던 화면은 닫아도 막아 둔다', async () => {
    const locked = (): void => { (need(document, '[data-pp-rq]').parentElement?.firstElementChild as HTMLElement).inert = true; };
    const seen = await request([view('1/2'), REQUEST, CLOSE], { before: locked });
    expect(behind(seen)).toEqual([true, true, true]);
    expect((need(document, '[data-pp-rq]').parentElement?.firstElementChild as HTMLElement).inert).toBe(true);
  });

  it('Esc 는 요청 창만 닫고 크게 보기는 남긴다', async () => {
    const seen = await request([view('1/2'), REQUEST, key('Tab', '[data-pp-rq-note]'), key('Escape', '[data-pp-rq-note]')]);
    expect(windowOpen()).toBe(false);
    expect(need(document, '[data-pp-viewer]').hidden).toBe(false);
    expect(seen.log.filter(([kind, type]) => kind === 'reached' && type === 'keydown')).toHaveLength(1);
  });

  it('그사이 도면이 막혔으면 열지 않고 단추를 숨긴다', async () => {
    await request([view('1/2'), () => { mark('1/2').hidden = true; }, REQUEST]);
    expect(windowOpen()).toBe(false);
    expect(need(document, '[data-pp-v-req]').hidden).toBe(true);
  });

  it('다시 열면 적은 것과 사진이 비어 있다', async () => {
    await request([...ready(), files('가.png'), CLOSE, REQUEST], { answers: [photo('가.jpg')] });
    expect((box('note') as HTMLTextAreaElement).value).toBe('');
    expect(thumbs()).toEqual([]);
  });

  it('요청 창이 없는 화면에서는 아무것도 하지 않는다', async () => {
    noErrors(await request([view('1/2'), REQUEST], { page: 'board-lead', before: () => {
      const holder = need(document, '[data-pp-rq]');
      holder.removeAttribute('data-pp-rq');
      const next = document.createElement('i');
      next.setAttribute('data-pp-rq', '');
      document.body.append(next);
    } }));
  });

  it('영어 화면에서도 같은 차례로 열고 보낸다', async () => {
    const seen = await request([view('1/3'), REQUEST, reason('door'), SEND], { page: 'board-english', answers: [sent(1, 3)] });
    expect(sentOf(seen)).toHaveLength(1);
    noErrors(seen);
  });
});

describe('사진', () => {
  it('고르는 즉시 줄여서 한 장씩 올리고 받은 열쇠를 함께 보낸다', async () => {
    const waiting: string[][] = [];
    const seen = await request([
      ...ready(), together(files('가.png', '나.png'), () => { waiting.push(thumbs()); }), SEND,
    ], { answers: [photo('가.jpg'), photo('나.jpg'), sent(1, 3)] });
    expect(waiting.pop()).toEqual(['pp-rq__thumb is-wait|가.png', 'pp-rq__thumb is-wait|나.png']);
    expect(seen.log).toContainEqual(['shrink', '가.png', { quality: 0.8, pngToJpeg: true }]);
    expect(sentOf(seen)).toEqual([
      ['POST', `${URL_1}/photo`, [['file', '작은 가.png']]],
      ['POST', `${URL_1}/photo`, [['file', '작은 나.png']]],
      ['POST', URL_1, {
        targets: [{ sheet_id: 's1-3' }], note: '문이 안 맞아요',
        photos: [{ key: '키/가.jpg', filename: '가.jpg' }, { key: '키/나.jpg', filename: '나.jpg' }],
      }],
    ]);
  });

  it('줄이는 스크립트가 없거나 줄이지 못하면 원본을 올린다', async () => {
    const plain = await request([...ready(), files('가.png')], { noShrink: true, answers: [photo('가.jpg')] });
    expect(sentOf(plain)[0]).toEqual(['POST', `${URL_1}/photo`, [['file', '가.png']]]);
    const broken = await request([...ready(), files('깨진.png')], { answers: [photo('가.jpg')] });
    expect(sentOf(broken)[0]).toEqual(['POST', `${URL_1}/photo`, [['file', '깨진.png']]]);
  });

  it('올리는 동안에는 보내지 않는다', async () => {
    const seen = await request([...ready(), together(files('가.png'), SEND)], { answers: [photo('가.jpg')] });
    expect(sentOf(seen)).toHaveLength(1);
    expect((box('send') as HTMLButtonElement).disabled).toBe(false);
  });

  it('네 장은 받지 않고, 고르지 않으면 그대로 둔다', async () => {
    const seen = await request([...ready(), files('가', '나', '다', '라'), files()]);
    expect(errorText()).toBe('사진은 3장까지 올릴 수 있어요.');
    expect(sentOf(seen)).toEqual([]);
  });

  it('못 올린 사진만 빼고 까닭을 알린다. 너무 큰 사진을 먼저 알린다', async () => {
    await request([...ready(), files('가', '나', '다')], { answers: ['cut', photo('나.jpg'), [413, '<html>']] });
    expect(errorText()).toBe('사진이 너무 커요. 크기를 줄여 올려 주세요.');
    expect(thumbs()).toEqual(['pp-rq__thumb|나.jpg']);
    for (const answer of [refuse(), [200, '<html>'], ok({}), [200, { success: true }], 'cut'] as Answer[]) {
      await request([...ready(), files('가')], { answers: [answer] });
      expect(errorText()).toBe('사진을 다시 올려 주세요.');
      expect(thumbs()).toEqual([]);
    }
  });

  it('사진 답이 없으면 1분 뒤에 그 사진을 빼고 보낼 수 있게 한다', async () => {
    await request([...ready(), files('가', '나'), wait(60_000)], { before: hangOnce, answers: [photo('나.jpg')] });
    expect([errorText(), thumbs(), (box('send') as HTMLButtonElement).disabled]).toEqual([SLOW, ['pp-rq__thumb|나.jpg'], false]);
  });

  it('다시 고르면 앞 사진을 바꿔 넣는다', async () => {
    await request([...ready(), files('가', '나'), files('다')], { answers: [photo('가.jpg'), photo('나.jpg'), photo('다.jpg')] });
    expect(thumbs()).toEqual(['pp-rq__thumb|다.jpg']);
  });

  it('올리는 사이 다시 고르면 옛것처럼 앞 사진의 답도 새 자리에 들어간다', async () => {
    const seen = await request([...ready(), together(files('가'), files('나'))], { answers: [photo('가.jpg'), photo('나.jpg')] });
    expect(sentOf(seen)).toHaveLength(2);
    expect(thumbs()).toEqual(['pp-rq__thumb|나.jpg']);
    expect((box('send') as HTMLButtonElement).disabled).toBe(false);
  });

  it('올리는 사이 창을 닫으면 답을 버린다', async () => {
    await request([...ready(), together(files('가'), CLOSE, REQUEST)], { answers: ['cut'] });
    expect(errorText()).toBe('');
    expect(thumbs()).toEqual([]);
  });

  it('[사진 올리기]는 파일 고르기를 연다', async () => {
    let opened = 0;
    await request([view('1/2'), REQUEST, click('[data-pp-rq-add]')], {
      before: () => { opened = 0; box('file').addEventListener('click', () => { opened += 1; }); },
    });
    expect(opened).toBe(1);
  });
});

describe('보내기', () => {
  it('사유가 비었으면 보내지 않고 사유 칸으로 간다', async () => {
    const seen = await request([view('1/2'), REQUEST, reason('  \n '), SEND]);
    expect(errorText()).toBe('사유를 적어 주세요.');
    expect(document.activeElement).toBe(box('note'));
    expect(sentOf(seen)).toEqual([]);
  });

  it('보내면 창을 닫고 그 카드를 도면 고치는 중으로 바꾼다', async () => {
    for (const swap of [undefined, WITH_CALLERS]) {
      const seen = await request([...ready(), SEND], { answers: [sent(1, 3)], ...swap && { swap } });
      expect(windowOpen()).toBe(false);
      expect(status()).toBe('도면팀에 수정 요청을 보냈어요.');
      expect(card('1/3').getAttribute('data-pp-block')).toBe('fix');
      expect(card('1/3').textContent).toContain('도면 고치는 중');
      expect(mark('1/3').hidden).toBe(true);
      expect(JSON.parse(mark('1/2').getAttribute('data-pp-req-opts') ?? '')).toHaveLength(2);
      expect(mark('2/1').hidden).toBe(false);
      expect(unseen()).toBe('안 본 도면 3장');
      expect(need(document, '[data-pp-v-req]').hidden).toBe(true);
      expect(behind(seen).pop()).toBe(true);
      noErrors(seen);
    }
  });

  it('안 본 도면이 한 장 남으면 모두를 빼고, 다 없어지면 단추를 숨긴다', async () => {
    const few = (count: number, basic?: null) => (): void => {
      need(document, '[data-pp-unseen-text]').setAttribute('data-pp-unseen-text', String(count));
      need(document, '[data-pp-act="bulk"] [data-pp-count]').textContent = String(count);
      if (basic === null) setConfig({ basic });
    };
    await request([...ready(), SEND], { answers: [sent(1, 3)], before: few(2) });
    expect(need(document, '[data-pp-all]').hidden).toBe(true);
    for (const basic of [undefined, null] as const) {
      await request([...ready(), SEND], { answers: [sent(1, 3)], before: few(1, basic) });
      expect(need(document, '[data-pp-act="bulk"]').hidden).toBe(true);
      expect(unseen()).toBe('안 본 도면 없어요');
    }
  });

  it('이미 손댄 도면은 안 본 장수에서 빼지 않는다', async () => {
    await request([...ready('1/2'), SEND], { answers: [sent(1, 2)] });
    expect(card('1/2').getAttribute('data-pp-block')).toBe('fix');
    expect(unseen()).toBe('안 본 도면 4장');
  });

  it('도면 번호표가 없으면 열쇠로 보낸다', async () => {
    const byKey = (): void => mark('1/3').setAttribute('data-pp-req-opts', '[{"no": 3, "key": "열쇠"}]');
    const seen = await request([...ready(), SEND], { answers: [ok({})], before: byKey });
    expect(sentOf(seen)[0]).toMatchObject(['POST', URL_1, { targets: [{ key: '열쇠' }] }]);
    expect(windowOpen()).toBe(false);
    expect(card('1/3').hasAttribute('data-pp-block')).toBe(false);
  });

  it('같은 내용은 같은 열쇠로, 바꾼 내용은 새 열쇠로 다시 보낸다', async () => {
    const seen = await request([...ready(), SEND, SEND, reason('경첩이 없어요'), SEND], { answers: ['cut', refuse(), refuse()] });
    const [first, second, third] = keysOf(seen);
    expect(first).toBeTruthy();
    expect(second).toBe(first);
    expect(third).not.toBe(first);
  });

  it('randomUUID 가 없는 브라우저에서도 같은 꼴의 열쇠를 만든다', async () => {
    const seen = await request([...ready(), SEND], {
      answers: [sent(1, 3)], before: () => { Object.defineProperty(crypto, 'randomUUID', { configurable: true, value: undefined }); },
    });
    Reflect.deleteProperty(crypto, 'randomUUID');
    expect(keysOf(seen)[0]).toMatch(/^rq-[0-9a-z]+-[0-9a-z]+$/);
  });

  it('거절하면 서버 글을, 글이 없으면 다시 눌러 달라는 글을 창에 남긴다', async () => {
    const offline = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
    const cases: [Answer, string][] = [
      [refuse('이미 요청했어요.'), '이미 요청했어요.'], [[400, { success: false, message: '사유가 길어요.' }], '사유가 길어요.'],
      [[409, { success: false, error: '먼저', message: '나중' }], '먼저'],
      [[500, {}], offline], [[502, '<html>'], offline], ['cut', offline],
    ];
    for (const [answer, text] of cases) {
      await request([...ready(), SEND], { answers: [answer] });
      expect(errorText()).toBe(text);
      expect(windowOpen()).toBe(true);
      expect((box('send') as HTMLButtonElement).disabled).toBe(false);
    }
  });

  it('보내는 동안에는 두 번 보내지도 닫히지도 않는다', async () => {
    const seen = await request([...ready(), together(SEND, SEND, CLOSE, key('Escape', '[data-pp-rq-note]'))], { answers: [refuse()] });
    expect(sentOf(seen)).toHaveLength(1);
    expect(windowOpen()).toBe(true);
  });

  it('답이 없으면 20초 뒤에 풀리고, 다시 보내면 같은 열쇠라 한 건이다', async () => {
    const seen = await request([...ready(), SEND, wait(20_000), SEND], { before: hangOnce, answers: [sent(1, 3)] });
    const waited = seen.shots.slice(-2)[0]?.[1];
    expect(waited?.html).toContain(SLOW);
    const keys = keysOf(seen);
    expect([keys.length, keys[0] === keys[1]]).toEqual([2, true]);
    expect([windowOpen(), status()]).toEqual([false, '도면팀에 수정 요청을 보냈어요.']);
  });

  it('요청을 끊지 못하는 브라우저에서도 20초 뒤에 풀린다', async () => {
    const noAbort = (log: Log): void => { vi.stubGlobal('AbortController', undefined); hangOnce(log); };
    await request([...ready(), SEND, wait(20_000)], { before: noAbort });
    expect([errorText(), (box('send') as HTMLButtonElement).disabled]).toEqual([SLOW, false]);
  });

  it('답이 없어 못 보냈으면 창을 닫을 수 있다', async () => {
    await request([...ready(), SEND, wait(20_000), CLOSE], { before: hangOnce });
    expect(windowOpen()).toBe(false);
  });

  it('보내는 사이 사진을 고르면 옛것처럼 창을 닫을 수 있다', async () => {
    const seen = await request([...ready(), together(SEND, files('가'), CLOSE)], { answers: [sent(1, 3), photo('가.jpg')] });
    expect(sentOf(seen)).toHaveLength(2);
    expect(windowOpen()).toBe(false);
    expect(status()).toBe('');
  });

  it('보낸 뒤 화면을 고치다 멈춰도 창은 닫힌 채로 둔다', async () => {
    const seen = await request([...ready(), SEND], { answers: [ok({ keys: 3, block: BLOCK, request: { numbers: 3 } })] });
    expect(windowOpen()).toBe(false);
    expect(status()).toBe('');
    expect((seen.log as Log).filter(([kind]) => kind === 'warn').length).toBeGreaterThan(0);
  });
});
