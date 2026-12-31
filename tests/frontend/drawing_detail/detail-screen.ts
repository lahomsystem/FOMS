/** 작업실 상세 화면을 옛 템플릿의 스크립트와 새 엔트리로 눌러 보는 도구. 화면은 옛 템플릿에서 떼어 쓴다. */

import { readFileSync } from 'node:fs';
import { vi } from 'vitest';
import { need, plainHtml } from '../support/screen';
import { bundleText, file } from './card-screen';
import { calm, hung, runOldFile, same, type Side } from './document';
import { CardScreen, placeRow, withCompare } from './transfer-screen';

const TEMPLATE = readFileSync('templates/drawing/partials/workbench_detail_body.html', 'utf8').replace(/\r\n/g, '\n');
const SCRIPT_AT = TEMPLATE.indexOf('<script>\n  (function () {') + '<script>'.length;
const SCRIPT = TEMPLATE.slice(SCRIPT_AT, TEMPLATE.indexOf('</script>', SCRIPT_AT));

/** 옛 템플릿에 적힌 움직임 → 새 템플릿에 적을 표시. */
export const ACTS: Record<string, string> = {
  'openDrawingGatewayImageViewer(this.dataset.groupKey, Number(this.dataset.index))': 'open-picture',
  'openDetailAssignModal()': 'open-assign',
  'toggleAllPendingCards()': 'toggle-all-pending',
  'toggleRevisionTargetCard(this)': 'toggle-revision-target',
  'selectAllRevisionCards()': 'toggle-all-revision-targets',
  'toggleTransferTargetCards()': 'choose-mode',
  'handleTransferFilesChange(this)': 'choose-transfer-files',
  'handleRevisionFilesChange(this)': 'choose-revision-files',
};

const NAMES = [
  ...Object.keys(ACTS).map((call) => call.replace(/\(.*/, '')), 'removeFileFromPreview', 'fomsDrawingUploadRevisionFiles',
  '__DW_PENDING_DEL_BOUND', '__DW_REVISION_PREVIEW_EXPAND_BOUND', 'GlobalImageViewer', 'erpReplaceThumbnailsWithPresigned', 'bootstrap',
  'FomsItemLink', 'FomsWorkbenchFix', 'FomsPartnerOptionReview', 'FomsHotfixFactory', 'fomsDrawingRevisionExtras', 'fomsDrawingCancelWarn',
  '__FOMS_DRAWING_URGENT_PC_BOUND', '__FOMS_DRAWING_CUSTOMER_OK_BOUND', '__FOMS_DRAWING_CUSTOMER_SEND_BOUND', '__FOMS_DRAWING_REVISION_EDIT_BOUND',
  'uploadWithProgress', 'compressImageFile', 'fomsIsPhotoCategory', 'fomsGetUploadQueuePolicy', 'fomsShouldCompressImage', 'fomsRunLimitedQueue',
  'fomsPrepareUploadFiles', 'fomsRequestUploadSessions', 'fomsUploadOrderAttachmentsBatch', 'fomsEnsureAsUploadAnchor', 'fomsShowToast', 'scrolled',
  '__FOMS_DFX_WB_BOUND', 'FomsFixSend', 'FomsTransferCompare',
];

/** 서버를 거쳐 올릴 때의 답. 숫자는 상태 번호다. */
export type Uploading = [status: number, body: string] | 'error' | 'timeout';

export interface Drawing { key?: string; filename?: string; sheet_id?: string }

export interface Page {
  order?: number;
  status?: string;
  drawings?: Drawing[];
  /** 전달 대기 도면의 시트 번호. */
  pending?: string[];
  /** 전달 창이 열릴 때 골라져 있는 모드. */
  mode?: string;
  direct?: boolean;
  isHotfix?: boolean;
}

export const TWO: Drawing[] = [{ key: 'k/d1.png', filename: '거실.png' }, { key: 'k/d2.pdf', filename: '안방.pdf' }];

function slice(from: string, to: string): HTMLElement {
  const start = TEMPLATE.indexOf(from);
  const end = TEMPLATE.indexOf(to, start);
  if (start < 0 || end < 0) throw new Error(`템플릿에 ${from} … ${to} 가 없습니다.`);
  const holder = document.createElement('div');
  holder.innerHTML = plainHtml(withCompare(TEMPLATE.slice(start, end))).replace(/<(script|link)[^>]*>(<\/script>)?/g, '');
  return holder;
}

function repeat<T>(root: HTMLElement, selector: string, list: readonly T[], fill: (made: HTMLElement, item: T, index: number) => void): void {
  const first = root.querySelector<HTMLElement>(selector);
  if (!first) throw new Error(`템플릿에 ${selector} 가 없습니다.`);
  list.forEach((item, index) => {
    const made = first.cloneNode(true) as HTMLElement;
    fill(made, item, index);
    first.before(made);
  });
  first.remove();
}

function fillCard(made: HTMLElement, { key = '', filename = '-' }: Drawing, boxSelector: string): void {
  const card = need(made, '.drawing-target-card');
  card.setAttribute('data-key', key);
  if (card.hasAttribute('data-view-url')) {
    card.setAttribute('data-view-url', key ? `/api/files/view/${key}` : '');
    card.setAttribute('data-filename', filename);
  }
  need(made, boxSelector).setAttribute('value', key);
}

function transferModal({ pending = [], mode = 'APPEND', isHotfix = false }: Page): string {
  const holder = slice('<div class="modal fade" id="dwTransferModal"', '<div class="modal fade" id="dwRevisionModal"');
  repeat(holder, '#dw-transfer-pending-cards > div', pending, (made, sheet) => {
    need(made, '.dw-pending-checkbox').setAttribute('value', sheet);
    need(made, '.dw-pending-card').dataset.sheetId = sheet;
    need(made, '.dw-pending-card').dataset.key = `p/${sheet}.png`;
    need(made, 'img').setAttribute('alt', '대기 도면');
  });
  holder.querySelectorAll('option').forEach((option) => option.removeAttribute('selected'));
  need(holder, `option[value="${mode}"]`).setAttribute('selected', '');
  if (!isHotfix) holder.querySelector('.dw-transfer-hotfix-notice')?.remove();
  return holder.innerHTML;
}

function revisionModal({ drawings = TWO }: Page): string {
  const holder = slice('<div class="modal fade" id="dwRevisionModal"', '{# 도면 탭 고객 보내기 시트');
  repeat(holder, '#dw-revision-target-cards > div', drawings, (made, drawing) => fillCard(made, drawing, '.revision-target-checkbox'));
  return holder.innerHTML;
}

function pendingStrip(sheets: string[]): string {
  const holder = slice('<div class="dw-pending-strip">', '<div class="dw-main-reference-card">');
  repeat(holder, '.dw-pending-thumb', sheets, (made, sheet, index) => {
    made.setAttribute('data-index', String(index));
    made.setAttribute('data-view-url', `/raw?key=${sheet}`);
    made.setAttribute('data-download-url', `/raw?key=${sheet}`);
    made.setAttribute('data-filename', index ? '' : `${sheet}.png`);
    made.setAttribute('data-group-key', 'dw_pending');
    need(made, '.dw-pending-del').setAttribute('data-sheet-id', sheet);
  });
  return holder.innerHTML;
}

/** 눌러 보는 데 필요한 것만 적은 본문. 단추와 칸의 이름은 템플릿의 것이다. */
const BODY = `
  <button type="button" id="open-assign" onclick="openDetailAssignModal()"><i id="assign-icon"></i></button>
  <div class="dw-items-md"><div class="item-rail__list"><p id="rail-gap"></p>
    <button class="rail-item is-selected" data-dw-rail-index="0" aria-selected="true"></button>
    <button class="rail-item" data-dw-rail-index="1" aria-selected="false"><b id="second-item"></b></button></div>
    <div data-dw-card-index="0"></div><div class="d-none" data-dw-card-index="1"></div></div>
  <div class="dw-product-info-form"><input id="width" class="form-control" readonly value=" 2400 "><input id="empty" class="form-control" readonly title="비었다">
    <textarea id="memo" class="form-control" readonly>메모 글</textarea><div id="plain" class="form-control" readonly> 손잡이 </div></div>
  <details class="dw-secondary-collapse"><div id="event-a-b"></div></details><div id="request-c"></div><div id="old-mark" class="dw-highlight"></div>
  <button id="btn-cancel-transfer"></button><button id="btn-cancel-revision"></button><button id="btn-cancel-revision-mobile"></button>
  <button id="dw-btn-drawing-room-push"></button><button id="dw-btn-drawing-room-push-mobile"></button><button id="btn-download-history-json"></button>
  <button class="js-revision-check" id="check-1" data-request-at="때1" data-by-user-id="5" data-next-checked="true"></button>
  <button class="js-revision-check" id="check-2" data-request-at="때2" data-by-user-id="" data-next-checked="false"></button>`;

const SHEETS = `
  <div id="dwCustomerSendModal"><button data-send-submit id="send-go"></button><button id="send-close"></button></div>
  <div id="dwCustomerOkModal"><button data-ok-submit><i id="ok-go"></i></button></div>
  <div id="dwRevisionEditModal"><button data-edit-submit id="edit-go"></button></div>`;

export function pageHtml(page: Page = {}): string {
  const { order = 77, status = 'TRANSFERRED', drawings = TWO, pending = [], direct = false } = page;
  const config = {
    use_direct_upload: direct, order_id: order, drawing_status: status, drawing_files: drawings, item_link: null,
    history_json: [{ note: '첫 전달' }], current_order_assignee_ids: [2],
  };
  return `<script id="erp-drawing-workbench-config" type="application/json">${JSON.stringify(config)}</script>
    <div class="erp-pro dw-legacy-detail">${BODY}${pendingStrip(pending)}</div>
    ${transferModal(page)}${revisionModal(page)}${SHEETS}
    ${slice('<div class="modal fade" id="detailAssignModal"', '<script id="erp-drawing-workbench-config"').innerHTML}`;
}

/** 새 템플릿처럼 움직임을 표시로 바꾼다. */
function marked(html: string): string {
  return html.replace(/ on(?:click|change)="([^"]*)"/g, (_, call: string) => {
    const act = ACTS[call.trim()];
    if (!act) throw new Error(`표시를 정하지 않은 움직임입니다: ${call}`);
    return ` data-dw-act="${act}"`;
  });
}

/** 옛것과 일부러 다르게 둔 표시와, 태그 사이 빈칸을 걷어 낸다. */
function plainBody(): string {
  return document.body.innerHTML
    .replace(/ style="width: 60px; height: 60px; object-fit: cover; border-radius: 4px;"/g, ' class="dw-picked-file"')
    .replace(/" style="width: 60px; height: 60px; background: #f8f9fa; border-radius: 4px;"/g, ' dw-picked-file"')
    .replace(/ (?:on(?:click|change)|data-dw-(?:act|preview|input|dropzone-bound)|data-started)="[^"]*"/g, '')
    .replace(/\s+/g, ' ').replace(/> </g, '><');
}

export class DetailScreen extends CardScreen {
  /** 서버를 거쳐 올릴 때 차례대로 줄 답. */
  readonly uploads: Uploading[] = [];
  /** 글을 묻는 창에 적을 것. */
  answers: (string | null)[] = [];
  private readonly wired = new WeakSet<Element>();

  constructor(side: Side) {
    super(side);
    const reply = fetch;
    vi.stubGlobal('fetch', (url: string, options: RequestInit) => { this.bars(); return reply(url, options ?? {}); });
    vi.stubGlobal('XMLHttpRequest', requestClass(this));
    window.prompt = (text) => { this.log.push(['적어 달란다', text]); return this.answers.shift() ?? null; };
    vi.spyOn(console, 'error').mockImplementation((error) => {
      // 닫힌 담당자 창에서 나는 오류는 글만 다르다. 개발자 도구에만 보인다.
      this.log.push(['오류', String(error).replace("TypeError: Cannot read properties of null (reading 'hide')", 'Error: 담당자 창이 닫혀 있습니다.')]);
    });
    vi.spyOn(URL, 'createObjectURL').mockImplementation((made) => `blob:${encodeURIComponent((made as File).name)}`);
    vi.spyOn(console, 'warn').mockImplementation((...said) => { this.log.push(['경고', ...said.map(String)]); });
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function click(this: HTMLAnchorElement) { hung.scrolled = [this.href, this.download]; });
    hung.GlobalImageViewer = { open: (...args: unknown[]) => this.log.push(['크게 본다', ...args]) };
    runOldFile('runtime/upload-progress');
    hung.fomsPrepareUploadFiles = async (files: File[], { onPrepareProgress: tell }: { onPrepareProgress: (at: object) => void }) => {
      tell({ done: 1, total: files.length });
      this.bars();
      return files.map((each, index) => ({ clientId: `파일-${index}`, originalFile: each, file: each }));
    };
  }

  /** 진행 막대의 모습. */
  bars(): void {
    this.log.push(['막대', ...Array.from(document.querySelectorAll<HTMLElement>('.progress-bar'), (bar) =>
      [bar.style.width, bar.textContent, Boolean(bar.closest('.d-none'))])]);
  }

  /** 셸이 화면을 갈아 끼운 것처럼 본문을 바꾸고 스크립트를 처음부터 다시 돌린다. */
  async open(page: Page = {}): Promise<void> {
    const html = pageHtml(page);
    document.body.innerHTML = this.side === '옛' ? html : marked(html);
    await this.start();
    this.look('열었다');
  }

  async start(): Promise<void> {
    vi.resetModules();
    if (this.side === '옛') (new Function(SCRIPT) as () => void)();
    else await import('../../../frontend/drawing_detail/screen/detail-main');
    await this.load(this.side, 'drawing/transfer-compare');
  }

  /** 시험 틀은 요소에 적힌 움직임을 돌리지 않는다. 브라우저처럼 그 요소에서 돌게 이어 준다. */
  wire(): void {
    if (this.side !== '옛') return;
    for (const type of ['click', 'change']) {
      document.querySelectorAll(`[on${type}]`).forEach((element) => {
        if (this.wired.has(element)) return;
        this.wired.add(element);
        element.addEventListener(type, new Function('event', element.getAttribute(`on${type}`) ?? '') as EventListener);
      });
    }
  }

  /** 누르고, 올리기까지 다 끝나기를 기다린다. */
  override async press(selector: string): Promise<void> {
    this.wire();
    const event = new MouseEvent('click', { bubbles: true, cancelable: true });
    this.log.push(['누른다', selector]);
    need(document, selector).dispatchEvent(event);
    for (let times = 0; times < 4; times += 1) await calm();
    this.log.push(['막았다', event.defaultPrevented]);
    this.look(selector);
  }

  override async fire(selector: string, type: string, extra: object = {}): Promise<void> {
    this.wire();
    const event = Object.assign(new Event(type, { bubbles: type !== 'focus' && type !== 'blur', cancelable: true }), extra);
    need(document, selector).dispatchEvent(event);
    this.log.push([type, selector, event.defaultPrevented]);
    await calm();
    this.look(`${selector} ${type}`);
  }

  override look(name: string): void {
    this.wire();
    const text = plainBody();
    this.log.push([name, this.side === '옛' ? bundleText(text) : text, document.activeElement?.id, hung.scrolled]);
    this.log.push(['고른 것', ...Array.from(document.querySelectorAll<HTMLInputElement>('input:checked'), (box) => box.value),
      ...Array.from(document.querySelectorAll('button:disabled'), (button) => button.id)]);
  }

  /** 파일 칸에서 고른다. */
  async choose(kind: 'transfer' | 'revision', ...names: string[]): Promise<void> {
    this.setFiles(kind, names.map((name) => typed(name)));
    await this.fire(`#dw-${kind}-files`, 'change');
  }

  setFiles(kind: 'transfer' | 'revision', files: File[]): void {
    const box = new DataTransfer();
    files.forEach((each) => box.items.add(each));
    need<HTMLInputElement>(document, `#dw-${kind}-files`).files = box.files;
  }

  /** 보내는 도면마다 차례대로 바꿀 도면(1부터)을 고른다. */
  async pick(...places: number[]): Promise<void> {
    for (const [index, at] of places.entries()) await placeRow(this, index + 1, olds()[at - 1] ?? 'NEW');
  }

  async mode(value: string): Promise<void> {
    need<HTMLSelectElement>(document, '#dw-transfer-mode').value = value;
    await this.fire('#dw-transfer-mode', 'change');
  }

  write(kind: 'transfer' | 'revision', text: string): void {
    need<HTMLTextAreaElement>(document, `#dw-${kind}-note`).value = text;
  }

  /** 차례대로 묻는 글과 알린 글. */
  said(): unknown[] {
    return (this.log as unknown[][]).filter(([what]) => what === '묻는다' || what === '적어 달란다').map(([, text]) => text);
  }

  toast(): string {
    return Array.from(document.querySelectorAll('body > .alert'), (box) => box.textContent).join(' / ');
  }

  went(): unknown[] {
    return (this.log as unknown[][]).filter(([what]) => what === '옮긴다').map(([, url]) => url);
  }
}

/** 지금 도면의 key. */
function olds(): string[] {
  return Array.from(document.querySelectorAll<HTMLElement>('.dc-old:not(.plus)'), ({ dataset }) => dataset.value ?? '');
}

const TYPES: Record<string, string> = { png: 'image/png', jpg: 'image/jpeg', pdf: 'application/pdf' };

export function typed(name: string, type = TYPES[name.split('.').pop() ?? ''] ?? ''): File {
  const made = file(name, 2048 + name.length);
  Object.defineProperty(made, 'type', { value: type });
  return made;
}

/** 정해 둔 답을 주는 XMLHttpRequest. */
function requestClass(screen: DetailScreen): unknown {
  return class {
    timeout = 0;
    status = 0;
    responseText = '';
    readonly upload = new EventTarget();
    private readonly events = new EventTarget();
    private url: string[] = [];

    addEventListener(type: string, listener: EventListener): void { this.events.addEventListener(type, listener); }

    open(...url: string[]): void { this.url = url; }

    send(form: FormData): void {
      screen.log.push(['올린다', ...this.url, this.timeout, ...Array.from(form, ([name, value]) => [name, value instanceof File ? value.name : value])]);
      const reply = screen.uploads.shift() ?? 'error';
      void calm().then(() => {
        this.upload.dispatchEvent(Object.assign(new Event('progress'), { lengthComputable: false, loaded: 9, total: 0 }));
        this.upload.dispatchEvent(Object.assign(new Event('progress'), { lengthComputable: true, loaded: 1, total: 3 }));
        screen.bars();
        if (typeof reply !== 'string') [this.status, this.responseText] = reply;
        this.events.dispatchEvent(new Event(typeof reply === 'string' ? reply : 'load'));
      });
    }
  };
}

export function uploaded(body: object, status = 200): Uploading {
  return [status, JSON.stringify(body)];
}

export async function sameDetail<T>(scene: (screen: DetailScreen) => Promise<T>): Promise<T> {
  const { read } = await same(NAMES, async (side) => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'], now: new Date(2026, 0, 2, 3, 4, 5) });
    const screen = new DetailScreen(side);
    const read = await scene(screen);
    screen.look('끝');
    return { log: screen.log, read };
  });
  return read;
}
