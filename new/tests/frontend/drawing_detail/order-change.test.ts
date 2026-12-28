/** 주문 변경 확인. 옛 스크립트와 새 엔트리를 같은 화면에서 눌러 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { need, textOf } from '../support/screen';
import { delayed, json, page } from '../support/server';
import { BUNDLE, bundleText, type Screen, sameScreen } from './card-screen';
import { calm, hung } from './document';

const SCRIPT = 'drawing/order-change-banner';
const ACK = '#ack';
const FOCUS = '#focus i';
const DONE = json({ success: true, acked_by_name: '홍길동', acked_at: '12-25 10:00' });

const FEED = `<section id="dwOrderChangeFeed"><div class="dw-order-change-feed__head"><span class="badge dw-order-change-badge">미확인</span><b class="badge bg-warning">1</b><b class="badge bg-warning">2</b></div>
  <article class="dw-order-change-card is-pending" id="card-1"><span class="badge dw-order-change-badge">확인 필요</span></article>
  <article class="dw-order-change-card is-pending" id="card-2"><span class="badge bg-warning">확인 필요</span><span class="badge bg-warning">둘째</span></article>
  <article class="dw-order-change-card"><span class="badge bg-warning">그대로</span></article><i class="is-order-change"></i>
  <div class="dw-order-change-ack-row" data-ack-url="/api/orders/7/drawing/ack-order-change"><button type="button" id="ack" data-dw-order-change-ack>확인</button></div></section>`;
const LINE = `<div id="dwOrderChangeLine" data-order-change-lines="3"><span class="foms-drawing-turn__change-chip">미확인</span>
  <span class="foms-drawing-turn__change-text">주문이 바뀌었습니다</span><button type="button" class="foms-drawing-turn__change-act" id="focus" data-dw-order-change-focus><i>변경 보기</i></button></div>`;
const THREAD = `<div class="foms-drawing-thread__msg--alert is-acked" id="acked"></div><div class="foms-drawing-thread__msg--alert" id="alert"><div class="foms-drawing-thread__ack">확인</div></div>`;
const FOLDED = '<details class="dw-secondary-collapse" id="fold-1"></details><details class="dw-secondary-collapse" id="fold-2"></details>';
const ALL = FOLDED + FEED + LINE + THREAD;
const TEXT = '.foms-drawing-turn__change-text';

const change = <T>(scene: (screen: Screen, toasts: string[]) => Promise<T>, html = ALL): Promise<T> => sameScreen(async (screen) => {
  document.body.innerHTML = html;
  const toasts: string[] = [];
  showOnly(null);
  hung.showToast = (text: string) => {
    const shown = screen.side === '옛' ? bundleText(text) : text;
    toasts.push(shown);
    screen.log.push(['알린다', shown]);
  };
  await screen.run(SCRIPT);
  return scene(screen, toasts);
});

/** 화면에 보이는 것을 정한다. 나머지는 숨은 칸 안에 있는 것으로 친다. null 이면 모두 보인다. happy-dom 에는 이 값이 없다. */
function showOnly(ids: string[] | null): void {
  Object.defineProperty(HTMLElement.prototype, 'offsetParent', {
    configurable: true,
    get(this: HTMLElement) { return !ids || ids.includes(this.id) ? document.body : null; },
  });
}

const landed = (): unknown => hung.scrolled;

describe('주문 변경 확인', () => {
  it('확인하면 단추와 표시를 걷고 누가 확인했는지 적는다', async () => {
    await change(async (screen, toasts) => {
      screen.replies.push(DONE);
      await screen.press(ACK);
      expect(screen.sent()).toEqual([['/api/orders/7/drawing/ack-order-change', {
        method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: '{}',
      }]]);
      expect(textOf(document, TEXT)).toBe('주문 변경 3줄 · 홍길동 12-25 10:00');
      expect(textOf(document, '.foms-drawing-turn__change-chip')).toBe('확인함');
      expect(textOf(document, '#card-2')).toBe('확인됨둘째');
      expect(document.querySelectorAll('.is-pending, .dw-order-change-badge, .is-order-change, .dw-order-change-ack-row, .foms-drawing-thread__ack, #focus')).toHaveLength(0);
      expect(textOf(document, '.dw-order-change-feed__head')).toBe('2');
      expect(toasts).toEqual(['주문 변경을 확인했습니다.']);
    });
  });

  it.each([
    ['줄 수 · 이름 · 때가 없다', LINE.replace(' data-order-change-lines="3"', ''), json({ success: true }), '주문 변경'],
    ['때만 있다', LINE, json({ success: true, acked_at: '오늘' }), '주문 변경 3줄 오늘'],
  ])('아는 것만 적는다: %s', async (_, line, answer, text) => {
    await change(async (screen) => {
      screen.replies.push(answer);
      await screen.press(ACK);
      expect(textOf(document, TEXT)).toBe(text);
    }, FEED + line);
  });

  it.each([
    ['한 줄 안내가 없다', FEED],
    ['한 줄 안내가 비었다', `${FEED}<div id="dwOrderChangeLine"></div>`],
    ['변경 이력이 없다', `<b data-ack-url="/ack"><button id="ack" data-dw-order-change-ack></button></b>`],
  ])('없는 자리는 건너뛴다: %s', async (_, html) => {
    await change(async (screen, toasts) => {
      screen.replies.push(DONE);
      await screen.press(ACK);
      expect(toasts).toEqual(['주문 변경을 확인했습니다.']);
    }, html);
  });

  it.each([
    ['까닭이 글', json({ success: false, message: '권한이 없어요' }, 403), '권한이 없어요'],
    ['까닭이 묶음', json({ success: false, message: BUNDLE }, 500), BUNDLE.message],
    ['까닭이 error 칸에만', json({ success: false, error: '권한 없음' }, 403), '확인 처리 실패'],
    ['성공이라 적혔지만 오류 번호', json({ success: true }, 500), '확인 처리 실패'],
    ['빈 답', json(null), '확인 처리 실패'],
    ['끊김', null, 'Failed to fetch'],
    ['점검 화면', page(502), expect.stringContaining('JSON')],
  ])('확인하지 못하면 까닭을 알리고 다시 누를 수 있다: %s', async (_, answer, text) => {
    await change(async (screen, toasts) => {
      if (answer) screen.replies.push(answer);
      await screen.press(ACK);
      expect(toasts).toEqual([text]);
      expect(need<HTMLButtonElement>(document, ACK).disabled).toBe(false);
      screen.replies.push(DONE);
      await screen.press(ACK);
      expect(document.querySelector(ACK)).toBeNull();
    });
  });

  it('기다리는 동안 단추를 잠그고, 다른 화면에 갔다 오면 새 화면의 표시를 걷는다', async () => {
    await change(async (screen) => {
      const { reply, send } = delayed();
      screen.replies.push(reply);
      await screen.press(ACK);
      expect(need<HTMLButtonElement>(document, ACK).disabled).toBe(true);
      document.body.innerHTML = '';
      document.body.innerHTML = ALL;
      await screen.run(SCRIPT);
      send(DONE);
      await calm();
      expect(document.querySelector(ACK)).toBeNull();
      expect(screen.sent()).toHaveLength(1);
    });
  });

  it.each([
    ['주소가 없다', '<button id="ack" data-dw-order-change-ack></button>'],
    ['주소가 비었다', '<b data-ack-url=""><button id="ack" data-dw-order-change-ack></button></b>'],
  ])('보낼 주소를 모르면 보내지 않는다: %s', async (_, html) => {
    await change(async (screen) => {
      await screen.press(ACK);
      expect(screen.sent()).toEqual([]);
      expect(need<HTMLButtonElement>(document, ACK).disabled).toBe(false);
    }, html);
  });

  it('알림 스크립트가 없으면 개발자 도구에만 남긴다', async () => {
    await change(async (screen) => {
      delete hung.showToast;
      const info = vi.spyOn(console, 'info').mockImplementation(() => undefined);
      screen.replies.push(DONE);
      await screen.press(ACK);
      expect(info.mock.calls).toEqual([['주문 변경을 확인했습니다.']]);
    });
  });
});

describe('바뀐 내역으로 옮기기', () => {
  it.each([
    [['dwOrderChangeFeed', 'card-1', 'alert'], ['dwOrderChangeFeed', { behavior: 'smooth', block: 'start' }]],
    [['card-1', 'alert'], ['card-1', { behavior: 'smooth', block: 'center' }]],
    [['acked', 'alert'], ['alert', { behavior: 'smooth', block: 'center' }]],
    [['acked'], ['acked', { behavior: 'smooth', block: 'center' }]],
  ])('보이는 것 가운데 앞의 것으로 옮긴다: %j', async (shown, place) => {
    await change(async (screen) => {
      showOnly(shown);
      const moved = vi.spyOn(window.history, 'replaceState');
      await screen.press(FOCUS);
      expect(landed()).toEqual(place);
      expect(moved.mock.calls.map(([, , url]) => new URL(String(url)).searchParams.get('tab'))).toEqual(['timeline']);
      expect([need<HTMLDetailsElement>(document, '#fold-1').open, need<HTMLDetailsElement>(document, '#fold-2').open]).toEqual([true, false]);
    });
  });

  it('확인하지 않은 말풍선이 없으면 확인한 말풍선, 그것도 없으면 표시로 옮긴다', async () => {
    await change(async (screen) => {
      showOnly(['acked', 'badge']);
      await screen.press(FOCUS);
      expect(landed()).toEqual(['acked', { behavior: 'smooth', block: 'center' }]);
      need(document, '#acked').remove();
      await screen.press(FOCUS);
      expect(landed()).toEqual(['badge', { behavior: 'smooth', block: 'center' }]);
    }, `${LINE}<div class="foms-drawing-thread__msg--alert is-acked" id="acked"></div><b class="dw-order-change-badge" id="badge"></b>`);
  });

  it.each([
    ['position: fixed', true],
    ['position: fixed; display: none', false],
    ['position: absolute', false],
  ])('화면에 붙박인 것은 보이는 것으로 친다: %s', async (style, isFound) => {
    await change(async (screen, toasts) => {
      showOnly([]);
      need(document, '#alert').setAttribute('style', style);
      await screen.press(FOCUS);
      expect(Boolean(landed())).toBe(isFound);
      expect(toasts).toEqual(isFound ? [] : ['변경 내역을 찾지 못했습니다. 화면을 새로고침해 주세요.']);
    }, LINE + THREAD);
  });

  it('갈 곳이 없으면 알리고 주소를 바꾸지 않는다', async () => {
    await change(async (screen, toasts) => {
      const moved = vi.spyOn(window.history, 'replaceState');
      await screen.press(FOCUS);
      expect(toasts).toEqual(['변경 내역을 찾지 못했습니다. 화면을 새로고침해 주세요.']);
      expect(moved).not.toHaveBeenCalled();
    }, LINE);
  });

  it('주소를 바꾸지 못해도 옮긴다', async () => {
    await change(async (screen, toasts) => {
      showOnly(['alert']);
      vi.spyOn(window.history, 'replaceState').mockImplementation(() => { throw new Error('너무 자주 바꿨어요'); });
      await screen.press(FOCUS);
      expect(landed()).toEqual(['alert', { behavior: 'smooth', block: 'center' }]);
      expect(toasts).toEqual([]);
    });
  });
});
