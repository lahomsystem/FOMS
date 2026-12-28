/** 관리 시트의 `시트 전달`. 요청과 물음, 시트에 남은 글을 옛것과 견준다. */
import { describe, expect, it } from 'vitest';
import { cut, delayed, json, page } from '../support/server';
import { answered, type Tab } from './dashboard-screen';
import { GALLERY_ONLY, openSheet, sameGallery, SEND, tap } from './tablet-gallery-page';

const POST = 'POST /api/orders/7/drawing-wizard/transfer-pending';
const HEAD = '{"Content-Type":"application/json"}';
const FIX_HEAD = '{"Content-Type":"application/json","Accept":"application/json"}';
const QUESTION = '물음 전달 대기 중인 저장 시트를 담당자에게 전달할까요?';
const FAILED = '오류 [tablet-drawing-gallery] 시트 전달 실패';
const BROKEN = '전달 중 오류가 발생했습니다.';
const SENT = `${POST} {"note":""} ${HEAD}`;

const sendButton = (): HTMLButtonElement => document.querySelector<HTMLButtonElement>(SEND)!;

async function press(): Promise<void> {
  tap(SEND);
  await answered();
}

describe('아직 생산으로 넘어가지 않은 주문', () => {
  /** 서버가 이렇게 답할 때 일어난 일과 단추가 잠겼는지. */
  async function sendWith(reply: Parameters<Tab['server']['on']>[1]): Promise<{ log: string[]; locked: boolean }> {
    let locked = false;
    const { log } = await sameGallery(async (tab) => {
      tab.server.on(POST, reply);
      openSheet('7');
      await press();
      locked = sendButton().disabled;
    });
    return { log, locked };
  }

  it.each([
    ['서버가 준 글', { success: true, data: { message: '2장을 보냈습니다.' } }, '알림 2장을 보냈습니다.'],
    ['글이 없으면 정해 둔 글', { success: true, data: { message: '' } }, '알림 전달되었습니다.'],
    ['내용이 없으면 정해 둔 글', { success: true }, '알림 전달되었습니다.'],
  ])('보냈으면 알리고 화면을 새로 읽는다. %s', async (_, answer, told) => {
    expect(await sendWith(() => json(answer))).toEqual({ log: [QUESTION, SENT, told, '새로 읽음'], locked: true });
  });

  it.each([
    ['까닭', { success: false, message: '담당자가 없습니다.' }, '알림 오류: 담당자가 없습니다.'],
    ['까닭이 없으면 정해 둔 글', { success: false, error: '이 칸은 읽지 않는다' }, '알림 오류: 전달 실패'],
    ['답이 비었으면 정해 둔 글', null, '알림 오류: 전달 실패'],
  ])('거절당하면 알리고 단추를 풀어 준다. %s', async (_, answer, told) => {
    expect(await sendWith(() => json(answer, 400))).toEqual({ log: [QUESTION, SENT, told], locked: false });
  });

  it.each([['인터넷이 끊기면', () => cut, 'TypeError'], ['글자가 깨진 답이면', () => page(502), 'SyntaxError']])('%s 알리고 단추를 풀어 준다', async (_, reply, name) => {
    expect(await sendWith(reply)).toEqual({ log: [QUESTION, SENT, `${FAILED} ${name}`, `알림 ${BROKEN}`], locked: false });
  });

  it.each([[true, ['새로 읽음'], true], [false, [], false]])('펜으로 적은 도면이 빠지면 묻는다. 보내겠다고 답하면 %s', async (agrees, after, locked) => {
    const lost = { code: 'PEN_FINAL_LOST', warnings: [{ no: 1, ident: 'pen:k', text: '1번 도면은 펜으로 적어 저장한 최종 도면입니다.' }] };
    const answers = [json({ success: false, message: '1번', data: lost }, 409), json({ success: true })];
    let isLocked = false;
    const { log } = await sameGallery(async (tab) => {
      const left = [...answers];
      tab.server.on(POST, () => left.shift()!);
      openSheet('7');
      const had = window.confirm;
      window.confirm = (text) => { const answer = had(text); return String(text).includes('펜으로') ? agrees : answer; };
      await press();
      isLocked = sendButton().disabled;
    });
    const again = [`${POST} {"note":"","ack_worked":["pen:k"]} ${HEAD}`, '알림 전달되었습니다.'];
    expect(log).toEqual([QUESTION, SENT, '물음 1번 도면은 펜으로 적어 저장한 최종 도면입니다.\n\n그래도 보낼까요?', ...(agrees ? again : []), ...after]);
    expect(isLocked).toBe(locked);
  });

  it('그만두면 보내지 않는다', async () => {
    const { log } = await sameGallery(async () => {
      openSheet('7');
      await press();
      expect(sendButton().disabled).toBe(false);
    }, { confirm: false });
    expect(log).toEqual([QUESTION]);
  });

  it('주문 번호가 없으면 묻지도 않는다', async () => {
    const { log } = await sameGallery(async () => {
      openSheet('');
      await press();
    });
    expect(log).toEqual([]);
  });

  it('주문 번호를 주소에 맞게 바꿔 적는다', async () => {
    const { log } = await sameGallery(async (tab) => {
      tab.server.on('POST /api/orders/7%2F8/drawing-wizard/transfer-pending', () => json({ success: true }));
      openSheet('7/8');
      await press();
    });
    expect(log[1]).toBe(`POST /api/orders/7%2F8/drawing-wizard/transfer-pending {"note":""} ${HEAD}`);
  });

  it('보내는 사이 또 눌러도 한 번만 보낸다', async () => {
    const { log } = await sameGallery(async (tab) => {
      const slow = delayed();
      tab.server.on(POST, () => slow.reply);
      openSheet('7');
      tap(`${SEND} i`);
      tap(SEND);
      tap(`${SEND} i`);
      slow.send(json({ success: false, message: '안 됨' }));
      await answered();
    });
    expect(log).toEqual([QUESTION, SENT, '알림 오류: 안 됨']);
  });

  it('잠긴 단추는 하던 일을 막지 않고 지나간다', async () => {
    await sameGallery(() => {
      openSheet('7');
      const event = (): boolean => !sendButton().querySelector('i')!.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
      sendButton().setAttribute('data-order-id', '');
      expect(event()).toBe(true);
      sendButton().disabled = true;
      expect(event()).toBe(false);
    });
  });
});

const NOTE = '[data-foms-drawing-fix-note]';
const PLAN = 'GET /api/orders/7/drawing/fix/progress';
const PLAN_SENT = `${PLAN}?sheet=s1&sheet=s%202&mode=add {"Accept":"application/json"}`;
const HOTFIX = '생산·시공 단계라 영업 확인 없이 바로 최종 도면이 되고 생산팀에 알림이 갑니다. 전달 취소로 되돌릴 수 없습니다.';
const FIX_SENT = `${POST} {"note":"손잡이 위치","ack_worked":[],"ack_order_made":false} ${FIX_HEAD}`;

/** 메모를 적으라는 글과 안 된 까닭. 감춰져 있으면 null 이다. */
function told(): (string | null)[] {
  return ['error', 'msg'].map((name) => {
    const place = document.querySelector<HTMLElement>(`[data-foms-drawing-fix-${name}]`)!;
    return place.hidden ? null : place.textContent;
  });
}

describe('생산으로 넘어간 주문', () => {
  function openFix(tab: Tab, plan: object | null = { changed_line: '바뀐 도면: 도면 2', warnings: [] }, note = ' 손잡이 위치 '): void {
    tab.server.on(PLAN, () => json({ success: plan !== null, data: { plan } }));
    openSheet('7', { fix: true });
    document.querySelector<HTMLTextAreaElement>(NOTE)!.value = note;
  }

  it('메모가 비었으면 적으라고 알리고 그 칸으로 데려간다. 앞서 적힌 까닭은 지운다', async () => {
    const { log } = await sameGallery(async (tab) => {
      openFix(tab, {}, ' \n ');
      document.querySelector<HTMLElement>('[data-foms-drawing-fix-msg]')!.hidden = false;
      await press();
      expect(told()).toEqual(['공장에 남길 메모를 적어 주세요.', null]);
      expect(document.activeElement).toBe(document.querySelector(NOTE));
      expect(sendButton().disabled).toBe(false);
    });
    expect(log).toEqual([]);
  });

  it('바뀐 도면을 보이며 묻고, 보냈으면 알림 없이 화면을 새로 읽는다', async () => {
    const { log } = await sameGallery(async (tab) => {
      tab.server.on(POST, () => json({ success: true }));
      openFix(tab);
      document.querySelector<HTMLElement>('[data-foms-drawing-fix-error]')!.hidden = false;
      await press();
      expect([told(), sendButton().disabled]).toEqual([[null, null], true]);
    });
    expect(log).toEqual([PLAN_SENT, `물음 바뀐 도면: 도면 2\n\n${HOTFIX}`, FIX_SENT, '새로 읽음']);
  });

  it('바뀐 도면 줄이 없으면 정해 둔 글로만 묻고, 미리 보기를 못 받으면 여느 물음을 쓴다', async () => {
    const asked = async (plan: object | null): Promise<string> => {
      const { log } = await sameGallery(async (tab) => {
        openFix(tab, plan);
        await press();
      }, { confirm: false });
      expect(log).toHaveLength(2);
      return log[1]!;
    };
    expect(await asked({ warnings: [] })).toBe(`물음 ${HOTFIX}`);
    expect(await asked(null)).toBe(QUESTION);
  });

  it.each([
    ['글로 온 까닭', { success: false, error: '공장 요청부터 처리해 주세요.', message: '둘째' }, '공장 요청부터 처리해 주세요.'],
    ['둘째 칸의 까닭', { success: false, error: '', message: '권한이 없습니다.' }, '권한이 없습니다.'],
    ['까닭 없음', { success: false }, null],
    ['빈 답', null, null],
  ])('거절당하면 시트에 까닭을 적고 단추를 풀어 준다. %s', async (_, answer, reason) => {
    const { log } = await sameGallery(async (tab) => {
      tab.server.on(POST, () => json(answer, 400));
      openFix(tab);
      await press();
      expect([told(), sendButton().disabled]).toEqual([[null, reason], false]);
    });
    expect(log.slice(2)).toEqual([FIX_SENT]);
  });

  it('인터넷이 끊기면 시트에 적고 단추를 풀어 준다', async () => {
    const { log } = await sameGallery(async (tab) => {
      tab.server.on(POST, () => cut);
      openFix(tab);
      await press();
      expect([told(), sendButton().disabled]).toEqual([[null, BROKEN], false]);
    });
    expect(log.slice(3)).toEqual([`${FAILED} TypeError`]);
  });

  const WARNINGS = [{ text: '도면 2는 이미 만들었습니다.', ident: 'sheet:s1' }, { text: '발주했습니다.', order_made: true }];

  it('경고에 그래도 보내겠다고 하면 알고 보낸다는 표시를 함께 보낸다', async () => {
    const { log } = await sameGallery(async (tab) => {
      tab.server.on(POST, () => json({ success: true }));
      openFix(tab, { warnings: WARNINGS });
      await press();
      tap('.dfx-btn--go');
      await answered();
    });
    expect(log).toEqual([PLAN_SENT, `${POST} {"note":"손잡이 위치","ack_worked":["sheet:s1"],"ack_order_made":true} ${FIX_HEAD}`, '새로 읽음']);
  });

  it('서버가 되물었을 때 그만두면 까닭을 적지 않고 단추만 풀어 준다', async () => {
    await sameGallery(async (tab) => {
      tab.server.on(POST, () => json({ success: false, error: '첫 까닭' }));
      openFix(tab);
      await press();
      expect(told()).toEqual([null, '첫 까닭']);
      tab.server.on(POST, () => json({ success: false, error: '되물음', data: { code: 'WORKED_DRAWING', warnings: WARNINGS } }, 409));
      await press();
      expect(sendButton().disabled).toBe(true);
      tap('.dfx-btn--cancel');
      await answered();
      expect(document.querySelector('[data-foms-drawing-fix-msg]')!.textContent).toBe('첫 까닭');
      expect([told(), sendButton().disabled]).toEqual([[null, null], false]);
    });
  });

  it('묻기 전에는 단추를 잠그지 않아서 미리 보기를 받는 사이 두 번 누르면 두 번 묻고 두 번 보낸다', async () => {
    const { log } = await sameGallery(async (tab) => {
      tab.server.on(POST, () => json({ success: false }));
      openFix(tab);
      tap(SEND);
      await press();
    });
    expect(log.filter((line) => line.startsWith('물음'))).toHaveLength(2);
    expect(log.filter((line) => line.startsWith('POST'))).toHaveLength(2);
  });

  it('시트 묶음과 보내는 방법이 비었어도 미리 보기를 받는다', async () => {
    const { log } = await sameGallery(async (tab) => {
      openFix(tab);
      sendButton().removeAttribute('data-foms-fix-sheets');
      sendButton().removeAttribute('data-foms-fix-mode');
      await press();
    }, { confirm: false });
    expect(log[0]).toBe(`${PLAN}?sheet= {"Accept":"application/json"}`);
  });

  it('메모 칸이 없는 시트에서는 아무 일도 하지 않는다', async () => {
    const { log } = await sameGallery(async (tab) => {
      openFix(tab);
      document.querySelector('[data-foms-drawing-fix-box]')!.remove();
      await press();
    });
    expect(log).toEqual([]);
  });

  it('보내기 전에 묻는 스크립트가 없으면 여느 시트처럼 보낸다', async () => {
    const { log } = await sameGallery(async (tab) => {
      const names = window as unknown as { FomsFixSend?: unknown; fomsHub?: { offered: Map<string, unknown> } };
      delete names.FomsFixSend;
      names.fomsHub?.offered.delete('FomsFixSend');
      tab.server.on(POST, () => json({ success: true }));
      openFix(tab);
      await press();
    }, GALLERY_ONLY);
    expect(log).toEqual([QUESTION, SENT, '알림 전달되었습니다.', '새로 읽음']);
  });
});
