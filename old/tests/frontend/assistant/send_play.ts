/** 보내기 · 수정 화면을 띄워 옛 스크립트와 새 스크립트를 똑같이 눌러 보는 도구. 일어난 일을 온 차례대로 적는다. */

import { readFileSync } from 'node:fs';
import { expect, vi } from 'vitest';

const OLD_SCRIPTS = ['send-screen', 'edit-detail'].map((name) => readFileSync(`static/js/cs-agent/${name}.js`, 'utf8'));
const OLD_NAMES = ['__FOMS_CS_SEND_BOUND', '__FOMS_CS_EDIT_DETAIL_BOUND', 'FOMS_CS_SEND', 'FOMS_CS_EDIT_DETAIL'];

/** 서버가 줄 답 하나. */
export type Answer = () => Response | Promise<Response>;
/** 직원이 하는 일 하나. */
export type Act = () => unknown;
/** 적어 둔 일 한 줄. 첫 칸이 무슨 일인지이다. */
export type Step = [string, ...unknown[]];

export interface Scene {
  html: string;
  /** 주소마다 줄 답. 차례대로 주고, 다 쓰면 마지막 답을 되풀이한다. */
  answers?: Record<string, Answer[]>;
  /** 물음 창마다 누를 답. 다 쓰면 '확인'을 누른다. */
  confirms?: boolean[];
  /** 화면을 재는 동안 스크롤이 밀리는 브라우저. */
  jumpy?: boolean;
  /** 부드럽게 굴리기를 모르는 옛 브라우저. */
  noSmooth?: boolean;
  /** 그림을 바로 읽는 함수가 없는 옛 브라우저. */
  noBitmap?: boolean;
}

interface ScreenParts {
  mode?: 'send' | 'edit';
  detail?: boolean;
  photos?: boolean;
  checking?: boolean;
  token?: string;
  limits?: string;
}

const DETAIL = (photos: boolean, limits: string): string => `
  <details data-cs-detail open data-detail-url="/detail" data-photo-url="/photos" data-photos="${photos ? '1' : '0'}" data-limits='${limits}'>
    <textarea id="detail" data-cs-detail-text data-cs-autosize></textarea>
    ${photos ? '<div id="drop" data-cs-detail-drop><input type="file" id="file" data-cs-detail-file multiple></div><ul data-cs-detail-photos></ul>' : ''}
    <button id="again" class="d-none" data-cs-detail-save>이유 · 사진 다시 저장</button>
  </details>`;

/** 템플릿이 그리는 화면에서 스크립트가 보는 자리만 남긴 것. */
export function screenHtml({ mode = 'edit', detail = false, photos = true, checking = false, token = 't-1',
  limits = '{"maxDetail":1000,"maxPhotos":2,"maxBytes":100}' }: ScreenParts = {}): string {
  return `<main data-cs-send data-mode="${mode}" data-token="${token}" data-memo-id="m-1" data-checking="${checking ? '1' : '0'}"
      data-send-url="/send" data-discard-url="/discard" data-rewrite-url="/rewrite" data-reconcile-url="/reconcile" data-status-url="/status">
    ${mode === 'edit' ? `<textarea id="text" data-cs-send-text data-cs-autosize>합성 초안</textarea>
    <select id="reason" data-cs-send-reason><option value="">고르지 않음</option><option value="tone">말투</option></select>
    ${detail ? DETAIL(photos, limits) : ''}
    <textarea id="note" data-cs-rewrite-note data-cs-autosize></textarea>
    <button id="rewrite" data-cs-rewrite-go>AI 다시 쓰기</button>` : ''}
    <div data-cs-send-notice><div class="alert d-none" data-cs-send-msg></div><ul class="d-none" data-cs-send-warnings></ul>
    ${detail ? '<p class="d-none" data-cs-detail-status></p>' : ''}</div>
    <button id="go" data-cs-send-go>보내기</button><button id="discard" data-cs-discard>버리기</button>
    <button id="locked" disabled>처음부터 잠긴 단추</button>
  </main>`;
}

export const byId = <T extends HTMLElement = HTMLElement>(id: string): T => document.getElementById(id) as T;
export const click = (id: string): Act => () => { byId(id).click(); };
export const type = (id: string, value: string): Act => () => {
  byId<HTMLTextAreaElement>(id).value = value;
  byId(id).dispatchEvent(new Event('input', { bubbles: true }));
};
export const pass = (ms: number): Act => () => vi.advanceTimersByTimeAsync(ms);

let seen: Step[] = [];
let undo: (() => void)[] = [];
export const note = (...step: Step): void => { seen.push(step); };

/** 화면이 문서와 창에 건 것은 화면을 치워도 남는다. 적어 두었다가 뗀다. */
function rememberListeners(target: Document | Window): void {
  const add = target.addEventListener.bind(target) as (...words: unknown[]) => void;
  vi.spyOn(target as Document, 'addEventListener').mockImplementation((...words: unknown[]) => {
    add(...words);
    undo.push(() => { target.removeEventListener(words[0] as string, words[1] as EventListener); });
  });
}

export function leave(): void {
  undo.forEach((one) => { one(); });
  undo = [];
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  OLD_NAMES.forEach((name) => { Reflect.deleteProperty(window, name); });
  document.body.innerHTML = '';
}

/** happy-dom 은 덧붙인 파일 이름을 버리므로, 양식에 넣은 그대로를 따로 적어 둔다. */
const forms = new WeakMap<FormData, unknown[]>();
function rememberForms(): void {
  vi.spyOn(FormData.prototype, 'append').mockImplementation(function (this: FormData, ...words: unknown[]) {
    forms.set(this, [...(forms.get(this) ?? []), words.map((word) => (word instanceof Blob ? [word.type, word.size] : word))]);
  });
}

function bodyOf(init: RequestInit): unknown {
  return init.body instanceof FormData ? { ...init, body: forms.get(init.body) } : init;
}

function look(when: string): void {
  const page = document.body.cloneNode(true) as HTMLElement;
  page.querySelector('[data-cs-send]')?.removeAttribute('data-started');
  const typed = Array.from(document.querySelectorAll('textarea, select, input'), (one) => {
    const box = one as HTMLInputElement;
    return [box.type === 'file' ? '' : box.value, box.checked];
  });
  note(when, page.innerHTML, typed);
}

function stubBrowser(scene: Scene): void {
  const answers = new Map(Object.entries(scene.answers ?? {}).map(([url, list]) => [url, [...list]]));
  const confirms = [...(scene.confirms ?? [])];
  vi.stubGlobal('confirm', (text: string) => { note('물음', text); return confirms.shift() ?? true; });
  vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
    note('보냄', url, bodyOf(init));
    look('보내는 동안');
    const list = answers.get(url);
    if (!list) throw new Error(`답을 정하지 않은 요청입니다: ${url}`);
    return (list.length > 1 ? list.shift()! : list[0]!)();
  });
  vi.stubGlobal('requestAnimationFrame', (frame: () => void) => { note('다음 그림에 맞춤'); return setTimeout(frame, 16); });
  vi.spyOn(window.location, 'reload').mockImplementation(() => { note('다시 읽기'); });
  vi.spyOn(window, 'scrollTo').mockImplementation((...words: unknown[]) => { note('스크롤을 되돌림', ...words); });
  vi.spyOn(Element.prototype, 'scrollIntoView').mockImplementation((how) => {
    if (scene.noSmooth && typeof how === 'object') throw new TypeError('모르는 값');
    note('보이게 굴림', how);
  });
  vi.spyOn(Element.prototype, 'scrollHeight', 'get').mockImplementation(function (this: Element) {
    return 20 * (this as HTMLTextAreaElement).value.split('\n').length;
  });
  vi.spyOn(window, 'getComputedStyle').mockReturnValue({ borderTopWidth: '1px', borderBottomWidth: '1px', maxHeight: '90px' } as CSSStyleDeclaration);
  let scrolled = 0;
  vi.spyOn(window, 'pageYOffset', 'get').mockImplementation(() => (scene.jumpy ? (scrolled += 5) : 0));
  stubPictures(scene);
  rememberForms();
}

/** 이름이 `넓이x높이[-투명].…` 인 파일을 그 크기의 그림으로 읽는다. 이름에 `깨짐` 이 있으면 읽지 못한다. */
function stubPictures(scene: Scene): void {
  let made = 0;
  let clear = false;
  const read = (file: File): { width: number; height: number } => {
    if (file.name.includes('깨짐')) throw new Error('깨진 그림');
    clear = file.name.includes('투명');
    const [width, height] = file.name.split(/[x.-]/).map(Number);
    return { width: width!, height: height! };
  };
  const files = new Map<string, File>();
  vi.spyOn(URL, 'createObjectURL').mockImplementation((blob) => {
    const url = `blob:${made += 1}`;
    if (blob instanceof File) files.set(url, blob);
    return url;
  });
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation((url) => { note('그림 주소를 놓음', url); });
  if (!scene.noBitmap) {
    vi.stubGlobal('createImageBitmap', async (file: File, how: unknown) => { note('그림 읽기', file.name, how); return read(file); });
  } else {
    vi.stubGlobal('createImageBitmap', undefined);
  }
  vi.stubGlobal('Image', class {
    width = 0; height = 0; onload = (): void => undefined; onerror = (): void => undefined;
    set src(url: string) {
      setTimeout(() => {
        try { Object.assign(this, read(files.get(url)!)); } catch { this.onerror(); return; }
        this.onload();
      }, 0);
    }
  });
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockImplementation((() => ({
    drawImage: function (this: Record<string, unknown>, ...words: unknown[]) {
      note('그림 그리기', this.imageSmoothingEnabled, this.imageSmoothingQuality, ...words.slice(1));
    },
    getImageData: () => ({ data: [0, 0, 0, 255, 0, 0, 0, clear ? 10 : 255] }),
  })) as never);
  vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation(function (this: HTMLCanvasElement, done, kind, quality) {
    note('그림 줄이기', this.width, this.height, kind, quality);
    // 넓이 7 은 브라우저가 만들지 못한 그림, 넓이 8 은 줄여도 큰 그림으로 친다.
    done(this.width === 7 ? null : new Blob(['x'.repeat(this.width === 8 ? 101 : 100)], { type: kind! }));
  });
}

async function play(run: () => Promise<void>, acts: Act[], scene: Scene): Promise<Step[]> {
  leave();
  seen = [];
  vi.useFakeTimers({ now: 1_000_000, toFake: ['setTimeout', 'clearTimeout', 'Date'] });
  document.body.innerHTML = scene.html;
  stubBrowser(scene);
  rememberListeners(document);
  rememberListeners(window);
  await run();
  look('띄운 뒤');
  for (const act of acts) {
    const done = act();
    look('누른 바로 뒤');
    await done;
    await vi.advanceTimersByTimeAsync(1);
    look('답을 받은 뒤');
  }
  await vi.advanceTimersByTimeAsync(300_000);
  look('끝');
  return seen;
}

const runOld = async (): Promise<void> => { OLD_SCRIPTS.forEach((script) => { new Function(script)(); }); };
const runNew = async (): Promise<void> => {
  vi.resetModules();
  await import('../../../frontend/assistant/send/send');
};

/** 두 스크립트가 같은 일을 했는지 보고, 새 스크립트가 한 일을 돌려준다. 화면은 끝난 그대로 남겨 둔다. */
export async function bothDid(acts: Act[], scene: Scene): Promise<Step[]> {
  const old = await play(runOld, acts, scene);
  const now = await play(runNew, acts, scene);
  expect(now).toEqual(old);
  return now;
}

/** 그 주소로 보낸 것. */
export const sentTo = (steps: Step[], url: string): RequestInit[] => steps.filter((step) => step[0] === '보냄' && step[1] === url).map((step) => step[2] as RequestInit);
export const happened = (steps: Step[], what: string): Step[] => steps.filter((step) => step[0] === what);
/** 지금 화면의 알림 칸 — [빛깔, 글]. */
export const notice = (selector = '[data-cs-send-msg]'): [string, string] => {
  const box = document.querySelector(selector)!;
  return [/(?:alert|status)-+(\w+)$/.exec(box.className)?.[1] ?? '', box.textContent ?? ''];
};
/** 지금 누를 수 없는 것의 id. */
export const lockedIds = (): string[] => Array.from(document.querySelectorAll('button, textarea, select, input'))
  .filter((one) => (one as HTMLButtonElement).disabled).map((one) => one.id);
