/** 다시 보내기·종류 고르기 창, AS 접수 초안, AS 도면 묶음을 옛 스크립트와 같은 화면에서 견준다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import confirmScript from '../../../static/js/orders/erp-channel-push-confirm.js?raw';
import draftScript from '../../../static/js/orders/as-receive-draft.js?raw';
import drawingScript from '../../../static/js/orders/erp-as-drawing-panel.js?raw';
import roundsScript from '../../../static/js/orders/erp-order-as-rounds.js?raw';
import { nextTurn } from '../support/turn';
import { el, oldParts, press, put, tick } from './e3-8-both';
import { alerts, asked, clean, reset } from './old-shared';

type Kind = 'old' | 'new';
interface Db { kept: Map<string, Record<string, unknown>>; broken?: 'open' | 'blocked' | 'throw' | 'tx' | 'store' | 'none' }
interface World {
  html: string;
  answers?: unknown[];
  say?: boolean;
  typed?: string | null;
  loading?: boolean;
  noBootstrap?: boolean;
  db?: Db;
  page?: Record<string, unknown>;
}
interface Desk {
  kind: Kind;
  shot: (name: string) => void;
  settle: (ms?: number) => Promise<void>;
  /** 본문만 새것으로 바꾸고 스크립트를 다시 싣는다. 새 코드는 처음 실은 묶음의 시작 함수를 다시 부른다. */
  swap: (html: string) => Promise<void>;
  /** 스크립트가 돌려준 약속의 값을 적는다. */
  note: (label: string, value: Promise<unknown> | unknown) => void;
}

const OLD = { push: confirmScript, draft: draftScript, rounds: roundsScript, drawing: drawingScript };
type Part = keyof typeof OLD;
const NEW: Record<Part, () => Promise<() => void>> = {
  push: async () => (await import('../../../frontend/order_edit/panels/push-confirm')).startPushConfirm,
  draft: async () => (await import('../../../frontend/order_edit/panels/as-receive-draft')).startAsReceiveDraft,
  rounds: async () => (await import('../../../frontend/order_edit/panels/as-rounds')).startAsRounds,
  drawing: async () => (await import('../../../frontend/order_edit/panels/as-drawing')).startAsDrawing,
};

/** 브라우저의 저장 칸 흉내. 답은 다음 판에 온다. */
function fakeIndexedDb({ kept, broken }: Db) {
  if (broken === 'none') return undefined;
  const later = (done: () => void) => { void nextTurn().then(done); };
  const request = (result: unknown) => ({ result });
  const store = {
    get: (key: string) => request(kept.get(key)),
    put: (value: Record<string, unknown>) => { kept.set(String(value.key), value); return request(value.key); },
    delete: (key: string) => { kept.delete(key); return request(undefined); },
  };
  let made = false;
  const db = {
    objectStoreNames: { contains: () => made },
    createObjectStore: (name: string, options: unknown) => { made = true; asked.push(['저장 칸 만듦', name, options]); },
    transaction: (name: string, mode: string) => {
      asked.push(['거래', name, mode]);
      if (broken === 'store') throw new Error('막힘');
      const tx: Record<string, (() => void) | unknown> = { objectStore: () => store };
      later(() => { (tx[broken === 'tx' ? 'onerror' : 'oncomplete'] as () => void)?.(); });
      return tx;
    },
  };
  return {
    open: (name: string, version: number) => {
      asked.push(['저장소 엶', name, version]);
      if (broken === 'throw') throw new Error('못 씀');
      const req: Record<string, unknown> = { result: db };
      later(() => {
        if (broken === 'open' || broken === 'blocked') { (req[broken === 'open' ? 'onerror' : 'onblocked'] as () => void)(); return; }
        (req.onupgradeneeded as () => void)();
        (req.onsuccess as () => void)();
      });
      return req;
    },
  };
}

function fakes(world: World): void {
  vi.useFakeTimers({ now: new Date(2026, 2, 5, 9, 20, 7), toFake: ['setTimeout', 'clearTimeout', 'Date'] });
  const answers = [...world.answers ?? []];
  vi.stubGlobal('fetch', async (url: string, options: RequestInit) => {
    asked.push(['fetch', url, options.method, options.credentials, options.headers, options.body]);
    const next = answers.length ? answers.shift() : { success: true, data: {} };
    if (next === 'down') throw new Error('끊김');
    return new Response(typeof next === 'string' ? next : JSON.stringify(next));
  });
  vi.spyOn(document, 'readyState', 'get').mockReturnValue(world.loading ? 'loading' : 'interactive');
  vi.spyOn(window, 'open').mockImplementation((...given) => { asked.push(['새 창', ...given]); return null; });
  window.confirm = (text) => { asked.push(['물음', text]); return world.say ?? true; };
  window.prompt = (text) => { asked.push(['입력 물음', text]); return world.typed ?? null; };
  const modalOf = (box: Element) => ({
    show: () => { asked.push(['창 띄움', box.id]); },
    hide: () => { asked.push(['창 닫음', box.id]); box.dispatchEvent(new Event('hidden.bs.modal')); },
  });
  const shown = new WeakMap<Element, ReturnType<typeof modalOf>>();
  const make = (box: Element) => { const made = shown.get(box) ?? modalOf(box); shown.set(box, made); return made; };
  if (!world.noBootstrap) Reflect.set(window, 'bootstrap', { Modal: { getInstance: (box: Element) => shown.get(box) ?? null, getOrCreateInstance: make } });
  Reflect.set(window, 'indexedDB', fakeIndexedDb(world.db ?? { kept: new Map() }));
  for (const [name, value] of Object.entries(world.page ?? {})) Reflect.set(window, name, value);
  document.addEventListener('foms:channel-push-trace-update', (ev) => asked.push(['칩 다시 그림', (ev as CustomEvent).detail]));
}

/** 문서와 창에 건 듣기는 다음 판에 남지 않게 뗀다. */
function watchListeners(): () => void {
  const bound: [EventTarget, Parameters<EventTarget['addEventListener']>][] = [];
  for (const target of [document, window] as EventTarget[]) {
    const real = target.addEventListener.bind(target);
    vi.spyOn(target, 'addEventListener').mockImplementation((...given: Parameters<EventTarget['addEventListener']>) => {
      bound.push([target, given]);
      real(...given);
    });
  }
  return () => { for (const [target, [kind, heard, options]] of bound) target.removeEventListener(kind, heard, options); };
}

const plain = (value: unknown): unknown => JSON.parse(JSON.stringify(value ?? null, (_, v) => (v instanceof File ? `파일 ${v.name}` : v)));

async function run(kind: Kind, parts: Part[], world: World, step: (desk: Desk) => unknown) {
  clean();
  const unbind = watchListeners();
  fakes(world);
  const kept = (window.indexedDB ? world.db?.kept : undefined) ?? new Map<string, Record<string, unknown>>();
  const db: Db = { kept: new Map(kept), broken: world.db?.broken };
  Reflect.set(window, 'indexedDB', fakeIndexedDb(db));
  document.body.innerHTML = world.html;
  vi.resetModules();
  const starts: (() => void)[] = [];
  for (const part of parts) starts.push(kind === 'old' ? () => { new Function(OLD[part])(); } : await NEW[part]());
  const start = () => { for (const one of starts) one(); };
  const shots: unknown[] = [];
  const settle = async (ms = 1000) => {
    for (let turn = 0; turn < 6; turn += 1) await nextTurn();
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 6; turn += 1) await nextTurn();
  };
  const desk: Desk = {
    kind,
    settle,
    shot: (name) => {
      const cells = [...document.querySelectorAll<HTMLInputElement>('input, select, textarea, button')];
      shots.push(plain({
        name, html: document.body.innerHTML, asked, alerts, db: [...db.kept],
        cells: cells.map((cell) => [cell.id, cell.value, cell.checked, cell.disabled]),
        focused: [document.activeElement?.id, document.activeElement?.tagName],
        seen: Reflect.get(window, '__erpLastStructuredData') as unknown,
      }));
    },
    // 갈아 끼우는 때는 문서를 다 읽은 뒤다.
    swap: async (html) => { vi.spyOn(document, 'readyState', 'get').mockReturnValue('interactive'); document.body.innerHTML = html; start(); await settle(); },
    note: (label, value) => { void Promise.resolve(value).then((got) => asked.push([label, plain(got)])); },
  };
  try {
    start();
    await settle();
    await step(desk);
    await settle();
    desk.shot('끝');
    return { shots, db: db.kept, names: Object.getOwnPropertyNames(window).filter((n) => /erp|foms|__/i.test(n) && n !== 'fomsHub').sort() };
  } finally {
    unbind();
    vi.clearAllTimers();
    vi.useRealTimers();
    reset();
  }
}

async function same(parts: Part[], world: World, step: (desk: Desk) => unknown) {
  const before = await run('old', parts, world, step);
  const after = await run('new', parts, world, step);
  expect(after.shots).toEqual(before.shots);
  expect(after.names).toEqual(before.names);
  return { ...after, text: JSON.stringify(after.shots) };
}

const call = (name: string, ...given: unknown[]): unknown => (Reflect.get(window, name) as (...a: unknown[]) => unknown)(...given);

afterEach(() => { clean(); });

const PUSH_IDS = ['erp-push-drawing-btn', 'erp-channeltalk-push-as-btn', 'erp-channeltalk-push-picker-btn', 'erp-channeltalk-push-estimate-btn', 'erp-channeltalk-push-measurement-btn'];
const RESEND = `${PUSH_IDS.map((id) => `<button id="${id}"></button>`).join('')}
<div id="erpChannelPushResendModal"><h5 id="erp-channel-push-resend-title"></h5><textarea id="erp-channel-push-resend-note">옛 글</textarea><button id="erp-channel-push-resend-send-btn"></button></div>
<div id="erpChannelPushPickerModal"><button data-erp-push-kind="drawing"><b></b></button><button data-erp-push-kind=""></button></div>`;
const closeBox = (id: string) => el(`#${id}`).dispatchEvent(new Event('hidden.bs.modal'));

describe('PUSH 를 묻는 창', () => {
  it('보낸 기록을 읽고 적는다', async () => {
    const got = await same(['push'], { html: '' }, ({ note }) => {
      note('없음', call('erpHasPriorChannelPush', 'drawing'));
      call('erpMarkChannelPushSent', 'drawing', '2026-03-05T00:00:00Z');
      call('erpMarkChannelPushSent', 'drawing', '2026-03-06T00:00:00Z');
      call('erpMarkChannelPushSent', 'as');
      call('erpMarkChannelPushSent', 'nothing', '2026-03-07T00:00:00Z');
      for (const kind of ['drawing', 'measurement', 'as', 'estimate', 'measure_room', 'nothing']) {
        note(kind, [call('erpHasPriorChannelPush', kind), call('erpChannelPushHistoryKey', kind)]);
      }
      note('거절', ['재전송 시 변경 내용을 입력', '다른 말', null].map((m) => call('erpIsChannelPushResendNoteRequired', m)));
    });
    expect(got.text).toContain('channeltalk_push_drawing');
  });

  it('적어 보내면 그 글을, 빈 글이면 알리고 남으며, 그냥 닫으면 null 이다', async () => {
    const got = await same(['push'], { html: RESEND }, async ({ note, shot, settle }) => {
      note('첫', call('erpPromptChannelPushResendNote', 'as'));
      note('겹침', call('erpPromptChannelPushResendNote', 'as'));
      await settle();
      shot('열림');
      put('#erp-channel-push-resend-note', '   ');
      press('#erp-channel-push-resend-send-btn');
      shot('빈 글');
      put('#erp-channel-push-resend-note', '  문짝 색 바꿈 ');
      press('#erp-channel-push-resend-send-btn');
      await settle();
      note('둘째', call('erpPromptChannelPushResendNote', 'nothing'));
      await settle();
      closeBox('erpChannelPushResendModal');
      await settle();
      note('셋째', call('erpPromptChannelPushResendNote', 'drawing'));
    });
    expect(got.text).toContain('문짝 색 바꿈');
  });

  it.each([['  바뀜 '], [''], [null]])('창 도구가 없으면 입력 창으로 묻는다 (%s)', async (typed) => {
    await same(['push'], { html: RESEND, noBootstrap: true, typed }, ({ note }) => {
      note('글', call('erpPromptChannelPushResendNote', 'drawing'));
      note('종류', call('erpPromptChannelPushKind'));
      press('[data-erp-push-kind="drawing"]');
    });
  });

  it('창이 화면에 없으면 null 이다', async () => {
    await same(['push'], { html: '' }, ({ note }) => {
      note('글', call('erpPromptChannelPushResendNote', 'drawing'));
      note('종류', call('erpPromptChannelPushKind'));
    });
  });

  it('종류를 고르면 그 값을, 그냥 닫으면 null 을 돌려준다', async () => {
    const got = await same(['push'], { html: RESEND }, async ({ note, settle }) => {
      note('첫', call('erpPromptChannelPushKind'));
      note('겹침', call('erpPromptChannelPushKind'));
      press('[data-erp-push-kind="drawing"] b');
      await settle();
      note('둘째', call('erpPromptChannelPushKind'));
      closeBox('erpChannelPushPickerModal');
      await settle();
      note('셋째', call('erpPromptChannelPushKind'));
      press('[data-erp-push-kind=""]');
    });
    expect(got.text).toContain('["첫","drawing"]');
  });

  it('화면을 갈아 끼우면 새 창에는 듣기가 걸리지 않고, 묻던 일은 처음으로 돌아간다', async () => {
    await same(['push'], { html: RESEND }, async ({ note, shot, settle, swap }) => {
      note('글', call('erpPromptChannelPushResendNote', 'drawing'));
      note('종류', call('erpPromptChannelPushKind'));
      await settle();
      await swap(RESEND);
      note('다시 글', call('erpPromptChannelPushResendNote', 'drawing'));
      note('다시 종류', call('erpPromptChannelPushKind'));
      await settle();
      put('#erp-channel-push-resend-note', '바뀜');
      press('#erp-channel-push-resend-send-btn');
      press('[data-erp-push-kind="drawing"]');
      shot('누름');
    });
  });
});

const RECEIVE = (more = '') => `<div id="asReceiveModal">
<textarea id="as-receive-content"></textarea>
<input type="radio" name="as-receive-billing" id="b-free" value="free"><input type="radio" name="as-receive-billing" id="b-paid" value="paid"><input type="radio" name="as-receive-billing" id="b-off" value="off" disabled>
<input id="as-receive-amount"><div id="as-receive-recurrence-wrap" ${more}><input type="checkbox" id="as-receive-recurrence"></div>
<input type="checkbox" id="as-receive-installer-fault"><input type="file" id="as-receive-files" multiple><div id="as-receive-preview"></div></div>`;
const TARGET = { __erpAsReceiveTargetId: 7, __erpAsReceiveMode: 'new', __erpAsReceiveDraftKey: '7' };
const NOW = new Date(2026, 2, 5, 9, 20, 7).getTime();
const draft = (more: Record<string, unknown> = {}) => ({ key: '7:new', content: '경첩 흔들림', billing: 'paid', amount: '30000', recurrence: true, installerFault: true, files: [], savedAt: NOW, ...more });
const dbWith = (one?: Record<string, unknown>, broken?: Db['broken']): Db => ({ kept: new Map(one ? [['7:new', one]] : []), broken });
const api = () => Reflect.get(window, 'fomsAsReceiveDraft') as { restore: (id: number, mode: string) => Promise<boolean>; clear: (id: number) => unknown; scheduleSave: () => void };
const hidden = () => closeBox('asReceiveModal');
/** 옛 화면에서는 주문 공용 스크립트가 걸어 둔 함수를 부른다. */
const appendPage = () => ({ erpAppendAsReceiveFiles: oldParts(['erpAppendAsReceiveFiles']).erpAppendAsReceiveFiles });

describe('AS 접수 초안', () => {
  it('적는 대로 잠깐 뒤에 남기고, 비우면 지운다', async () => {
    const got = await same(['draft'], { html: RECEIVE(), page: TARGET }, async ({ shot, settle }) => {
      put('#as-receive-content', '문이 안 닫힘');
      await settle(100);
      put('#as-receive-content', '문이 안 닫혀요');
      await settle(399);
      shot('아직');
      await settle(1);
      shot('남김');
      for (const [id, value] of [['#as-receive-amount', '100'], ['#as-receive-content', '']] as const) put(id, value);
      await settle();
      shot('금액만');
      put('#as-receive-amount', '');
      await settle();
      shot('비움');
      tick('#as-receive-recurrence', true);
      await settle();
      shot('재발만');
      tick('#as-receive-recurrence', false);
      tick('#as-receive-installer-fault', true);
      await settle();
      shot('시공 책임만');
      tick('#as-receive-installer-fault', false);
      tick('#b-free', true);
    });
    expect(got.text).toContain('문이 안 닫혀요');
  });

  it('붙여 넣은 사진과 차례를 바꾼 사진을 남긴다', async () => {
    const clip = [new File(['a'], '하나.png')];
    await same(['draft'], { html: RECEIVE(), page: { ...TARGET, __erpAsReceiveClipboardFiles: clip } }, async ({ shot, settle }) => {
      api().scheduleSave();
      await settle();
      shot('붙여 넣음');
      Reflect.set(el('#as-receive-preview'), '_asOrder', { getFiles: () => [new File(['b'], '둘.png')] });
      api().scheduleSave();
    });
  });

  it('창이 닫히면 바로 남기고, 페이지를 벗어날 때는 열려 있을 때만 남긴다', async () => {
    await same(['draft'], { html: RECEIVE(), page: TARGET }, async ({ shot, settle }) => {
      el<HTMLTextAreaElement>('#as-receive-content').value = '닫기 전 글';
      window.dispatchEvent(new Event('pagehide'));
      await settle(0);
      shot('닫힌 창');
      el('#asReceiveModal').classList.add('show');
      window.dispatchEvent(new Event('pagehide'));
      await settle(0);
      shot('열린 창');
      put('#as-receive-content', '마지막 글');
      hidden();
      await settle(0);
      shot('닫음');
    });
  });

  it.each([
    ['접수가 끝남', { ...TARGET, __erpAsReceiveSubmitted: true }],
    ['초안 표시 없음', { ...TARGET, __erpAsReceiveDraftKey: '' }],
    ['주문 번호 없음', { ...TARGET, __erpAsReceiveTargetId: 0 }],
    ['접수 방식 없음', { ...TARGET, __erpAsReceiveMode: '' }],
  ])('남기지 않는다: %s', async (_, page) => {
    const got = await same(['draft'], { html: RECEIVE(), page }, () => { put('#as-receive-content', '글'); });
    expect(got.db.size).toBe(0);
  });

  it('남긴 것을 칸에 되살린다', async () => {
    const page = { ...TARGET, ...appendPage() };
    const files = [new File(['a'], '하나.png')];
    const got = await same(['draft'], { html: RECEIVE(), page, db: dbWith(draft({ files })) }, async ({ note, settle }) => {
      el('#as-receive-content').addEventListener('change', () => asked.push(['바뀜']));
      el('#asReceiveModal').addEventListener('change', (ev) => asked.push(['고름', (ev.target as Element).id]));
      note('되살림', api().restore(7, 'new'));
      await settle();
    });
    expect(got.text).toContain('["되살림",true]');
  });

  it.each([
    ['고를 수 없는 비용', draft({ billing: 'off', content: 3, amount: '' }), RECEIVE('class="d-none"')],
    ['모르는 비용', draft({ billing: 'x', files: '없음', recurrence: false, installerFault: false }), RECEIVE()],
    ['잠긴 금액 칸', draft(), RECEIVE().replace('id="as-receive-amount"', 'id="as-receive-amount" disabled')],
    ['칸이 없는 화면', draft(), '<div id="asReceiveModal"></div>'],
  ])('되살릴 때 맞지 않는 칸은 둔다: %s', async (_, one, html) => {
    await same(['draft'], { html, page: TARGET, db: dbWith(one) }, ({ note }) => { note('되살림', api().restore(7, 'new')); });
  });

  it.each([
    ['이레 지남', draft({ savedAt: NOW - 8 * 86400000 }), TARGET],
    ['남긴 때 없음', draft({ savedAt: 0 }), TARGET],
    ['다른 주문을 엶', draft(), { ...TARGET, __erpAsReceiveTargetId: 8 }],
    ['접수가 끝남', draft(), { ...TARGET, __erpAsReceiveSubmitted: true }],
    ['초안 없음', undefined, TARGET],
  ])('되살리지 않는다: %s', async (_, one, page) => {
    const got = await same(['draft'], { html: RECEIVE(), page, db: dbWith(one) }, async ({ note, settle }) => {
      note('되살림', api().restore(7, 'new'));
      await settle();
    });
    expect(got.text).toContain('["되살림",false]');
  });

  it('접수에 성공하면 세 접수 방식의 초안을 지우고 기다리던 저장도 거둔다', async () => {
    const db = dbWith(draft());
    db.kept.set('7:edit', draft()).set('7:reintake', draft()).set('8:new', draft());
    const got = await same(['draft'], { html: RECEIVE(), page: TARGET, db }, async () => {
      put('#as-receive-content', '기다리던 글');
      api().clear(7);
    });
    expect([...got.db.keys()]).toEqual(['8:new']);
  });

  it.each([['open'], ['blocked'], ['throw'], ['tx'], ['store'], ['none']] as const)('저장 칸이 안 되면 조용히 넘긴다: %s', async (broken) => {
    await same(['draft'], { html: RECEIVE(), page: TARGET, db: dbWith(draft(), broken) }, async ({ note, settle }) => {
      note('되살림', api().restore(7, 'new'));
      put('#as-receive-content', '글');
      await settle();
    });
  });

  it('문서를 읽는 중이면 다 읽은 뒤에 묶고, 화면을 갈아 끼우면 새 창에 다시 묶는다', async () => {
    await same(['draft'], { html: RECEIVE(), page: TARGET, loading: true }, async ({ shot, settle, swap }) => {
      put('#as-receive-content', '아직 안 묶임');
      await settle();
      shot('읽는 중');
      document.dispatchEvent(new Event('DOMContentLoaded'));
      document.dispatchEvent(new Event('DOMContentLoaded'));
      put('#as-receive-content', '묶임');
      await settle();
      shot('묶임');
      await swap(RECEIVE());
      document.dispatchEvent(new Event('DOMContentLoaded'));
      put('#as-receive-content', '새 창의 글');
      await settle();
    });
  });
});

const ROUNDS = [
  { no: 1, sent_label: '3/1 보냄', files: [
    { name: '앞 <도면>', filename: 'a.png', is_image: true, thumbnail_url: '/t/a', view_url: '/v/a', download_url: '/d/a', key: 'k/a' },
    { name: '설명', filename: 'b.pdf', is_pdf: true, view_url: '/v/b', download_url: '/d/b' }] },
  { no: 2, files: [
    { name: '옆', filename: 'c.png', is_image: true, view_url: '/v/c', download_url: '/d/c' },
    { name: '기타', filename: 'd.bin', view_url: '/v/d', download_url: '/d/d' }] },
  { no: 3, files: [] }, null, { no: 4 },
];
const PHOTOS = [
  { id: 1, file_type: 'image', filename: '사진"1".png', mid_url: '/m/1', view_url: '/v/1', download_url: '/d/1', as_kind: 'reception', category: 'as' },
  { id: 2, file_type: 'image', filename: '사진2.png', thumbnail_view_url: '/t/2', category: 'as', can_delete: true },
  { id: 3, file_type: 'image', filename: '사진3.png', view_url: '/v/3', category: 'as' },
  { id: 4, file_type: 'video', filename: '영상.mp4', category: 'as' },
  { id: 5, file_type: 'file', filename: '', category: 'as' },
];
const PREVIEW = '<div id="box"></div><div id="erpAttachmentPreviewModal"><div id="erp-attachment-preview-body"></div><a id="erp-attachment-preview-download"></a></div>';
const rounds = () => Reflect.get(window, 'erpAsRounds') as { set: (list: unknown) => void; count: () => number; sectionHtml: (label: string, photos: unknown[]) => string };
const roundPage = () => ({
  ...oldParts(['erpCanDeleteAttachment', 'erpSyncAttachmentPreviewActions', 'erpAsKindBadgeHtml', 'erpEnsureAttachmentPreviewModalZoomReset']),
  fomsBindAttachmentPreviewImageZoom: (body: Element, options: { ensureModalReset: () => void; fullscreen: () => unknown }) => {
    asked.push(['확대 묶음', body.id, typeof options.ensureModalReset, options.fullscreen()]);
  },
});

describe('AS 도면 묶음', () => {
  it('차수별 도면과 AS 사진을 그리고, 누르면 크게 연다', async () => {
    const got = await same(['rounds'], { html: PREVIEW, page: roundPage() }, ({ note }) => {
      note('빈 것', [rounds().count(), rounds().sectionHtml('AS', [])]);
      rounds().set('아님');
      note('아님', rounds().count());
      rounds().set(ROUNDS);
      note('수', rounds().count());
      el('#box').innerHTML = rounds().sectionHtml('AS <사진>', PHOTOS);
      for (let i = 0; i < 4; i += 1) press(`[data-as-round-file="${i}"]`);
      el('#box').innerHTML += '<button data-as-round-file="99"></button>';
      press('[data-as-round-file="99"]');
      press('#box');
    });
    expect(got.text).toContain('확대 묶음');
    expect(got.text).toContain('/m/1');
  });

  it('미리보기 창이 없는 화면과 확대 도구가 없는 화면', async () => {
    const page = { ...roundPage(), fomsBindAttachmentPreviewImageZoom: undefined };
    for (const html of ['<div id="box"></div>', PREVIEW, PREVIEW.replace('<a id="erp-attachment-preview-download"></a>', '')]) {
      await same(['rounds'], { html, page }, () => {
        rounds().set(ROUNDS);
        el('#box').innerHTML = rounds().sectionHtml('AS', []);
        press('[data-as-round-file="0"]');
      });
    }
  });

  it('화면을 갈아 끼워도 받아 둔 도면이 남고 누름은 한 번만 듣는다', async () => {
    await same(['rounds'], { html: PREVIEW, page: roundPage() }, async ({ swap }) => {
      rounds().set(ROUNDS);
      await swap(PREVIEW);
      el('#box').innerHTML = rounds().sectionHtml('AS', []);
      press('[data-as-round-file="1"]');
    });
  });
});

const PANEL = '<div id="erp-as-drawing-panel" class="d-none" data-order-id="7"></div>';
const ROUND = { no: 2, status: 'TRANSFERRED', memo: '홍길동 님 댁 문짝', files: [
  { view_url: '/v/a', small_url: '/s/a', key: 'a.png', name: '앞' }, { view_url: '/v/b', key: 'b.PDF' }, { view_url: '/v/c' }] };
const listed = (more: Record<string, unknown> = {}) => ({ success: true, data: { rounds: [{ no: 1 }, ROUND], can_review: true, workbench_url: '/w/7', ...more } });

describe('AS 도면 확인 칸', () => {
  it.each([
    ['확인할 수 있음', listed()],
    ['보기만', listed({ can_review: false, workbench_url: '', current: { no: 1, status: 'ODD', files: [] } })],
    ['상태 없음', listed({ current: { no: 3 } })],
    ['차수 없음', { success: true, data: { rounds: [] } }],
    ['내용 없음', { success: true }],
    ['거절', { success: false, message: '안 됨' }],
    ['글이 아닌 답', '<html>'],
    ['빈 답', 'null'],
    ['끊김', 'down'],
  ])('불러온 것을 그린다: %s', async (_, answer) => {
    await same(['drawing'], { html: PANEL, answers: [answer] }, () => {});
  });

  it('확인하면 보내고 다시 읽는다', async () => {
    const got = await same(['drawing'], { html: PANEL, answers: [listed(), { success: true }, listed({ can_review: false })] }, async ({ shot }) => {
      press('[data-erp-as-act="confirm"]');
      shot('보내는 중');
    });
    expect(got.text).toContain('확인했어요.');
    expect(got.text).toContain('/api/orders/7/drawing/as/confirm');
  });

  it('확인을 그만두면 보내지 않는다', async () => {
    await same(['drawing'], { html: PANEL, answers: [listed()], say: false }, () => { press('[data-erp-as-act="confirm"]'); });
  });

  it('고쳐 달라고 할 때는 까닭을 받고, 거절되면 그 말을 보여 준다', async () => {
    const answers = [listed(), { success: false, error: '이미 처리됨' }, 'down', {}, { success: true }, listed({ can_review: false })];
    const got = await same(['drawing'], { html: PANEL, answers }, async ({ shot, settle }) => {
      press('[data-erp-as-act="revision-open"]');
      shot('펼침');
      press('[data-erp-as-act="revision"]');
      shot('까닭 없음');
      put('#erp-as-revision-reason', '  문짝 폭 ');
      for (const name of ['서버 거절', '끊김', '말 없는 거절', '성공']) {
        press('[data-erp-as-act="revision"]');
        shot(`${name} 보내는 중`);
        await settle();
        shot(name);
      }
    });
    expect(got.text).toContain('고쳐 달라고 보냈어요.');
  });

  it('모르는 단추와 빈 자리를 누르면 아무 일도 없다', async () => {
    await same(['drawing'], { html: PANEL, answers: [listed()] }, () => {
      el('#erp-as-drawing-panel').insertAdjacentHTML('beforeend', '<button data-erp-as-act="other"></button>');
      press('[data-erp-as-act="other"]');
      const click = new MouseEvent('click', { bubbles: true, cancelable: true });
      el('[data-erp-as-act="other"]').dispatchEvent(click);
      asked.push(['누름을 막음', click.defaultPrevented]);
      press('#erp-as-drawing-panel');
    });
  });

  it.each([['칸 없음', ''], ['주문 번호 없음', '<div id="erp-as-drawing-panel"></div>']])('%s 이면 부르지 않는다', async (_, html) => {
    await same(['drawing'], { html }, () => {});
  });

  it('문서를 읽는 중이면 다 읽은 뒤에 한 번만 부르고, 갈아 끼운 새 칸은 채우지 않는다', async () => {
    await same(['drawing'], { html: PANEL, loading: true, answers: [listed()] }, async ({ shot, settle, swap }) => {
      shot('읽는 중');
      document.dispatchEvent(new Event('DOMContentLoaded'));
      document.dispatchEvent(new Event('DOMContentLoaded'));
      await settle();
      shot('읽음');
      await swap(PANEL);
      document.dispatchEvent(new Event('DOMContentLoaded'));
    });
  });

  it('확인한 답의 번호를 화면이 이어받는다', async () => {
    const answers = [listed(), { success: true, data: { base_mutation_version: 3, mutation_version: 4 } }, listed()];
    const config = '<div id="erp-order-config" data-order-id="7" data-erp-order-enabled="true" data-erp-order-draft-mode="false"></div>';
    await run('new', ['drawing'], { html: config + PANEL, answers }, async ({ settle }) => {
      const { syncErpOrderGlobalsFromDom } = await import('../../../frontend/order_edit/shared/order-id');
      syncErpOrderGlobalsFromDom();
      window.__erpLastMutationVersion = 3;
      press('[data-erp-as-act="confirm"]');
      await settle();
      expect(window.__erpLastMutationVersion).toBe(4);
    });
  });
});
