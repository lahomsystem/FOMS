/** 직원 보내기 창의 시험이 함께 쓰는 것: 창을 싣고 여는 일과 서버의 기본 답. */
import { onTestFinished, vi } from 'vitest';
import template from '../../../templates/share/send_modal.html?raw';
import { need, plainHtml, settled } from '../support/screen';
import { type Server, json, startServer } from '../support/server';

export const LINK = { share_id: 9, url: 'https://foms.test/s/qa', kind: 'drawing', token: 'qa-token', to_phone: '01000000000', sms_text: '도면입니다' };
export const good = (data: unknown) => () => json({ success: true, data, error: null });
export const bad = (error: string, data: unknown = null) => () => json({ success: false, data, error });

const OUTSIDE = `
  <button class="erp-share-open-btn" id="open">링크</button>
  <button class="erp-share-open-btn" data-tmf-share-open id="tablet">링크</button>
  <button class="erp-share-sms-self-btn" data-share-kind="estimate" id="own">내 휴대폰</button>
  <button class="erp-share-alimtalk-quick-btn" data-share-kind="bundle" id="quick"><i></i> 알림톡</button>`;

export interface Desk {
  server: Server;
  shown: ReturnType<typeof vi.fn>;
  alerts: string[];
  confirms: string[];
}

interface Start { orderId?: number; kakaoKey?: string; answer?: boolean }

/** 창과 단추를 놓고 스크립트를 새로 싣는다. `answer` 는 묻는 창에 하는 답이다. */
export async function start({ orderId = 77, kakaoKey = '', answer = true }: Start = {}): Promise<Desk> {
  document.body.innerHTML = OUTSIDE + plainHtml(template);
  need(document, '#erpShareModal').setAttribute('data-kakao-js-key', kakaoKey);
  const desk: Desk = { server: startServer(), shown: vi.fn(), alerts: [], confirms: [] };
  desk.server.on('GET /api/share/list/77', good({ items: [] }));
  desk.server.on('POST /api/share/create/77', good(LINK));
  vi.stubGlobal('ORDER_ID', orderId);
  vi.stubGlobal('bootstrap', { Modal: { getOrCreateInstance: () => ({ show: desk.shown }), getInstance: () => null } });
  vi.stubGlobal('alert', (text: string) => { desk.alerts.push(text); });
  vi.stubGlobal('confirm', (text: string) => { desk.confirms.push(text); return answer; });
  await loadScript();
  return desk;
}

/** 화면 스크립트를 싣는다. 시험이 끝나면 문서에 건 것을 떼고 붙었다는 표지를 지운다. */
export async function loadScript(): Promise<number> {
  const listen = vi.spyOn(document, 'addEventListener');
  vi.resetModules();
  await import('../../../frontend/share/send-modal');
  const added = listen.mock.calls.filter(([name]) => name === 'click');
  listen.mockRestore();
  onTestFinished(() => {
    added.forEach(([name, handler]) => { if (handler) document.removeEventListener(name, handler); });
    Reflect.deleteProperty(window, 'fomsHub');
    Reflect.deleteProperty(window, '__FOMS_SHARE_BOUND');
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    vi.useRealTimers();
  });
  return added.length;
}

export async function click(selector: string): Promise<void> {
  need(document, selector).click();
  await settled();
}

export const notice = (): string => need(document, '#erp-share-notice').textContent ?? '';
