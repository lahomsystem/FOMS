/** 생산으로 넘어간 주문의 전달 창. 옛 스크립트와 새 엔트리를 같은 창에서 눌러 견준다. */
import { describe, expect, it } from 'vitest';
import { isShown, need, textOf } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import { file } from './card-screen';
import { hung } from './document';
import {
  type CardScreen, chip, chipRows, configText, planned, sameCards, setMode, sheetBox, THREE, tick, transferModal, upload,
} from './transfer-screen';

const FIX = 'drawing/workbench-transfer-fix';
const BASE = ['drawing/drawing-fix-send', 'drawing/drawing-fix-picks'];
const MODAL = '#dwTransferModal';
const MODE = '#dw-transfer-mode';
const NOTE_MSG = '공장에 남길 메모를 적어 주세요.';
const PICK_MSG = '바꿀 도면을 골라 주세요.';
const HOTFIX = '생산·시공 단계라 영업 확인 없이 바로 최종 도면이 되고 생산팀에 알림이 갑니다. 전달 취소로 되돌릴 수 없습니다.';
const WARN = { text: '도면 1은 이미 만들고 있어요.', line: '재단 완료', ident: 'sheet:s1' };
const NOTE = '#dw-transfer-note';
const A = file('a.pdf');
const B = file('b.png');
const C = file('c.pdf');

type Verdict = { ok: boolean; ack: { idents: string[]; orderMade: boolean } };

interface Fix {
  active(): boolean;
  check(note?: string | null): string;
  confirmSend(oldText: string, extra?: string): Promise<Verdict>;
  attachPicks(created: object[], originals: File[]): object[];
  picked(): string[];
  send(url: string, payload: object): Promise<object>;
  refresh(): void;
}

const fix = (): Fix => hung.FomsWorkbenchFix as Fix;

/** 전달 창을 열어 둔 장면. 창을 열며 나가는 미리 보기 하나에는 `first` 로 답한다. */
const opened = <T>(scene: (screen: CardScreen) => Promise<T>, first: object | null = {}, html = transferModal()): Promise<T> => sameCards(async (screen) => {
  document.body.innerHTML = html;
  await screen.run(...BASE, FIX);
  screen.replies.push(planned(first));
  await screen.fire(MODAL, 'show.bs.modal');
  await screen.later(200);
  return scene(screen);
});

const queries = (screen: CardScreen): string[] => screen.sent().map(([url]) => decodeURIComponent(String(url).split('?')[1] ?? ''));
const lastQuery = (screen: CardScreen): string | undefined => queries(screen).slice(-1)[0];
const targetWrap = (): string => need(document, '#dw-transfer-target-wrap').style.display;
const targetBox = (at: number): HTMLInputElement => need<HTMLInputElement>(document, `#target-${at} .drawing-target-checkbox`);

function pickTarget(at: number): void {
  need(document, `#target-${at}`).classList.add('selected');
  targetBox(at).checked = true;
}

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
  it('창을 열면 고른 것을 보내 셈하고 줄에 적는다', async () => {
    await opened(async (screen) => {
      expect(screen.sent()).toEqual([[
        '/api/orders/77/drawing/fix/progress?mode=APPEND&sheet=', { credentials: 'same-origin', headers: { Accept: 'application/json' }, body: undefined },
      ]]);
      expect(textOf(document, '[data-dfx-changed]')).toBe('바뀐 도면: 도면 1');
      expect(need(document, '[data-dfx-changed]').hidden).toBe(false);
      expect(need(document, '[data-dfx-picks]').hidden).toBe(true);
    }, { changed_line: '바뀐 도면: 도면 1' });
  });

  it('이어서 고르면 멈춘 뒤에 한 번만 셈한다', async () => {
    await opened(async (screen) => {
      tick(sheetBox('s2'));
      await screen.fire(sheetBox('s2'), 'change');
      await screen.later(199);
      expect(screen.sent()).toHaveLength(1);
      tick(sheetBox('s9'));
      await screen.fire(sheetBox('s9'), 'change');
      await screen.later(199);
      expect(screen.sent()).toHaveLength(1);
      screen.replies.push(planned({ changed_line: '둘' }));
      await screen.later(1);
      expect(queries(screen)[1]).toBe('sheet=s2&sheet=s9&mode=APPEND');
      expect(textOf(document, '[data-dfx-changed]')).toBe('둘');
    });
  });

  it.each([
    ['APPEND', 'CONFIRMED', 'mode=APPEND&sheet='],
    ['APPEND', 'RETURNED', 'mode=APPEND&retransfer=1&sheet='],
    ['REPLACE', 'CONFIRMED', 'target=k/d2.png&mode=REPLACE&retransfer=1&sheet='],
    ['REPLACE_ALL', 'CONFIRMED', 'mode=REPLACE_ALL&retransfer=1&sheet='],
    ['KEEP', 'CONFIRMED', 'mode=KEEP&sheet='],
  ])('%s · %s 로 셈한다', async (mode, status, query) => {
    await opened(async (screen) => {
      setMode(mode);
      pickTarget(2);
      screen.replies.push(planned({}));
      await screen.press('#target-2 .drawing-target-preview');
      await screen.later(200);
      expect(lastQuery(screen)).toBe(query);
    }, {}, transferModal({ drawing_status: status }));
  });

  it('모드를 고르기 전에는 셈하지 않고 줄을 감춘다', async () => {
    await opened(async (screen) => {
      tick(sheetBox('s2'));
      await screen.fire(sheetBox('s2'), 'change');
      setMode('');
      await screen.fire(MODE, 'change');
      await screen.later(500);
      expect(screen.sent()).toHaveLength(1);
      expect(need(document, '[data-dfx-changed]').hidden).toBe(true);
    }, { changed_line: '바뀐 도면' });
  });

  it('모드 칸이 없으면 더하는 것으로 보고, 소문자로 적힌 모드도 알아본다', async () => {
    await opened(async (screen) => {
      need<HTMLOptionElement>(document, `${MODE} option[value="REPLACE"]`).value = 'replace';
      setMode('replace');
      pickTarget(2);
      screen.replies.push(planned({}), planned({}));
      await screen.press('#target-2');
      await screen.later(200);
      expect(lastQuery(screen)).toBe('target=k/d2.png&mode=REPLACE&retransfer=1&sheet=');
      need(document, MODE).remove();
      await screen.press('#target-2');
      await screen.later(200);
      expect(screen.sent()).toHaveLength(3);
      expect(lastQuery(screen)).toBe('mode=APPEND&sheet=');
    });
  });

  it.each([
    ['인터넷이 끊겼다', () => cut()],
    ['JSON 이 아니다', page(502)],
    ['거절했다', json({ success: false, error: '권한이 없어요' }, 403)],
    ['셈이 없다', planned(null)],
  ])('미리 보기를 받지 못하면 줄을 감추고 바꿀 도면을 고를 수 있게 둔다: %s', async (_, answer) => {
    await opened(async (screen) => {
      setMode('REPLACE');
      screen.replies.push(answer);
      await screen.fire(MODE, 'change');
      expect(targetWrap()).toBe('none');
      await screen.later(200);
      expect(targetWrap()).toBe('block');
      expect(need(document, '[data-dfx-changed]').hidden).toBe(true);
    }, { changed_line: '앞서 적은 줄' });
  });

  it('다른 칸이 바뀌거나 창 밖을 누르면 셈하지 않는다', async () => {
    await opened(async (screen) => {
      document.body.insertAdjacentHTML('beforeend', '<input id="other"><div class="drawing-target-card" id="outside"></div>');
      await screen.fire('#other', 'change');
      await screen.fire('#other', 'show.bs.modal');
      await screen.press('#outside');
      await screen.later(500);
      expect(screen.sent()).toHaveLength(1);
    });
  });
});

describe('파일마다 바꿀 도면', () => {
  it('파일을 빼도 나머지 파일이 고른 것은 그대로다', async () => {
    await opened(async (screen) => {
      await upload(screen, A, B, C);
      await screen.press(chip(1, 1));
      await screen.press(chip(2, 2));
      await screen.press(chip(3, 4));
      expect(chipRows()).toEqual([
        ['도면 1*', '도면 2(꺼짐)', '도면 3', '새 도면'], ['도면 1(꺼짐)', '도면 2*', '도면 3', '새 도면'], ['도면 1(꺼짐)', '도면 2(꺼짐)', '도면 3', '새 도면*'],
      ]);
      // 파일을 빼는 단추는 저를 누른 일만 남기고 change 는 내지 않는다.
      const drop = need(document, '#drop-file');
      const files = need<HTMLInputElement>(document, '#dw-transfer-files');
      // 누른 단추는 파일을 빼며 화면에서 사라진다. 그래도 알아챈다.
      drop.addEventListener('click', () => { need(document, '#dw-transfer-preview').replaceChildren(); Object.defineProperty(files, 'files', { value: [A, C], configurable: true }); });
      await screen.press('#drop-file');
      expect(chipRows()).toHaveLength(3);
      screen.replies.push(planned({ changed_line: '도면 1' }));
      await screen.later(0);
      expect(chipRows()).toEqual([['도면 1*', '도면 2', '도면 3', '새 도면'], ['도면 1(꺼짐)', '도면 2', '도면 3', '새 도면*']]);
      await screen.later(200);
      expect(lastQuery(screen)).toBe('pick=k/d1.png&pick=NEW&mode=APPEND');
      expect(fix().check('메모')).toBe('');
      expect(fix().picked()).toEqual(['k/d1.png', 'NEW']);
      const attached = fix().attachPicks([{ key: 'u/a', filename: 'a.pdf' }, { key: 'u/c', filename: 'c.pdf' }], [A, C]);
      screen.log.push(attached);
      expect(attached).toEqual([{ key: 'u/a', filename: 'a.pdf', replace_of: 'k/d1.png' }, { key: 'u/c', filename: 'c.pdf', replace_of: 'NEW' }]);
    });
  });

  it('전달 대기 시트가 바꿀 도면을 고르면 그 시트를 이번 전달에서 뺀다', async () => {
    await opened(async (screen) => {
      await upload(screen, A, B);
      await screen.press(chip(1, 1));
      // 같은 시트의 칸이 하나 더 있고, 그것은 고르지 않았다.
      need(document, '#dw-transfer-pending-cards').append(need(document, sheetBox('s2')).cloneNode());
      tick(sheetBox('s2'));
      tick(sheetBox('s9'));
      screen.replies.push(planned({ sheet_taken: ['k/d2.png', 'k/d3.pdf'] }));
      await screen.fire(sheetBox('s2'), 'change');
      await screen.later(200);
      expect(chipRows()[1]).toEqual(['도면 1(꺼짐)', '도면 2', '도면 3(꺼짐)', '새 도면']);
      expect(fix().check('메모')).toBe(PICK_MSG);
      const told: string[] = [];
      const hear = ({ target }: Event): void => { told.push((target as HTMLInputElement).value); };
      document.addEventListener('change', hear);
      await screen.press(chip(2, 2));
      document.removeEventListener('change', hear);
      expect(told).toEqual(['s2']);
      expect(chipRows()[1]).toEqual(['도면 1(꺼짐)', '도면 2*', '도면 3(꺼짐)', '새 도면']);
      expect([need<HTMLInputElement>(document, sheetBox('s2')).checked, need<HTMLInputElement>(document, sheetBox('s9')).checked]).toEqual([false, true]);
      screen.replies.push(planned({}));
      await screen.later(200);
      expect(lastQuery(screen)).toBe('sheet=s9&pick=k/d1.png&pick=k/d2.png&mode=APPEND');
    });
  });

  it('바꿀 도면을 고르면 다시 셈한다', async () => {
    await opened(async (screen) => {
      screen.replies.push(planned({}), planned({}));
      await upload(screen, A);
      await screen.later(200);
      await screen.press(chip(1, 1));
      await screen.later(200);
      expect(queries(screen).slice(1)).toEqual(['pick=&mode=APPEND', 'pick=k/d1.png&mode=APPEND']);
    });
  });

  it('미리 보기가 못 고른다고 한 도면은 지우고, 지웠으면 한 번 더 셈한다', async () => {
    await opened(async (screen) => {
      await upload(screen, A);
      await screen.press(chip(1, 3));
      screen.replies.push(planned({ sheet_taken: ['k/d3.pdf'] }), planned({ sheet_taken: ['k/d3.pdf'] }));
      await screen.later(200);
      expect(chipRows()).toEqual([['도면 1', '도면 2', '도면 3(꺼짐)', '새 도면']]);
      expect(fix().check('메모')).toBe(PICK_MSG);
      await screen.later(200);
      await screen.later(500);
      expect(queries(screen).slice(1)).toEqual(['pick=k/d3.pdf&mode=APPEND', 'pick=&mode=APPEND']);
    });
  });

  it('창을 다시 열면 고른 것을 비운다. 못 고르는 도면은 다음 미리 보기까지 그대로다', async () => {
    await opened(async (screen) => {
      await upload(screen, A, B);
      await screen.press(chip(1, 1));
      await screen.press(chip(2, 2));
      expect(fix().check('메모')).toBe('');
      await screen.fire(MODAL, 'show.bs.modal');
      expect(chipRows()).toEqual([['도면 1', '도면 2', '도면 3(꺼짐)', '새 도면'], ['도면 1', '도면 2', '도면 3(꺼짐)', '새 도면']]);
      expect(fix().check('메모')).toBe(PICK_MSG);
    }, { sheet_taken: ['k/d3.pdf'] });
  });

  it('다른 주문으로 옮기면 고른 것을 비운다', async () => {
    await opened(async (screen) => {
      await upload(screen, A);
      await screen.press(chip(1, 1));
      expect(fix().picked()).toEqual(['k/d1.png']);
      need(document, '#erp-drawing-workbench-config').textContent = JSON.stringify({ order_id: 78, drawing_files: THREE });
      expect(fix().picked()).toEqual(['']);
      expect(fix().check('메모')).toBe(PICK_MSG);
    });
  });

  it('전체 교체면 머리 글을 바꾼다', async () => {
    await opened(async (screen) => {
      await upload(screen, A);
      const first = textOf(document, '.dfx-pick-head');
      setMode('REPLACE_ALL');
      await screen.fire(MODE, 'change');
      expect(textOf(document, '.dfx-pick-head')).toContain('전체 교체라 보내면 지금 도면 3장은 모두 빠지고');
      setMode('APPEND');
      await screen.fire(MODE, 'change');
      expect(textOf(document, '.dfx-pick-head')).toBe(first);
    });
  });

  it.each([
    ['도면이 없다', { drawing_files: null }],
    ['key 없는 도면이 섞였다', { drawing_files: [null, { filename: '옛것.png' }, THREE[0]] }],
  ])('고를 수 있는 도면만 단추로 보인다: %s', async (_, config) => {
    await opened(async (screen) => {
      await upload(screen, A);
      expect(chipRows()).toEqual([config.drawing_files ? ['도면 1', '새 도면'] : ['새 도면']]);
    }, {}, transferModal(config));
  });

  it('올릴 도면이 없으면 받은 것을 그대로 돌려준다', async () => {
    await opened(async (screen) => {
      expect(screen.sent()).toHaveLength(1);
      expect(fix().attachPicks([], [])).toEqual([]);
      expect(fix().picked()).toHaveLength(0);
      expect(fix().check('메모')).toBe('');
    });
  });
});

describe('교체 대상 칸', () => {
  it('교체할 때 쓰인다고 할 때만 보이고, 감추면 고른 것도 비운다', async () => {
    await opened(async (screen) => {
      pickTarget(1);
      pickTarget(3);
      setMode('REPLACE');
      screen.replies.push(planned({ targets_needed: false }));
      await screen.fire(MODE, 'change');
      await screen.later(200);
      expect(targetWrap()).toBe('none');
      expect(document.querySelectorAll('.drawing-target-card.selected')).toHaveLength(0);
      expect([targetBox(1).checked, targetBox(3).checked]).toEqual([false, false]);
      screen.replies.push(planned({ targets_needed: true }));
      tick(sheetBox('s9'));
      await screen.fire(sheetBox('s9'), 'change');
      await screen.later(200);
      expect(targetWrap()).toBe('block');
      pickTarget(2);
      screen.replies.push(planned({}));
      await screen.press('#target-2');
      await screen.later(200);
      expect(targetWrap()).toBe('block');
      expect(targetBox(2).checked).toBe(true);
    });
  });

  it('창을 열면 미리 보기를 받을 때까지 감춘다', async () => {
    await opened(async (screen) => {
      setMode('REPLACE');
      need(document, '#dw-transfer-target-wrap').style.display = 'block';
      await screen.fire(MODAL, 'show.bs.modal');
      expect(targetWrap()).toBe('none');
    });
  });

  it('생산 전인 주문의 창에서는 손대지 않는다', async () => {
    await sameCards(async (screen) => {
      document.body.innerHTML = transferModal().replace(/<div class="dfx-changed"[^>]*><\/div>/, '');
      await screen.run(...BASE, FIX);
      setMode('REPLACE');
      need(document, '#dw-transfer-target-wrap').style.display = 'block';
      await upload(screen, A);
      await screen.fire(MODE, 'change');
      await screen.fire(MODAL, 'show.bs.modal');
      await screen.press('#drop-file');
      await screen.later(500);
      expect(targetWrap()).toBe('block');
      expect(chipRows()).toEqual([]);
    });
  });

  it('교체가 아니면 손대지 않는다', async () => {
    await opened(async (screen) => {
      pickTarget(1);
      screen.replies.push(planned({ targets_needed: true }));
      await screen.fire(MODE, 'change');
      await screen.later(200);
      expect(targetWrap()).toBe('none');
      expect(targetBox(1).checked).toBe(true);
    });
  });

  it('칸이 없는 화면에서도 셈은 한다', async () => {
    await opened(async (screen) => {
      need(document, '#dw-transfer-target-wrap').remove();
      setMode('REPLACE');
      screen.replies.push(planned({ changed_line: '바뀐 도면' }));
      await screen.fire(MODE, 'change');
      await screen.later(200);
      expect(textOf(document, '[data-dfx-changed]')).toBe('바뀐 도면');
    });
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
        expect(lastQuery(screen)).toBe('mode=APPEND&sheet=');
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
  /** 작업실 상세로 다시 들어온다. 셸은 조각 속의 스크립트를 모두 다시 돌린다. */
  const swap = async (screen: CardScreen, html: string): Promise<void> => {
    document.body.innerHTML = html;
    await screen.run(...BASE, FIX);
    screen.look('갈아 끼웠다');
  };

  it('다시 실어도 한 번만 셈하고, 먼저 내놓은 이름을 그대로 쓴다', async () => {
    await opened(async (screen) => {
      const before = fix();
      await swap(screen, transferModal({ order_id: 78 }));
      expect(fix()).toBe(before);
      screen.replies.push(planned({ changed_line: '새 주문' }));
      await screen.fire(MODAL, 'show.bs.modal');
      await screen.later(200);
      expect(screen.sent().map(([url]) => String(url).split('?')[0])).toEqual([
        '/api/orders/77/drawing/fix/progress', '/api/orders/78/drawing/fix/progress',
      ]);
      expect(textOf(document, '[data-dfx-changed]')).toBe('새 주문');
    });
  });

  it('같은 주문으로 돌아오면 못 고르는 도면을 그대로 안다', async () => {
    await opened(async (screen) => {
      await swap(screen, transferModal());
      await upload(screen, A);
      expect(chipRows()).toEqual([['도면 1', '도면 2', '도면 3(꺼짐)', '새 도면']]);
    }, { sheet_taken: ['k/d3.pdf'] });
  });

  it('기다리던 셈은 새로 온 창에서 한다', async () => {
    await opened(async (screen) => {
      await screen.fire(MODE, 'change');
      await swap(screen, transferModal({ order_id: 78 }));
      screen.replies.push(planned({ changed_line: '새 창' }));
      await screen.later(200);
      expect(screen.sent().slice(-1)[0]?.[0]).toBe('/api/orders/78/drawing/fix/progress?mode=APPEND&sheet=');
      expect(textOf(document, '[data-dfx-changed]')).toBe('새 창');
    });
  });

  it.each([
    ['다른 화면', '<p>주문 목록</p>'],
    ['주문 자료가 없는 창', transferModal().replace(/<script[^>]*>.*?<\/script>/, '')],
    ['주문 자료를 읽을 수 없는 창', transferModal().replace(/(<script[^>]*>).*?(<\/script>)/, '$1{$2')],
    ['주문 자료가 빈 창', configText(null) + transferModal().replace(/<script[^>]*>.*?<\/script>/, '')],
  ])('답이 오기 전에 화면이 바뀌어도 멈추지 않는다: %s', async (_, html) => {
    await opened(async (screen) => {
      const late = delayed();
      screen.replies.push(late.reply);
      await screen.fire(MODE, 'change');
      await screen.later(200);
      document.body.innerHTML = html;
      late.send(planned({ changed_line: '늦은 답', sheet_taken: ['k/d3.pdf'] }));
      await screen.later(500);
      expect(screen.sent()).toHaveLength(2);
      await swap(screen, transferModal());
      await upload(screen, A);
      expect(chipRows()).toEqual([['도면 1', '도면 2', '도면 3(꺼짐)', '새 도면']]);
    });
  });

  it.each([
    ['생산 전이라 줄이 없다', transferModal().replace(/<div class="dfx-changed"[^>]*><\/div>/, ''), BASE],
    ['보내는 스크립트가 없다', transferModal(), BASE.slice(1)],
    ['고르는 스크립트가 없다', transferModal(), BASE.slice(0, 1)],
    ['창이 없다', '<select id="dw-transfer-mode"></select><p id="target-1"></p>', BASE],
  ])('쉰다: %s', async (_, html, base) => {
    await sameCards(async (screen) => {
      document.body.innerHTML = html;
      await screen.run(...base, FIX);
      expect(fix().active()).toBe(false);
      if (document.querySelector(MODAL)) await screen.fire(MODAL, 'show.bs.modal');
      await screen.fire(MODE, 'change');
      await screen.press('#target-1');
      fix().refresh();
      await screen.later(500);
      expect(screen.sent()).toEqual([]);
      expect(fix().picked()).toHaveLength(0);
      expect(fix().attachPicks([{ key: 'u/a' }], [])).toEqual([{ key: 'u/a' }]);
    });
  });

  it.each(['옛', '새'] as const)('스위치를 바꾼 탭에서도 한 번만 셈한다: %s 것이 먼저', async (first) => {
    await sameCards(async (screen) => {
      document.body.innerHTML = transferModal();
      const second = first === '옛' ? '새' : '옛';
      for (const side of [first, second] as const) for (const name of [...BASE, FIX]) await screen.load(side, name);
      screen.replies.push(planned({ changed_line: '한 번' }));
      await screen.fire(MODAL, 'show.bs.modal');
      await screen.later(200);
      await screen.later(500);
      expect(screen.sent()).toHaveLength(1);
    });
  });
});
