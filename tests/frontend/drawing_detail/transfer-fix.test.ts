/** 생산으로 넘어간 주문의 전달 창. 비교 칸 · 보내는 함수(옛것과 새것)와 맞물려 눌러 본다. */
import { describe, expect, it } from 'vitest';
import { isShown, need, textOf } from '../support/screen';
import { cut, json, page } from '../support/server';
import { file } from './card-screen';
import { hung } from './document';
import { type CardScreen, placeRow, planned, sameCards, setMode, sheetBox, tick, transferModal, upload } from './transfer-screen';

const SCRIPTS = ['drawing/drawing-fix-send', 'drawing/transfer-compare', 'drawing/workbench-transfer-fix'];
const MODAL = '#dwTransferModal';
const MODE = '#dw-transfer-mode';
const NOTE_MSG = '공장에 남길 메모를 적어 주세요.';
const HOTFIX = '생산·시공 단계라 영업 확인 없이 바로 최종 도면이 되고 생산팀에 알림이 갑니다. 전달 취소로 되돌릴 수 없습니다.';
const WARN = { text: '도면 1은 이미 만들고 있어요.', line: '재단 완료', ident: 'sheet:s1' };
const NOTE = '#dw-transfer-note';
const CHANGED = '[data-dfx-changed]';

type Verdict = { ok: boolean; ack: { idents: string[]; orderMade: boolean } };

interface Fix {
  active(): boolean;
  check(note?: string | null): string;
  confirmSend(oldText: string, extra?: string): Promise<Verdict>;
  send(url: string, payload: object): Promise<object>;
}

const fix = (): Fix => hung.FomsWorkbenchFix as Fix;

/** 전달 창을 열고 새 도면 한 장을 고른 장면. 그때 나가는 미리 보기 하나에는 `first` 로 답한다. */
const opened = <T>(scene: (screen: CardScreen) => Promise<T>, first: object | null = {}, html = transferModal()): Promise<T> => sameCards(async (screen) => {
  document.body.innerHTML = html;
  await screen.run(...SCRIPTS);
  screen.replies.push(planned(first));
  await screen.fire(MODAL, 'show.bs.modal');
  await screen.later(0);
  await upload(screen, file('a.pdf'));
  await screen.later(200);
  return scene(screen);
});

const queries = (screen: CardScreen): string[] => screen.sent().map(([url]) => decodeURIComponent(String(url).split('?')[1] ?? ''));
const lastQuery = (screen: CardScreen): string | undefined => queries(screen).slice(-1)[0];

async function note(screen: CardScreen, text: string): Promise<void> {
  need<HTMLTextAreaElement>(document, NOTE).value = text;
  await screen.fire(NOTE, 'input');
}

/** [전달하기]가 부르듯 부르고, 돌려받은 것을 적는다. */
async function asks(screen: CardScreen, work: Promise<unknown>, button?: string): Promise<unknown> {
  await screen.fire('body', 'any');
  if (button) await screen.press(button);
  const read = await work;
  screen.log.push(['돌려받는다', read]);
  return read;
}

describe('바뀐 도면 미리 보기', () => {
  it('고른 것을 한 번만 보내 셈하고 줄에 적는다', async () => {
    await opened(async (screen) => {
      expect(screen.sent()).toEqual([[
        '/api/orders/77/drawing/fix/progress?pick=NEW&mode=APPEND', { credentials: 'same-origin', headers: { Accept: 'application/json' }, body: undefined },
      ]]);
      expect(textOf(document, CHANGED)).toBe('바뀐 도면: 도면 1');
      expect(need(document, CHANGED).hidden).toBe(false);
    }, { changed_line: '바뀐 도면: 도면 1' });
  });

  it('이어서 고르면 멈춘 뒤에 한 번만 셈한다', async () => {
    await opened(async (screen) => {
      tick(sheetBox('s2'));
      await screen.fire(sheetBox('s2'), 'change');
      await screen.later(199);
      tick(sheetBox('s9'));
      await screen.fire(sheetBox('s9'), 'change');
      await screen.later(199);
      expect(screen.sent()).toHaveLength(1);
      screen.replies.push(planned({ changed_line: '둘' }));
      await screen.later(1);
      // 같은 시트의 옛 도면이 있는 s2 는 서버가 저절로 놓으므로 자리를 적지 않는다.
      expect(queries(screen)[1]).toBe('sheet=s2&sheet=s9&sheetpick=s9:NEW&pick=NEW&mode=APPEND');
      expect(textOf(document, CHANGED)).toBe('둘');
    });
  });

  it.each([
    ['APPEND', 'RETURNED', 'pick=NEW&mode=APPEND&retransfer=1'],
    ['REPLACE', 'CONFIRMED', 'pick=k/d2.png&mode=REPLACE&retransfer=1'],
    ['REPLACE_ALL', 'CONFIRMED', 'pick=k/d2.png&mode=REPLACE_ALL&retransfer=1'],
  ])('%s · %s 로 셈한다', async (mode, status, query) => {
    await opened(async (screen) => {
      setMode(mode);
      screen.replies.push(planned({}));
      await screen.fire(MODE, 'change');
      if (mode !== 'APPEND') await placeRow(screen, 1, 'k/d2.png');
      await screen.later(200);
      expect(lastQuery(screen)).toBe(query);
    }, {}, transferModal({ drawing_status: status }));
  });

  it.each(['KEEP', ''])('새로 보내는 도면이 없거나 모드를 고르기 전(%s)이면 셈하지 않고 줄을 감춘다', async (mode) => {
    await opened(async (screen) => {
      setMode(mode);
      await screen.fire(MODE, 'change');
      await screen.later(500);
      expect(screen.sent()).toHaveLength(1);
      expect(need(document, CHANGED).hidden).toBe(true);
    }, { changed_line: '바뀐 도면' });
  });

  it.each([
    ['인터넷이 끊겼다', () => cut()],
    ['JSON 이 아니다', page(502)],
    ['거절했다', json({ success: false, error: '권한이 없어요' }, 403)],
    ['셈이 없다', planned(null)],
  ])('미리 보기를 받지 못하면 줄을 감춘다: %s', async (_, answer) => {
    await opened(async (screen) => {
      setMode('REPLACE');
      screen.replies.push(answer);
      await screen.fire(MODE, 'change');
      await screen.later(200);
      expect(need(document, CHANGED).hidden).toBe(true);
    }, { changed_line: '앞서 적은 줄' });
  });
});

describe('메모', () => {
  it.each([undefined, null, '', '  \n'])('비었으면 막고 칸을 빨갛게 한다: %j', async (text) => {
    await opened(async (screen) => {
      expect(fix().check(text)).toBe(NOTE_MSG);
      screen.look('막혔다');
      expect(need(document, '[data-dfx-note-error]').hidden).toBe(false);
      expect(need(document, NOTE).classList.contains('dfx-note-invalid')).toBe(true);
      await note(screen, '   ');
      expect(need(document, '[data-dfx-note-error]').hidden).toBe(false);
      await note(screen, '손잡이를 바꿨어요');
      expect(need(document, '[data-dfx-note-error]').hidden).toBe(true);
      expect(need(document, NOTE).classList.contains('dfx-note-invalid')).toBe(false);
      expect(isShown(document, NOTE)).toBe(true);
    });
  });

  it('다른 칸에 적는 것으로는 풀리지 않는다', async () => {
    await opened(async (screen) => {
      document.body.insertAdjacentHTML('beforeend', '<textarea id="other">글</textarea>');
      fix().check('');
      await screen.fire('#other', 'input');
      expect(need(document, '[data-dfx-note-error]').hidden).toBe(false);
    });
  });
});

describe('보내기 전에 묻기', () => {
  const OLD = '정말 보낼까요?';
  const EXTRA = '도면 2 는 바뀌지 않고 남아요.';
  const YES: Verdict = { ok: true, ack: { idents: [], orderMade: false } };
  const NO: Verdict = { ok: false, ack: { idents: [], orderMade: false } };

  it.each([
    ['바뀐 도면이 있다', planned({ changed_line: '바뀐 도면: 도면 1' }), undefined, `바뀐 도면: 도면 1\n\n${HOTFIX}`],
    ['바뀐 도면이 없다', planned({}), undefined, HOTFIX],
    ['미리 보기를 못 받았다', planned(null), undefined, OLD],
    ['남는 도면이 있다', planned({ changed_line: '바뀐 도면: 도면 1' }), EXTRA, `바뀐 도면: 도면 1\n\n${HOTFIX}\n\n${EXTRA}`],
    ['남는 도면이 있고 미리 보기를 못 받았다', planned(null), EXTRA, OLD],
  ])('브라우저 확인 창으로 묻는다: %s', async (_, answer, extra, text) => {
    for (const agrees of [true, false]) {
      await opened(async (screen) => {
        screen.agrees = agrees;
        screen.replies.push(answer);
        expect(await asks(screen, fix().confirmSend(OLD, extra))).toEqual(agrees ? YES : NO);
        expect(screen.log).toContainEqual(['묻는다', text]);
        expect(screen.count('묻는다')).toBe(1);
        expect(lastQuery(screen)).toBe('pick=NEW&mode=APPEND');
      });
    }
  });

  it.each([undefined, EXTRA])('서버가 거절할 것이면 묻지 않는다: %s', async (extra) => {
    await opened(async (screen) => {
      screen.replies.push(planned({ error: '바꿀 도면이 없어요', warnings: [WARN] }));
      expect(await asks(screen, fix().confirmSend(OLD, extra))).toEqual(YES);
      expect(screen.count('묻는다')).toBe(0);
    });
  });

  it.each([[undefined, HOTFIX], [EXTRA, `${HOTFIX}\n\n${EXTRA}`]])('이미 만든 도면이면 전달 창 안에 확인 창을 띄운다: %s', async (extra, text) => {
    for (const [button, verdict] of [
      ['dialog .dfx-btn--go', { ok: true, ack: { idents: ['sheet:s1'], orderMade: true } }], ['dialog .dfx-btn--cancel', NO],
    ] as const) {
      await opened(async (screen) => {
        screen.replies.push(planned({ warnings: [WARN, { text: '시공을 기다려요.', order_made: true }] }));
        const work = fix().confirmSend(OLD, extra);
        await screen.fire('body', 'any');
        expect(document.querySelector(`${MODAL} dialog .dfx-dialog__note`)?.textContent).toBe(text);
        expect(await asks(screen, work, button)).toEqual(verdict);
        expect(document.querySelector('dialog')).toBeNull();
      });
    }
  });
});

describe('보내기', () => {
  const SEND = '/api/orders/77/drawing/transfer';

  it('서버가 되물으면 창으로 묻고, 알고도 보낸다고 적어 다시 보낸다', async () => {
    await opened(async (screen) => {
      screen.replies.push(json({ success: false, data: { code: 'WORKED_DRAWING', warnings: [WARN] } }, 409), json({ success: true }));
      const work = fix().send(SEND, { note: '메모' });
      await screen.fire('body', 'any');
      expect(document.querySelector(`${MODAL} dialog`)).not.toBeNull();
      expect(await asks(screen, work, 'dialog .dfx-btn--go')).toEqual({ success: true });
      expect(screen.sent().slice(1).map(([url, options]) => [url, JSON.parse((options as { body: string }).body)])).toEqual([
        [SEND, { note: '메모' }], [SEND, { note: '메모', ack_worked: ['sheet:s1'], ack_order_made: false }],
      ]);
    });
  });

  it('인터넷이 끊기면 부른 쪽에 알린다', async () => {
    await opened(async (screen) => {
      const failed = await fix().send(SEND, {}).catch((error: Error) => error.message);
      screen.log.push(failed);
      expect(failed).toBe('Failed to fetch');
    });
  });
});

describe('화면을 갈아 끼울 때', () => {
  it('다시 실어도 한 번만 셈하고, 먼저 내놓은 이름을 그대로 쓴다', async () => {
    await opened(async (screen) => {
      const before = fix();
      document.body.innerHTML = transferModal({ order_id: 78 });
      await screen.run(...SCRIPTS);
      expect(fix()).toBe(before);
      screen.replies.push(planned({ changed_line: '새 주문' }));
      await screen.fire(MODAL, 'show.bs.modal');
      await upload(screen, file('b.pdf'));
      await screen.later(200);
      expect(screen.sent().map(([url]) => String(url).split('?')[0])).toEqual([
        '/api/orders/77/drawing/fix/progress', '/api/orders/78/drawing/fix/progress',
      ]);
      expect(textOf(document, CHANGED)).toBe('새 주문');
    });
  });

  it.each([
    ['생산 전이라 줄이 없다', transferModal().replace(/<div class="dfx-changed"[^>]*><\/div>/, ''), SCRIPTS],
    ['보내는 스크립트가 없다', transferModal(), SCRIPTS.slice(1)],
    ['비교 칸이 없다', transferModal(), [SCRIPTS[0] ?? '', SCRIPTS[2] ?? '']],
    ['창이 없다', '<select id="dw-transfer-mode"></select>', SCRIPTS],
  ])('쉰다: %s', async (_, html, scripts) => {
    await sameCards(async (screen) => {
      document.body.innerHTML = html;
      await screen.run(...scripts);
      expect(fix().active()).toBe(false);
      await screen.fire(MODE, 'change');
      await screen.later(500);
      expect(document.querySelector(CHANGED)?.textContent ?? '').toBe('');
    });
  });
});
