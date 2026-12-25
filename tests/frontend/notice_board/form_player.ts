/** 공지 쓰기 · 고치기 화면을 옛 스크립트나 새 스크립트로 열고, 한 일마다 화면과 맡아 둔 글을 적는다. */
import { afterEach, beforeEach, expect, vi } from 'vitest';
import draftText from '../../../static/js/admin/notices-draft.js?raw';
import formText from '../../../static/js/admin/notices-form.js?raw';
import imagesText from '../../../static/js/admin/notices-images.js?raw';
import formPage from '../../../templates/notice_board/admin_form.html?raw';
import { plainHtml } from '../support/screen';
import { nextTurn } from '../support/turn';

export type Reply = () => Response | Promise<Response>;
export type Which = 'old' | 'new';
export type Steps = (player: Player) => Promise<unknown>;

interface Setup {
  mode?: 'new' | 'edit';
  notice?: unknown;
  /** 받는 사람 화면의 사진 줄 스크립트가 실려 있는지. */
  hasGallery?: boolean;
  /** 화면을 열기 전에 할 일. 맡아 둔 글을 미리 넣을 때 쓴다. */
  before?: () => void;
  /** 받는 쪽 목록의 답. */
  options?: Reply;
}

type Page = Window & Record<'FomsNoticeForm' | 'FomsNoticeImages' | 'FomsNoticeDraft' | 'FomsNoticeGallery', unknown>;

export const NEW_KEY = 'foms-notice-draft:new';
export const START = new Date('2026-12-10T12:00:00');

export const json = (body: unknown, status = 200): Reply => () => new Response(JSON.stringify(body), { status });
export const good = (data: unknown): Reply => json({ success: true, data });
export const cut: Reply = () => { throw new TypeError('Failed to fetch'); };

/** 저장과 목록 읽기가 함께 겪는 나쁜 답. */
export const BAD: [string, Reply][] = [
  ['끊김', cut],
  ['JSON 아님', () => new Response('<b>점검 중</b>', { status: 502 })],
  ['null', json(null)],
  ['글자', json('글')],
  ['까닭 있음', json({ success: false, error: '권한이 없어요 <b>' }, 403)],
  ['까닭 없음', json({}, 500)],
  ['200 인데 실패', json({ success: false })],
  ['500 인데 성공', json({ success: true, data: {} }, 500)],
  ['까닭이 묶음', json({ success: false, error: { code: 'X' } }, 400)],
];

export const OPTIONS = {
  teams: [{ code: 'CS', label: 'CS <팀>' }, { code: 'SALES' }],
  partners: [{ id: 12, name: '가나' }, { id: 3 }],
  counts: { staff_all: 9, by_team: { CS: 4, SALES: '2' }, partner_all: 5, by_org: { 12: 3 } },
};

export function photo(name: string): Record<string, unknown> {
  return {
    key: `k/${name}`, thumb_key: `t/${name}`, name, width: 10, height: 20, size: 30,
    preview_url: `/files/${name}`, thumb_url: `/thumbs/${name}`, extra: '더 온 값',
  };
}

export function file(name: string, type = '', size?: number): File {
  const made = new File(['x'], name, { type });
  if (size !== undefined) Object.defineProperty(made, 'size', { value: size });
  return made;
}

let undo: (() => void)[] = [];

/** 창과 문서에 건 듣기는 다음 화면까지 남는다. 화면을 닫을 때 떼려고 적어 둔다. */
function trackListeners(): void {
  for (const target of [window, document]) {
    const original = target.addEventListener;
    const add = original.bind(target) as Window['addEventListener'];
    target.addEventListener = ((type: string, listener: EventListener, options?: boolean) => {
      add(type, listener, options);
      undo.push(() => target.removeEventListener(type, listener, options));
    }) as typeof target.addEventListener;
    undo.push(() => { target.addEventListener = original; });
  }
}

function close(): void {
  undo.reverse().forEach((act) => act());
  undo = [];
  const page = window as unknown as Partial<Page>;
  delete page.FomsNoticeForm;
  delete page.FomsNoticeImages;
  delete page.FomsNoticeDraft;
  delete page.FomsNoticeGallery;
  document.body.innerHTML = '';
}

function drawnGallery(box: HTMLElement, photos: unknown[]): void {
  box.hidden = !photos.length;
  box.textContent = JSON.stringify(photos);
}

function sentBody(body: unknown): unknown {
  if (!(body instanceof FormData)) return body;
  return Array.from(body.entries(), ([name, value]) => [name, value instanceof File ? value.name : value]);
}

export class Player {
  readonly log: unknown[] = [];
  readonly replies: Reply[] = [];
  readonly place = { href: '/admin/notices/new' };

  constructor(private readonly which: Which) {
    vi.resetModules();
    trackListeners();
    vi.stubGlobal('location', this.place);
    vi.stubGlobal('fetch', async (url: string, init: RequestInit) => {
      this.log.push(['요청', init.method, url, init.credentials, init.headers, sentBody(init.body)]);
      const reply = this.replies.shift();
      if (!reply) throw new Error('답을 정하지 않은 요청');
      return reply();
    });
    HTMLElement.prototype.scrollIntoView = (how) => { this.log.push(['보이게 올림', how]); };
  }

  async open({ mode = 'new', notice, hasGallery = true, before, options = good(OPTIONS) }: Setup): Promise<void> {
    document.body.innerHTML = plainHtml(formPage);
    const root = this.find('[data-notice-form]');
    root.setAttribute('data-mode', mode);
    root.setAttribute('data-api-url', '/api/admin/notices');
    root.setAttribute('data-options-url', '/api/admin/notices/audience-options');
    root.setAttribute('data-page-base', '/admin/notices');
    root.setAttribute('data-notice', typeof notice === 'string' ? notice : JSON.stringify(notice ?? {}));
    this.find('[data-notice-images-field]').setAttribute('data-max', '3');
    if (hasGallery) (window as unknown as Page).FomsNoticeGallery = { render: drawnGallery };
    before?.();
    this.replies.push(options);
    if (this.which === 'old') for (const text of [draftText, imagesText, formText]) new Function(text.replace(/\r\n/g, '\n'))();
    else await import('../../../frontend/notice_board/admin/main');
    await this.wait('열림');
  }

  find<T extends HTMLElement>(selector: string): T {
    const node = document.querySelector<T>(selector);
    if (!node) throw new Error(`${selector} 이(가) 없습니다.`);
    return node;
  }

  note(word: string): void {
    const fields = Array.from(document.querySelectorAll<HTMLInputElement>('input, textarea'), (field) => (
      field.type === 'file' ? '' : [field.value, field.checked]));
    const off = Array.from(document.querySelectorAll('button'), (button) => button.disabled);
    const albums = Array.from(document.querySelectorAll('.foms-notice-upload__thumb'), (box) => (
      (box as HTMLElement & { __fomsImages?: unknown }).__fomsImages));
    this.log.push([word, document.body.innerHTML.replace(' data-started="true"', ''), fields, off, albums, this.kept(), this.place.href]);
  }

  /** 이 탭에 남은 것 모두. */
  private kept(): unknown {
    try {
      const store = window.sessionStorage;
      return Array.from({ length: store.length }, (_, at) => [store.key(at), store.getItem(store.key(at) ?? '')]);
    } catch {
      return '막힘';
    }
  }

  /** 누른 바로 뒤에 미뤄 둔 저장까지 마치고 적는다. */
  async wait(word: string): Promise<void> {
    for (let turn = 0; turn < 6; turn += 1) await nextTurn();
    vi.runAllTimers();
    this.note(word);
  }

  async click(selector: string, ...replies: Reply[]): Promise<void> {
    this.replies.push(...replies);
    // 링크를 눌러도 시험 창이 다른 주소로 가지 않게 한다.
    const event = new MouseEvent('click', { bubbles: true, cancelable: true });
    if (this.find(selector).closest('a[href]')) event.preventDefault();
    this.find(selector).dispatchEvent(event);
    this.note(`${selector} 누른 바로 뒤`);
    await this.wait(`${selector} 누름`);
  }

  async write(name: string, value: string): Promise<void> {
    const field = this.find<HTMLInputElement>(`[data-notice-field="${name}"]`);
    field.value = value;
    field.dispatchEvent(new Event('input', { bubbles: true }));
    this.note(`${name} 쓰는 중`);
    field.dispatchEvent(new Event('change', { bubbles: true }));
    await this.wait(`${name} 다 씀`);
  }

  async check(selector: string, isOn = true): Promise<void> {
    const field = this.find<HTMLInputElement>(selector);
    field.checked = isOn;
    // happy-dom 은 ':checked' 로 찾은 것을 기억해 두고, 요소가 들고 나야 다시 찾는다.
    const poke = document.createElement('i');
    this.find('[data-notice-form-el]').append(poke);
    poke.remove();
    field.dispatchEvent(new Event('change', { bubbles: true }));
    await this.wait(`${selector} ${isOn}`);
  }

  async submit(...replies: Reply[]): Promise<void> {
    this.replies.push(...replies);
    const event = new Event('submit', { bubbles: true, cancelable: true });
    this.find('[data-notice-form-el]').dispatchEvent(event);
    this.note(`저장 누른 바로 뒤 ${event.defaultPrevented}`);
    await this.wait('저장 뒤');
  }

  async pick(files: File[], ...replies: Reply[]): Promise<void> {
    this.replies.push(...replies);
    const input = this.find<HTMLInputElement>('[data-images-input]');
    Object.defineProperty(input, 'files', { value: files, configurable: true });
    input.dispatchEvent(new Event('change', { bubbles: true }));
    this.note('사진 고른 바로 뒤');
    await this.wait('사진 고름');
  }

  async drag(type: string, files?: File[], ...replies: Reply[]): Promise<void> {
    this.replies.push(...replies);
    const event = new Event(type, { bubbles: true, cancelable: true });
    if (files) Object.defineProperty(event, 'dataTransfer', { value: { files } });
    this.find('[data-images-drop]').dispatchEvent(event);
    this.note(`${type} 바로 뒤 ${event.defaultPrevented}`);
    await this.wait(type);
  }

  /** 화면이 가려지거나 다시 보인다. */
  async turnTo(state: 'hidden' | 'visible'): Promise<void> {
    vi.spyOn(document, 'visibilityState', 'get').mockReturnValue(state);
    document.dispatchEvent(new Event('visibilitychange'));
    await this.wait(state);
  }

  async leave(): Promise<void> {
    window.dispatchEvent(new Event('pagehide'));
    await this.wait('떠남');
  }
}

export async function play(which: Which, setup: Setup, steps: Steps): Promise<Player> {
  close();
  vi.setSystemTime(START);
  const player = new Player(which);
  await player.open(setup);
  await steps(player);
  return player;
}

/** 같은 일을 옛것과 새것에 시켜 견주고, 새것이 적은 것을 글로 돌려준다. */
export async function same(setup: Setup, steps: Steps = async () => undefined): Promise<string> {
  window.sessionStorage.clear();
  const old = await play('old', setup, steps);
  window.sessionStorage.clear();
  const made = await play('new', setup, steps);
  expect(made.log).toEqual(old.log);
  return JSON.stringify(made.log);
}

/** 시험마다 시계를 세워 두고, 끝나면 창에 남은 것을 치운다. */
export function useFormScreen(): void {
  const { scrollIntoView } = HTMLElement.prototype;
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date', 'setTimeout', 'clearTimeout'], now: START });
    window.sessionStorage.clear();
  });
  afterEach(() => {
    close();
    HTMLElement.prototype.scrollIntoView = scrollIntoView;
    vi.useRealTimers();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });
}
