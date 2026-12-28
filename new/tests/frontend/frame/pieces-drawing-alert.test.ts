import { afterEach, describe, expect, it, vi } from 'vitest';
import oldText from '../../../static/js/foms/foms-drawing-alert.js?raw';
import { both, clean, click, put, settle, win } from './pieces_pair';
import { fresh, page as wholePage } from './pieces_d_pair';

const load = () => import('../../../frontend/frame/pieces/drawing-alert');

/** 옛 코드는 태그 사이에 들여쓰기 빈칸을 넣는다. 그 자리는 모두 블록이거나 flex 안이라 화면에 나오지 않으므로 빼고 견준다. */
const page = (): string => wholePage().replace(/>\s+</g, '><');

let log: unknown[] = [];

function prepare(): void {
  fresh();
  log = [];
  win.FOMSNotificationWrite = {
    fetch: (url: string, init: RequestInit) => {
      log.push(['write', url, init]);
      return Promise.resolve({ json: async () => (url.includes('/7/ack') ? { success: false, error: '안 됨' } : { success: true }) });
    },
  };
  win.FOMSNotificationBadge = { refresh: (options: unknown) => { log.push(['badge', options]); } };
  vi.spyOn(console, 'warn').mockImplementation((...args) => { log.push(['warn', ...args.map(String)]); });
  for (const name of ['foms:alert-shown', 'foms:alert-ack']) {
    document.addEventListener(name, (event) => { log.push([name, (event as CustomEvent).detail.id]); });
  }
}

const api = () => win.FOMSDrawingAlert;

const DRAWING = { interrupt: true, notification_id: 7, order_id: 31, customer_name: ' 홍길동 ', message: '<b>"문" \'폭\'\n&</b>', actor_name: '김', title: '' };
const MEASURE = { interrupt: true, id: 8, alert_kind: 'measure_same_day', time: '14:00', customer_name: '이', area: '수원', manager: '박', added_by: '최', added_at: '2026-01-02T03:04:05', order_url: '/erp/measurement?x=1' };
const BARE = { interrupt: true, alert_kind: 'measure_same_day', order_url: 'javascript:alert(1)', added_at: '방금' };

describe('도면 알림', () => {
  afterEach(clean);

  it('확인창을 띄우고 차례로 확인한다', async () => {
    const [before, after] = await both(oldText, load, prepare, async () => {
      const seen: unknown[] = [];
      seen.push(api().show(null), api().show({ interrupt: 'yes' }), api().show(DRAWING), api().show(DRAWING), page());
      seen.push(document.activeElement?.getAttribute('data-role'));
      seen.push(api().show(MEASURE), api().show(BARE), page());
      click('[data-role="ack"]');
      await settle();
      seen.push(page());
      click('[data-role="open"]');
      await settle();
      seen.push(page());
      click('[data-role="ack"]');
      await settle();
      seen.push(page(), [...log]);
      return seen;
    });
    expect(after).toEqual(before);
    expect(JSON.stringify(after)).toContain('주문 #31 (홍길동) 도면을 고쳐야 합니다');
  });

  it('도면끼리는 덮고, 다른 탭에서 확인한 것은 닫는다', async () => {
    const [before, after] = await both(oldText, load, prepare, async () => {
      const seen: unknown[] = [];
      seen.push(api().show({ interrupt: true, id: 1, deep_link_url: '/erp/x', orderId: 4 }), api().show({ interrupt: true, id: 2, title: '새 요청' }), page());
      seen.push(api().dismiss(null), api().dismiss(''), api().show(MEASURE), api().show({ interrupt: true, id: 9 }));
      seen.push(api().dismiss(9), page(), api().dismiss(2), page(), api().dismiss(8), page());
      api().markShown(11);
      api().markShown('');
      api().markShown(null);
      seen.push(api().show({ interrupt: true, id: 11 }), api().dismiss(12), api().show({ interrupt: true, id: 12 }), page(), [...log]);
      return seen;
    });
    expect(after).toEqual(before);
  });

  it('쪽지는 닫거나 열면 읽음으로 적는다', async () => {
    const [before, after] = await both(oldText, load, prepare, async () => {
      const seen: unknown[] = [];
      seen.push(api().notice({}), api().handle(null), api().handle({}));
      seen.push(api().handle({ notice: true, id: 3, created_by_name: '<김>', message: '"취소"' }));
      seen.push(api().notice({ notice: true, id: 3 }), api().notice({ notice: true, notification_type: 'REGIONAL_ORDER_MISSING', deep_link_url: '/erp/y' }));
      seen.push(api().notice({ notice: true, id: 5, notification_type: 'HAUD_CONSULT_MESSAGE', deep_link_url: 'https://desk.channel.io/a?b="1"' }));
      seen.push(api().notice({ notice: true, notification_type: 'HAUD_CONSULT_MESSAGE', deep_link_url: 'https://evil.example/' }), page());
      click('.foms-drawing-notice__m');
      click('.foms-drawing-notice__a [data-role="open"]');
      click('[data-role="close"]');
      await settle();
      seen.push(page(), [...log], api().handle(DRAWING), page());
      return seen;
    });
    expect(after).toEqual(before);
  });

  it('소켓은 한 번만 잇고, 적는 길이 막혀도 넘어간다', async () => {
    const [before, after] = await both(oldText, load, prepare, async () => {
      const heard: string[] = [];
      let fire = (_data: unknown): void => undefined;
      const socket = { on: (name: string, listener: (data: unknown) => void) => { heard.push(name); fire = listener; } };
      const seen: unknown[] = [api().bindSocket(null), api().bindSocket({}), api().bindSocket(socket), api().bindSocket(socket), heard];
      win.FOMSNotificationWrite = { fetch: () => Promise.reject(new Error('끊김')) };
      fire(DRAWING);
      click('[data-role="ack"]');
      await settle();
      win.FOMSNotificationWrite = { fetch: () => { throw new Error('터짐'); } };
      fire({ notice: true, id: 20 });
      click('[data-role="close"]');
      delete win.FOMSNotificationWrite;
      fire({ interrupt: true, id: 21 });
      click('[data-role="ack"]');
      await settle();
      seen.push(page(), [...log]);
      return seen;
    });
    expect(after).toEqual(before);
  });

  it.each(['suspended', 'running', 'closed'])('%s 인 소리 장치로 울린다', async (state) => {
    const [before, after] = await both(oldText, load, () => {
      prepare();
      put(window, 'AudioContext', class {
        state = state;
        currentTime = 1;
        destination = 'out';
        constructor() { log.push('new'); }
        resume() { log.push('resume'); this.state = 'running'; return Promise.resolve(); }
        createGain() { return { connect: (to: unknown) => log.push(['gain', to]), gain: { setValueAtTime: (...a: number[]) => log.push(['set', ...a]), exponentialRampToValueAtTime: (...a: number[]) => log.push(['ramp', ...a]) } }; }
        createOscillator() {
          return { connect: () => log.push('osc'), frequency: { setValueAtTime: (...a: number[]) => log.push(['freq', ...a]) }, start: () => log.push('start'), stop: (at: number) => log.push(['stop', at]), set type(value: string) { log.push(value); } };
        }
      });
    }, async () => {
      api().show(DRAWING);
      await settle();
      click('body');
      click('body');
      await settle();
      put(document, 'visibilityState', 'hidden');
      api().show(MEASURE);
      click('[data-role="ack"]');
      await settle();
      put(document, 'visibilityState', 'visible');
      api().show({ ...MEASURE, id: 40 });
      click('[data-role="ack"]');
      await settle();
      return [...log];
    });
    expect(after).toEqual(before);
    expect(after).toContain('new');
  });

  it('소리 장치가 없거나 터져도 창은 뜬다', async () => {
    for (const Context of [undefined, class { constructor() { throw new Error('막힘'); } }]) {
      const [before, after] = await both(oldText, load, () => { prepare(); put(window, 'AudioContext', Context); }, async () => {
        click('body');
        return [api().show(DRAWING), page()];
      });
      expect(after).toEqual(before);
    }
  });

  it('두 번 실려도 앞의 것을 그대로 쓴다', async () => {
    const [before, after] = await both(oldText, load, () => { prepare(); win.FOMSDrawingAlert = { mine: true }; }, () => win.FOMSDrawingAlert);
    expect(after).toEqual(before);
  });
});
