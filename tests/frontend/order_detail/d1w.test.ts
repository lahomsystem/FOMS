/** 휴대폰 주문 상세 · 통화 메모 · 급한 연락의 주문 고르기. 옛 스크립트와 새 모듈을 같은 화면에서 눌러 보고 견준다. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import oldAttach from '../../../static/js/foms/mobile-detail-attachments.js?raw';
import oldProducts from '../../../static/js/foms/mobile-detail-products.js?raw';
import oldQuest from '../../../static/js/foms/mobile-detail-quest.js?raw';
import oldLog from '../../../static/js/orders/foms-call-log.js?raw';
import oldFilter from '../../../static/js/orders/foms-call-filter.js?raw';
import oldTimeline from '../../../static/js/foms/foms-order-timeline-sheet.js?raw';
import oldUrgent from '../../../static/js/foms/urgent-call-order.js?raw';
import { nextTurn } from '../support/turn';
import { json, page, cut } from '../support/server';

type Which = 'old' | 'new';
type Act = (ctx: Ctx) => Promise<void>;

interface Ctx {
  which: Which;
  /** 옛것은 스크립트를 돌리고, 새것은 시작 함수를 부른다. 화면을 갈아 끼운 뒤에 다시 불러도 된다. */
  start(): Promise<void>;
  note(label: string): void;
}

const SCREENS = {
  attach: { old: oldAttach, start: async () => (await import('../../../frontend/order_detail/mobile/attachments')).startMobileAttachments() },
  products: { old: oldProducts, start: async () => (await import('../../../frontend/order_detail/mobile/products')).startMobileProducts() },
  quest: { old: oldQuest, start: async () => (await import('../../../frontend/order_detail/mobile/quest')).startMobileQuest() },
  log: { old: oldLog, start: async () => (await import('../../../frontend/order_detail/mobile/call-log')).startCallLog() },
  filter: { old: oldFilter, start: async () => (await import('../../../frontend/order_detail/mobile/call-filter')).startCallFilter() },
  timeline: { old: oldTimeline, start: async () => (await import('../../../frontend/order_detail/mobile/timeline')).startTimelineSheet() },
  urgent: { old: oldUrgent, start: async () => (await import('../../../frontend/order_detail/mobile/urgent-call')).startUrgentCall() },
};

const GLOBALS = [
  '__FOMS_CALL_LOG_BOUND', '__FOMS_CALL_FILTER_BOUND', '__FOMS_TL_SHEET_BOUND', 'fomsUrgentOrder',
  'fomsMountMobileDetailAttachmentPreview', 'fomsHub', 'bootstrap', 'GlobalImageViewer', 'fomsIsMobileImageViewer',
  'fomsBindAttachmentPreviewModalZoomReset', 'fomsBindAttachmentPreviewImageZoom', 'fomsWriteFetch',
  'SpeechRecognition', 'webkitSpeechRecognition',
];

const win = window as unknown as Record<string, any>;
const listeners: Array<[string, EventListenerOrEventListenerObject, boolean | undefined]> = [];
let trace: unknown[] = [];
let answer: () => Response = json({ success: true });

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] });
  const add = document.addEventListener.bind(document);
  vi.spyOn(document, 'addEventListener').mockImplementation((type: string, listener: EventListenerOrEventListenerObject, capture?: unknown) => {
    listeners.push([type, listener, capture as boolean | undefined]);
    add(type, listener, capture as boolean | undefined);
  });
});

function clean(): void {
  listeners.splice(0).forEach(([type, listener, capture]) => document.removeEventListener(type, listener, capture));
  document.documentElement.replaceChild(document.createElement('body'), document.body);
  window.location.hash = '';
  GLOBALS.forEach((name) => { delete win[name]; });
}

afterEach(() => {
  clean();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

const settle = async (): Promise<void> => { for (let i = 0; i < 8; i += 1) await nextTurn(); };
const q = <T extends Element = HTMLElement>(sel: string): T => {
  const found = document.querySelector<T>(sel);
  if (!found) throw new Error(`없는 요소: ${sel}`);
  return found;
};
const click = (sel: string): void => { q(sel).click(); };
const key = (el: Element, name: string): boolean => el.dispatchEvent(new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true }));

/** 같은 일을 옛것과 새것에 차례로 시키고 남은 자취가 같은지 본다. */
async function same(screen: keyof typeof SCREENS, html: string, act: Act, setup: () => void = () => undefined): Promise<unknown[]> {
  const out: unknown[][] = [];
  for (const which of ['old', 'new'] as const) {
    clean();
    trace = [];
    answer = json({ success: true });
    vi.setSystemTime(new Date(2026, 0, 30, 15, 0));
    vi.resetModules();
    vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
      trace.push(['요청', url, init]);
      return answer();
    });
    vi.spyOn(window.location, 'reload').mockImplementation(() => { trace.push('새로 고침'); });
    vi.spyOn(console, 'error').mockImplementation((...args: unknown[]) => { trace.push(['console', args[0], String(args[1])]); });
    Element.prototype.scrollIntoView = function (this: Element, opts?: unknown) { trace.push(['scroll', this.id, opts]); };
    document.body.innerHTML = html;
    setup();
    const ctx: Ctx = {
      which,
      start: async () => {
        if (which === 'old') new Function(SCREENS[screen].old)();
        else await SCREENS[screen].start();
      },
      note: (label) => { trace.push([label, document.body.innerHTML, document.body.className]); },
    };
    await ctx.start();
    await act(ctx);
    await settle();
    ctx.note('끝');
    out.push(trace);
  }
  expect(out[1]).toEqual(out[0]);
  return out[0]!;
}

const ATTACH = `
<div data-foms-mobile-attach-panel class="foms-mobile-attach-panel--collapsed">
  <button data-foms-mobile-attach-panel-toggle aria-expanded="false">첨부</button>
  <button data-foms-mobile-attach-tab="photo">사진</button><button data-foms-mobile-attach-tab="file">파일</button>
  <div data-foms-mobile-attach-tabpanel="photo"></div><div data-foms-mobile-attach-tabpanel="file" class="is-hidden"></div>
  <div data-foms-attachment-preview-gallery>
    <button id="a1" data-foms-attachment-preview data-foms-attachment-view-url="/v/1" data-foms-attachment-download-url="/d/1" data-foms-attachment-label="첫 장">1</button>
    <button id="a2" data-foms-attachment-preview data-foms-lightbox-src="/v/2" title="둘째 장">2</button>
    <button id="a3" data-foms-attachment-preview>빈 것</button>
    <button id="a4" data-foms-attachment-preview data-foms-attachment-view-url="/v/4">이름 없음</button>
  </div>
</div>
<div data-foms-attachment-preview-gallery>
  <button id="b1" data-foms-attachment-preview data-foms-attachment-view-url="/v/&quot;9'" data-foms-attachment-label="<b>홍길동</b>" data-foms-attachment-download-url="#">b</button>
</div>
<div data-foms-attachment-preview-gallery><button id="c1" data-foms-attachment-preview data-foms-attachment-view-url="/v/7">c</button></div>
<div id="erpAttachmentPreviewModal"><div id="erp-attachment-preview-body"></div><a id="erp-attachment-preview-download">받기</a></div>`;

function helpers(phone: boolean, viewer: boolean): () => void {
  return () => {
    if (viewer) win.GlobalImageViewer = { open: (files: unknown, at: number) => trace.push(['뷰어', files, at]), close: () => undefined };
    win.fomsIsMobileImageViewer = () => phone;
    win.fomsBindAttachmentPreviewModalZoomReset = (_el: Element, id: string, opts: unknown) => trace.push(['확대 풀기', id, opts]);
    win.fomsBindAttachmentPreviewImageZoom = (body: Element, opts: Record<string, unknown>) => trace.push(['확대', body.id, Object.keys(opts)]);
    win.bootstrap = { Modal: { getOrCreateInstance: (el: Element) => ({ show: () => trace.push(['창', el.id]) }) } };
  };
}

const pressAll: Act = async (ctx) => {
  click('[data-foms-mobile-attach-panel-toggle]');
  ctx.note('펼침');
  for (const sel of ['#a1', '#a2', '#a3', '#b1', '#c1']) { click(sel); ctx.note(sel); }
  click('[data-foms-mobile-attach-tab="file"]');
  ctx.note('탭');
  click('[data-foms-mobile-attach-panel-toggle]');
};

describe('첨부', () => {
  it('컴퓨터 화면에서 여러 장 · 한 장 · 탭 · 접기가 같다', async () => {
    await same('attach', ATTACH, pressAll, helpers(false, true));
  });

  it('휴대폰에서는 한 장짜리를 사진 보기 창으로 연다', async () => {
    const seen = await same('attach', ATTACH, pressAll, helpers(true, true));
    expect(JSON.stringify(seen)).toContain('뷰어');
  });

  it('뷰어가 없으면 창으로 열고, 도움 함수가 없어도 같다', async () => {
    await same('attach', ATTACH, pressAll, helpers(false, false));
    await same('attach', ATTACH, pressAll, () => {
      win.bootstrap = { Modal: { getOrCreateInstance: () => ({ show: () => trace.push('창') }) } };
    });
  });

  it('나중에 들어온 조각과 갈아 끼운 화면에도 한 번씩만 붙는다', async () => {
    await same('attach', ATTACH, async (ctx) => {
      for (const how of ['htmx', 'swapped', 'global', 'restart']) {
        document.body.innerHTML = ATTACH;
        if (how === 'htmx') document.body.dispatchEvent(new CustomEvent('htmx:afterSwap'));
        if (how === 'swapped') document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
        if (how === 'global') win.fomsMountMobileDetailAttachmentPreview();
        if (how === 'restart') await ctx.start();
        click('[data-foms-mobile-attach-panel-toggle]');
        click('#a1');
        click('#c1');
        ctx.note(how);
      }
    }, helpers(false, true));
  });

  it('새것은 듣기를 한 번만 묶는다', async () => {
    clean();
    vi.resetModules();
    await SCREENS.attach.start();
    await SCREENS.attach.start();
    await SCREENS.products.start();
    await SCREENS.products.start();
    expect(listeners.filter(([type]) => type === 'foms:main-content-swapped')).toHaveLength(2);
  });

  it('화면을 다 읽기 전에는 기다렸다가 붙는다', async () => {
    for (const screen of ['attach', 'products', 'quest'] as const) {
      await same(screen, screen === 'attach' ? ATTACH : PRODUCTS + QUEST, async (ctx) => {
        ctx.note('전');
        document.dispatchEvent(new Event('DOMContentLoaded'));
        click(screen === 'attach' ? '#c1' : '[data-foms-product-toggle]');
      }, () => {
        helpers(false, true)();
        window.location.hash = '#foms-detail-quest';
        vi.spyOn(document, 'readyState', 'get').mockReturnValue('loading');
      });
    }
  });
});

const PRODUCTS = `
<div data-foms-product-item class="foms-product-item--collapsed"><div data-foms-product-toggle tabindex="0">머리</div><span class="foms-product-item__expand">⌄</span></div>
<div data-foms-product-item>머리 없음</div>`;
const QUEST = '<div id="foms-detail-quest" tabindex="-1">할 일</div>';

describe('제품 줄과 할 일 자리', () => {
  it('누르기와 자판으로 접고 편다', async () => {
    await same('products', PRODUCTS, async (ctx) => {
      const head = (): HTMLElement => q('[data-foms-product-toggle]');
      for (let turn = 0; turn < 2; turn += 1) {
        head().click();
        ctx.note('누름');
        for (const name of ['Enter', ' ', 'a']) { trace.push(key(head(), name)); ctx.note(name); }
        document.body.innerHTML = PRODUCTS;
        if (turn === 0) document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
      }
      await ctx.start();
      head().click();
    });
  });

  it('주소 끝이 할 일이면 그 자리로 내린다', async () => {
    for (const hash of ['#foms-detail-quest', '#other', '']) {
      await same('quest', QUEST, async (ctx) => {
        trace.push(document.activeElement?.id ?? '');
        await ctx.start();
      }, () => { window.location.hash = hash; });
    }
    await same('quest', '<p></p>', async () => undefined, () => { window.location.hash = '#foms-detail-quest'; });
  });
});

const LOG = `
<button id="open" data-foms-call-log-open data-order-id="7" data-customer-name="홍길동">통화</button>
<button id="noname" data-foms-call-log-open data-order-id="8">통화</button>
<button id="noid" data-foms-call-log-open>통화</button>
<div data-foms-call-log-sheet hidden aria-hidden="true">
  <b data-foms-call-log-customer></b>
  <form data-foms-call-log-form>
    <input type="radio" name="call_result" value="connected"><input type="radio" name="call_result" value="no_answer">
    <button type="button" id="d1" data-foms-call-log-date-chip data-offset="1"><span data-foms-call-log-date-label></span></button>
    <button type="button" id="d3" data-foms-call-log-date-chip data-offset="3">3일</button>
    <input name="measurement_date"><textarea name="call_memo"></textarea>
    <button type="button" data-foms-call-log-mic>마이크</button><p data-foms-call-log-mic-status></p>
    <p data-foms-call-log-error hidden></p>
    <button type="submit" data-foms-call-log-save>저장</button>
  </form>
  <button id="close" data-foms-call-log-close>닫기</button>
</div>`;

const memo = (): HTMLTextAreaElement => q<HTMLTextAreaElement>('textarea');
const choose = (value: string): void => { q<HTMLInputElement>(`input[value="${value}"]`).checked = true; };
const submit = (): boolean => q('form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
const state = (ctx: Ctx, label: string): void => {
  const date = document.querySelector<HTMLInputElement>('[name="measurement_date"]');
  trace.push([date?.value, document.querySelector<HTMLTextAreaElement>('textarea')?.value,
    document.querySelector<HTMLButtonElement>('[data-foms-call-log-save]')?.disabled]);
  ctx.note(label);
};

let heard: any = null;
function speech(name: 'SpeechRecognition' | 'webkitSpeechRecognition', broken = false): () => void {
  return () => {
    win[name] = class {
      constructor() { heard = this; }
      start(): void {
        const rec: Record<string, unknown> = { ...(this as object) };
        trace.push(['듣기', Object.keys(rec).sort(), rec.lang, rec.interimResults, rec.continuous]);
        if (broken) throw new Error('못 엽니다');
      }
      stop(): void { trace.push('멈춤'); throw new Error('이미 멈춤'); }
    };
  };
}

describe('통화 메모', () => {
  it('열기 · 날짜 칩 · 직접 고치기 · 닫기 · Esc 가 같다', async () => {
    await same('log', LOG, async (ctx) => {
      click('#noid');
      state(ctx, '번호 없음');
      click('#open');
      state(ctx, '열림');
      click('#d1');
      state(ctx, '내일');
      click('#d3');
      state(ctx, '3일');
      q('[name="measurement_date"]').dispatchEvent(new Event('change', { bubbles: true }));
      state(ctx, '직접');
      memo().value = '적던 글';
      click('#close');
      state(ctx, '닫힘');
      click('#noname');
      state(ctx, '다시');
      key(memo(), 'a');
      state(ctx, '다른 자판');
      key(memo(), 'Escape');
      state(ctx, 'Esc');
      key(memo(), 'Escape');
    });
  });

  it('저장이 되거나 안 될 때 글자와 요청이 같다', async () => {
    const answers = [
      json({ success: true }), json({ success: false, error: '권한이 없습니다.' }, 403), json({ success: false, message: '다른 글' }),
      json({}, 200), json({ success: true }, 500), json(null), page(500), cut,
    ];
    for (const reply of answers) {
      await same('log', LOG, async (ctx) => {
        answer = reply;
        click('#open');
        submit();
        state(ctx, '안 고름');
        choose('connected');
        memo().value = '내일 다시';
        click('#d1');
        submit();
        state(ctx, '보내는 중');
        await settle();
        state(ctx, '답');
      });
    }
  });

  it('날짜 없이 보내고, 함께 쓰는 쓰기 함수가 있으면 그것으로 보낸다', async () => {
    await same('log', LOG, async () => {
      click('#open');
      choose('no_answer');
      click('[data-foms-call-log-save]');
    }, () => { win.fomsWriteFetch = (url: string, init: unknown) => { trace.push(['모아 두는 쓰기', url, init]); return Promise.resolve(json({ success: true })()); }; });
  });

  it('답에 까닭이 둘이면 error 를 먼저 쓰고, 보내는 중에 다시 열면 저장 단추가 살아난다', async () => {
    await same('log', LOG, async (ctx) => {
      answer = json({ success: false, error: '가', message: '나' });
      click('#open');
      choose('connected');
      submit();
      state(ctx, '보내는 중');
      click('#close');
      click('#open');
      state(ctx, '다시 열림');
      await settle();
      state(ctx, '답');
    });
  });

  it('말로 받아 적기가 같다', async () => {
    for (const name of ['SpeechRecognition', 'webkitSpeechRecognition'] as const) {
      await same('log', LOG, async (ctx) => {
        click('#open');
        const mic = '[data-foms-call-log-mic]';
        click(mic);
        state(ctx, '듣는 중');
        heard.onresult({ resultIndex: 1, results: [[{ transcript: '앞' }], [{ transcript: ' 내일 ' }], [{ transcript: '오전 ' }]] });
        heard.onresult({ resultIndex: 0, results: [[{ transcript: '오후' }]] });
        heard.onresult({ resultIndex: 0, results: [[{ transcript: '  ' }]] });
        state(ctx, '받음');
        heard.onend();
        state(ctx, '끝남');
        click(mic);
        heard.onerror({ error: 'no-speech' });
        state(ctx, '오류');
        click(mic);
        heard.onerror(null);
        state(ctx, '모를 오류');
        click(mic);
        click(mic);
        state(ctx, '두 번 눌러 멈춤');
        click(mic);
        click('#close');
        state(ctx, '닫으며 멈춤');
      }, speech(name));
    }
    await same('log', LOG, async (ctx) => {
      click('#open');
      click('[data-foms-call-log-mic]');
      state(ctx, '못 엶');
    }, speech('SpeechRecognition', true));
  });

  it('화면을 갈아 끼워도 듣기는 하나이고, 듣던 것은 다음 누름에 멈춘다', async () => {
    await same('log', LOG, async (ctx) => {
      click('#open');
      click('[data-foms-call-log-mic]');
      document.body.innerHTML = LOG;
      await ctx.start();
      click('#open');
      click('#d1');
      state(ctx, '갈아 끼운 뒤');
      click('[data-foms-call-log-mic]');
      state(ctx, '멈춤');
      choose('connected');
      submit();
    }, speech('SpeechRecognition'));
  });
});

const FILTER = `
<div data-foms-lastcall-scope>
  <button class="foms-v2h-chip" data-foms-lastcall-filter aria-pressed="false">부재만</button>
  <button class="foms-v2h-chip" id="all">전체</button>
  <p data-foms-lastcall-hint hidden>안내</p>
  <div data-foms-last-call="no_answer">가</div><div data-foms-last-call="connected">나</div>
</div>
<button class="foms-v2h-chip" id="outside">바깥</button>
<button data-foms-lastcall-filter id="lonely">범위 없음</button>`;

describe('통화 결과 거르기', () => {
  it('켜고 끄기와 다른 칩이 같다', async () => {
    await same('filter', FILTER, async (ctx) => {
      for (const sel of ['#all', '[data-foms-lastcall-filter]', '[data-foms-lastcall-filter]', '[data-foms-lastcall-filter]', '#outside', '#all', '#lonely', 'p']) {
        click(sel);
        ctx.note(sel);
      }
      document.body.innerHTML = FILTER;
      await ctx.start();
      click('[data-foms-lastcall-filter]');
    });
  });
});

const TIMELINE = `
<a id="open" data-foms-tl-open="7/8" href="#">지난 일</a><a id="empty" data-foms-tl-open="" href="#">빈 것</a>
<div id="foms-order-timeline-sheet"><div data-foms-tl-sheet-body>처음</div></div>`;

function offcanvas(): void {
  win.bootstrap = { Offcanvas: { getOrCreateInstance: (el: Element) => ({ show: () => trace.push(['서랍', el.id]) }) } };
}

describe('지난 일 창', () => {
  const card = '<div class="fos-tl-card"><button data-tl-toggle>펼치기</button></div><p data-tl-toggle>카드 밖</p>';

  it('열기 · 불러오기 · 접기 · 실패 글이 같다', async () => {
    for (const reply of [() => new Response(card), page(500), cut]) {
      await same('timeline', TIMELINE, async (ctx) => {
        answer = reply;
        document.addEventListener('click', () => trace.push('다른 듣기'));
        q('#open').addEventListener('click', () => trace.push('단추 듣기'));
        click('#empty');
        click('#open');
        click('#open');
        ctx.note('불러오는 중');
        await settle();
        ctx.note('받음');
        if (document.querySelector('[data-tl-toggle]')) {
          click('button[data-tl-toggle]');
          ctx.note('펼침');
          click('button[data-tl-toggle]');
          ctx.note('접음');
          click('p[data-tl-toggle]');
        }
        click('#open');
        await settle();
      }, offcanvas);
    }
  });

  it('갈아 끼워도 받는 중에는 다시 받지 않는다', async () => {
    await same('timeline', TIMELINE, async (ctx) => {
      let send: (reply: Response) => void = () => undefined;
      vi.stubGlobal('fetch', (url: string) => { trace.push(url); return new Promise<Response>((done) => { send = done; }); });
      click('#open');
      document.body.innerHTML = TIMELINE;
      await ctx.start();
      click('#open');
      ctx.note('겹침');
      send(new Response('<i>옛 답</i>'));
      await settle();
      click('#open');
    }, offcanvas);
  });

  it('서랍 도구나 창이 없으면 아무 일도 안 한다', async () => {
    await same('timeline', TIMELINE, async () => { click('#open'); });
    await same('timeline', TIMELINE, async () => { click('#open'); }, () => { win.bootstrap = {}; });
    await same('timeline', '<a id="open" data-foms-tl-open="7">x</a>', async () => { click('#open'); }, offcanvas);
    await same('timeline', '<a id="open" data-foms-tl-open="7">x</a><div id="foms-order-timeline-sheet"></div>', async () => { click('#open'); }, offcanvas);
  });
});

describe('묶음이 다시 돌아 모듈이 새로 생겨도', () => {
  it('문서 듣기는 한 벌만 남는다', async () => {
    const cases: Array<['log' | 'filter' | 'timeline', string, string]> = [
      ['log', LOG, '#open'], ['filter', FILTER, '[data-foms-lastcall-filter]'], ['timeline', '<div class="fos-tl-card"><button data-tl-toggle>펼치기</button></div>', 'button'],
    ];
    for (const [screen, html, target] of cases) {
      await same(screen, html, async (ctx) => {
        vi.resetModules();
        await ctx.start();
        click(target);
        if (screen === 'log') { choose('connected'); submit(); }
        ctx.note('누름');
      }, offcanvas);
    }
  });

  it('붙여 둔 주문이 남는다', async () => {
    await same('urgent', '', async (ctx) => {
      api().set({ id: 7, label: '#7 홍길동' });
      vi.resetModules();
      await ctx.start();
      trace.push(api().get());
    });
  });
});

const URGENT = `
<div id="MODAL">
  <div data-foms-urgent-order-picked class="d-none"><span data-foms-urgent-order-label></span></div>
  <button data-foms-urgent-order-add>주문 붙이기</button>
  <div data-foms-urgent-order-search class="d-none"><input data-foms-urgent-order-q><div data-foms-urgent-order-results></div></div>
</div>`;

const hits = {
  success: true,
  data: {
    customer: [{ order_id: 7, title: '#7 · 홍길동', phone: '지어낸 번호', address: '어느 곳', stage_label: '실측' }, { order_id: null }],
    order: [{ order_id: 7, title: '겹침' }, { order_id: 8, title: '' }],
    drawing: [9, 10, 11, 12, 13, 14, 15, 16, 17, 18].map((order_id) => ({ order_id, title: '김철수' })),
  },
};

const api = (): any => win.fomsUrgentOrder;
const input = (value: string): void => {
  const el = q<HTMLInputElement>('[data-foms-urgent-order-q]');
  el.value = value;
  api().onInput(el);
};

describe('급한 연락에 붙일 주문', () => {
  const html = URGENT.replace('MODAL', /const MODAL_ID = '([^']+)'/.exec(oldUrgent.replace(/var MODAL_ID/, 'const MODAL_ID'))?.[1] ?? 'fomsUrgentCallModal');

  it('고르기 · 지우기 · 이름 채우기가 같다', async () => {
    for (const reply of [json(hits), json({ success: true }), page(500), cut]) {
      await same('urgent', html, async (ctx) => {
        answer = reply;
        trace.push(Object.keys(api()));
        for (const order of [null, {}, { id: 'abc' }, { id: 7, label: '#7 홍길동' }, { id: 7 }, { id: '99' }]) {
          api().set(order);
          trace.push(api().get());
          ctx.note('정함');
          await settle();
          trace.push(api().get());
          ctx.note('채움');
        }
        api().clear();
        trace.push(api().get());
      });
    }
  });

  it('찾기 · 늦은 답 · 실패 글 · 고르기가 같다', async () => {
    for (const reply of [json(hits), json({ success: false }), json(hits, 500), json(null), page(200), cut, json({ success: true, data: {} })]) {
      await same('urgent', html, async (ctx) => {
        answer = reply;
        api().openSearch();
        trace.push(document.activeElement?.tagName);
        input('홍');
        input('홍길');
        vi.advanceTimersByTime(100);
        input('  홍길동 ');
        vi.advanceTimersByTime(249);
        ctx.note('아직');
        vi.advanceTimersByTime(1000);
        await settle();
        ctx.note('답');
        const hit = document.querySelector('[data-foms-urgent-order-hit]');
        if (hit) { api().pick(hit); trace.push(api().get()); ctx.note('고름'); }
        api().openSearch();
        input('홍길동');
        vi.advanceTimersByTime(1000);
        input('');
        await settle();
        ctx.note('지운 뒤 늦은 답');
      });
    }
  });

  it('화면을 갈아 끼워도 고른 주문이 남고, 창이 없어도 탈이 없다', async () => {
    await same('urgent', html, async (ctx) => {
      api().set({ id: 7, label: '#7 홍길동' });
      document.body.innerHTML = html;
      await ctx.start();
      trace.push(api().get());
      document.body.innerHTML = '';
      api().openSearch();
      api().clear();
    });
  });
});
