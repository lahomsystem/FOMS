/** AS 기사 화면을 옛 스크립트와 새 코드로 똑같이 열고 똑같이 눌러, 남긴 일을 한 줄씩 적는다. 이름은 모두 지어낸 것이다. */
import { readFileSync } from 'node:fs';
import { expect, onTestFinished, vi } from 'vitest';
import type { AsRow, Board } from '../../../frontend/as_installer/board-state';
import bodyTemplate from '../../../templates/as_installer/body.html?raw';
import detailTemplate from '../../../templates/as_installer/detail.html?raw';
import { need, plainHtml } from '../support/screen';
import { json, startServer } from '../support/server';
import type { Server } from '../support/server';
import { nextTurn } from '../support/turn';

export type Side = 'old' | 'new';

const OLD_SCRIPTS = ['board', 'detail', 'verdict'].map((name) => `static/js/cs/as-installer-${name}.js`);
const NOW = new Date(2026, 11, 16, 9);

export const BOARD = 'GET /api/as/installer-board';
export const DETAIL = 'GET /erp/as/installer-detail/7';
export const VERDICT = 'POST /api/orders/7/as/installer-verdict';

export function row(values: Partial<AsRow> = {}): AsRow {
  return {
    order_id: 7, customer_name: '홍길동', visit_date: '2026-12-16', visit_time: '10:00', completed_date: null, round: 1,
    region: '서울', dong: '역삼동', summary: '경첩 교체', worker_name: '김철수', is_mine: false, ...values,
  };
}

export function boardOf(rows: AsRow[], values: Partial<Board> = {}): Board {
  const names = Array.from(new Set(rows.map(({ region }) => region || '그 밖')));
  const regions = names.map((name) => ({ name, count: rows.filter(({ region }) => (region || '그 밖') === name).length }));
  return { today: '2026-12-16', week_start: '2026-12-13', week_end: '2026-12-19', rows, regions, ...values };
}

/** 서버가 주는 상세 조각. 사진과 도면 탭은 템플릿의 칸마다 하나씩 단다. */
export function detailHtml({ name = '홍길동', round = 1 } = {}): string {
  const box = document.createElement('div');
  box.innerHTML = plainHtml(detailTemplate);
  Object.assign(need(box, '.asi-dpane').dataset, { asiName: name, asiRound: String(round), asiOrder: '7' });
  const tab = need(box, '.asi-ptab');
  box.querySelectorAll<HTMLElement>('.asi-ppanel').forEach((panel, i) => {
    const copy = tab.cloneNode(true) as HTMLElement;
    copy.dataset.asiP = panel.dataset.asiP;
    copy.setAttribute('aria-selected', String(i === 0));
    panel.hidden = i > 0;
    tab.before(copy);
  });
  tab.remove();
  return box.innerHTML;
}

export const htmlPage = (text: string, status = 200) => () => new Response(text, { status, headers: { 'Content-Type': 'text/html' } });

/** 밀려 있던 답을 다 받을 때까지 기다린다. 시계는 돌리지 않는다. */
export async function quiet(): Promise<void> {
  for (let turn = 0; turn < 8; turn += 1) await nextTurn();
}

/** 올리는 스크립트 대신 도는 것. 파일마다 성공했는지 정한다. */
export type Uploads = (name: string) => boolean;

export interface Options {
  /** 화면에 적힌 목록 글을 통째로 바꾼다. */
  boardText?: string;
  /** 옛 스크립트가 시작하다 멈추는 것이 맞는 화면이다. */
  breaks?: boolean;
  /** 사진 스크립트가 실리지 않았다. */
  noPhotoScripts?: boolean;
}

export class AsScreen {
  /** 요청 · 알림 · 사진 · 화면을 일어난 차례대로 적은 것. */
  readonly log: string[] = [];
  /** 개발자 도구에 남긴 글. 옛 스크립트는 남기지 않아 따로 적는다. */
  readonly errors: string[] = [];
  readonly server: Server;
  uploads: Uploads = () => true;
  uploadBreaks = false;
  private readonly undo: (() => void)[] = [];
  private urls = 0;

  constructor(readonly side: Side, private board: Board, private readonly options: Options) {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'], now: NOW });
    this.server = startServer();
    this.server.on(BOARD, () => json({ success: true, data: this.board }));
    this.server.on(DETAIL, () => htmlPage(detailHtml()));
    this.server.on(VERDICT, () => json({ success: true, data: { log_id: 31 } }));
    this.stub();
    onTestFinished(() => { vi.useRealTimers(); });
  }

  get root(): HTMLElement { return need(document, '[data-asi-root]'); }
  /** 화면을 뺀, 바깥으로 나간 일. */
  get did(): string[] { return this.log.filter((line) => !line.startsWith('화면 ')); }

  private stub(): void {
    const { log } = this;
    const answer = window.fetch;
    vi.stubGlobal('fetch', (url: string, init: RequestInit = {}) => {
      log.push(`${init.method ?? 'GET'} ${url} ${init.credentials ?? '-'} ${JSON.stringify(init.headers)} ${String(init.body ?? '')}`.trim());
      return answer(url, init);
    });
    vi.stubGlobal('showToast', (text: string, kind: string) => { log.push(`알림 ${kind} ${text}`); });
    vi.stubGlobal('scrollTo', (x: number, y: number) => { log.push(`맨 위로 ${x} ${y}`); });
    vi.stubGlobal('FOMS_ERP_SHELL', { invalidateFragmentCache: (url: string) => { log.push(`받아 둔 화면 버리기 ${new URL(url).pathname}`); } });
    vi.spyOn(URL, 'createObjectURL').mockImplementation((file) => {
      this.urls += 1;
      log.push(`미리보기 ${(file as File).name}`);
      return `blob:${this.urls}`;
    });
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation((url) => { log.push(`미리보기 버리기 ${url}`); });
    vi.spyOn(console, 'error').mockImplementation((text: string) => { this.errors.push(text); });
    vi.stubGlobal('fomsPrepAsPhotoInput', this.options.noPhotoScripts ? undefined : (input: HTMLElement) => {
      log.push('사진 칸 준비');
      input.removeAttribute('capture');
    });
    vi.stubGlobal('fomsUploadOrderAttachmentsBatch', this.options.noPhotoScripts ? undefined : this.upload);
  }

  private readonly upload = async ({ files, onFileDone, ...rest }: Record<string, unknown>): Promise<void> => {
    const list = files as File[];
    const tell = onFileDone as (progress: object) => void;
    this.log.push(`사진 올리기 ${list.map(({ name }) => name).join(',')} ${JSON.stringify(rest)}`);
    await nextTurn();
    list.forEach((file, i) => {
      const entry = i % 2 ? { file } : { originalFile: file, file: new File([], '줄인 사진') };
      tell({ done: i + 1, total: list.length, result: { success: this.uploads(file.name) }, entry });
    });
    if (this.uploadBreaks) throw new Error('올리다 멈춤');
  };

  /** 서버가 그린 화면을 넣는다. 새 코드의 스크립트는 아직 돌지 않았다. */
  draw(): void {
    document.body.innerHTML = plainHtml(bodyTemplate).replace(/<(?:script|link)\b.*$/gm, '');
    this.root.setAttribute('data-asi-board', this.options.boardText ?? JSON.stringify(this.board));
  }

  async runScripts(): Promise<void> {
    if (this.side === 'new') {
      vi.resetModules();
      await import('../../../frontend/as_installer/main');
    } else if (!this.undo.length) {
      OLD_SCRIPTS.forEach((path) => this.runOld(path));
    }
    await quiet();
  }

  private runOld(path: string): void {
    const listen = vi.spyOn(document, 'addEventListener');
    try {
      new Function(readFileSync(path, 'utf8').replace(/\r\n/g, '\n'))();
    } catch (error) {
      if (!this.options.breaks) throw error;
    }
    const added = listen.mock.calls.slice();
    listen.mockRestore();
    this.undo.push(() => { for (const [name, listener] of added) document.removeEventListener(name, listener); });
  }

  /** 다른 화면으로 갔다가 돌아온다. */
  async reopen(board = this.board): Promise<void> {
    this.leave(board);
    await this.runScripts();
    this.note();
  }

  /** 돌아온 화면이 문서에 들어온 데까지. 새 코드의 스크립트는 이 뒤에 돈다. */
  leave(board = this.board): void {
    this.board = board;
    this.draw();
    for (const name of ['foms:main-content-swapped', 'foms:erp-shell-fragment-swapped']) document.dispatchEvent(new Event(name));
  }

  /** 지금 보이는 것을 모두 적는다. */
  note(): void {
    const memo = need<HTMLTextAreaElement>(this.root, '[data-v-text]');
    this.log.push(`화면 ${document.body.className} [${memo.value}|${memo.disabled}] ${this.root.innerHTML}`);
  }

  async press(selector: string): Promise<void> {
    need(this.root, selector).click();
    await quiet();
    this.note();
  }

  async key(name: string): Promise<void> {
    document.dispatchEvent(new KeyboardEvent('keydown', { key: name, bubbles: true }));
    await quiet();
    this.note();
  }

  close(): void {
    if (shown === this) shown = null;
    this.undo.splice(0).forEach((step) => step());
    document.body.innerHTML = '';
    document.dispatchEvent(new Event('foms:main-content-swapped'));
    document.body.className = '';
    Reflect.deleteProperty(window, 'FomsAsInstaller');
    Reflect.deleteProperty(window, 'fomsHub');
    vi.restoreAllMocks();
  }
}

let shown: AsScreen | null = null;

/** 한 시험에서 여러 번 열 때는 앞서 연 화면을 먼저 치운다. */
export async function openAs(side: Side, board: Board, options: Options = {}): Promise<AsScreen> {
  shown?.close();
  const screen = new AsScreen(side, board, options);
  shown = screen;
  onTestFinished(() => screen.close());
  screen.draw();
  await screen.runScripts();
  screen.note();
  return screen;
}

/** 옛 스크립트와 새 코드로 똑같이 해 보고, 남긴 일과 화면이 모두 같은지 본다. 새 코드로 연 화면을 돌려준다. */
export async function both(board: Board, play: (screen: AsScreen) => Promise<void>, options: Options = {}): Promise<AsScreen> {
  const old = await openAs('old', board, options);
  await play(old);
  const fresh = await openAs('new', board, options);
  await play(fresh);
  expect(fresh.log).toEqual(old.log);
  return fresh;
}
