/** 품목마다 시공이 끝난 표시를 붙인다. */
import { askReason as openReasonSheet } from '../../shell/bridges/reason-sheet';
import { offer } from '../../shell/hub';

declare global {
  interface Window {
    __FOMS_ITEM_DONE_BOUND?: boolean;
    __fomsItemDoneObserver?: MutationObserver | null;
  }
}

/** 시공이 끝난 제품 하나. */
interface DoneRecord {
  uid?: string | number;
  name?: string;
  label?: string;
}

/** 서버가 #erp-items 에 적어 보낸 값. */
interface DoneConfig {
  records: DoneRecord[];
  can_undo?: boolean;
  order_id?: number | string;
}

/** 되돌리기 서버의 답. */
interface UndoReply {
  success?: boolean;
  error?: string;
  message?: string;
}

type OnReason = (reason: string) => void;

const HOST_SEL = '#erp-items[data-item-construction-done]';
const LINE_CLASS = 'erp-item-done-line';
const UNDO_SEL = '[data-erp-item-done-undo]';
const REASON_MAX = 200;

function safeJsonParse(val: string | null, fb: unknown): unknown {
  try {
    const s = String(val || '').trim();
    if (!s) return fb;
    const o: unknown = JSON.parse(s);
    return (o && typeof o === 'object') ? o : fb;
  } catch (_) {
    return fb;
  }
}

function readConfig(host: Element): DoneConfig | null {
  const cfg = safeJsonParse(host.getAttribute('data-item-construction-done'), null) as DoneConfig | null;
  if (!cfg || !Array.isArray(cfg.records) || !cfg.records.length) return null;
  return cfg;
}

function lineFor(record: DoneRecord, canUndo: boolean): HTMLDivElement {
  const line = document.createElement('div');
  line.className = LINE_CLASS;
  const text = document.createElement('span');
  text.textContent = String(record.label || '시공 끝');
  line.appendChild(text);
  if (canUndo) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'erp-item-done-line__undo';
    btn.setAttribute('data-erp-item-done-undo', '');
    btn.setAttribute('data-uid', String(record.uid || ''));
    btn.setAttribute('data-name', String(record.name || ''));
    btn.textContent = '되돌리기';
    line.appendChild(btn);
  }
  return line;
}

function decorate(host: Element): void {
  const cfg = readConfig(host);
  if (!cfg) return;
  cfg.records.forEach(function (record) {
    if (!record || !record.uid) return;
    const row = host.querySelector('.erp-item-row[data-item-uid="' + String(record.uid) + '"]');
    if (!row || row.querySelector('.' + LINE_CLASS)) return;
    const head = row.firstElementChild;
    const line = lineFor(record, !!cfg.can_undo);
    if (head && head.nextSibling) {
      row.insertBefore(line, head.nextSibling);
    } else {
      row.appendChild(line);
    }
  });
}

/** 공용 사유 창으로 묻는다. 창이 없으면 거짓을 준다. */
function askBySheet(name: string, onText: OnReason, prefill: string | undefined): boolean {
  const opened = openReasonSheet({
    title: '시공 끝 되돌리기',
    actionLabel: '되돌리기',
    reasons: null,
    detailLabel: (name ? name + ' — ' : '') + '되돌리는 사유 (' + REASON_MAX + '자까지)',
    requireDetail: true,
    onSubmit: (_code, detail) => onText(String(detail || '').trim()),
  });
  if (!opened) return false;
  const box = document.querySelector('[data-foms-reason-sheet] [data-foms-reason-detail]');
  if (box instanceof HTMLTextAreaElement || box instanceof HTMLInputElement) {
    if (prefill) box.value = prefill;
  }
  return true;
}

/** 사유 창이 없는 화면에서는 브라우저 입력 창으로 묻는다. */
function askByPrompt(name: string, onText: OnReason, prefill: string | undefined): void {
  const typed = window.prompt((name ? name + ' ' : '') + '시공 끝 표시를 지웁니다. 사유를 적어 주세요(' + REASON_MAX + '자까지).',
    prefill || '');
  if (typed === null) return;
  const reason = String(typed).trim();
  if (!reason) {
    window.alert('사유를 적어 주세요.');
    return;
  }
  onText(reason);
}

/** 사유를 묻는다. 200자를 넘기면 알린 뒤 적은 글을 채워 다시 묻는다. */
function askReason(name: string, onReason: OnReason, prefill?: string): void {
  const accept = (reason: string): void => {
    if (reason.length <= REASON_MAX) {
      onReason(reason);
      return;
    }
    window.alert('사유는 ' + REASON_MAX + '자까지 적을 수 있어요. 지금 ' + reason.length + '자예요.');
    askReason(name, onReason, reason);
  };
  if (!askBySheet(name, accept, prefill)) askByPrompt(name, accept, prefill);
}

async function postUndo(orderId: number | string, uid: string, reason: string): Promise<void> {
  const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/items/' + encodeURIComponent(uid)
    + '/construction-done/undo', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
    credentials: 'same-origin',
    body: JSON.stringify({ reason: reason })
  });
  let data: UndoReply | null = null;
  try {
    data = (await res.json()) as UndoReply | null;
  } catch (_) {
    data = null;
  }
  if (!data || !data.success) {
    throw new Error((data && (data.error || data.message)) || '시공 끝 표시를 되돌리지 못했습니다.');
  }
}

async function sendUndo(btn: HTMLButtonElement, orderId: number | string, uid: string, reason: string): Promise<void> {
  if (btn.getAttribute('data-busy') === '1') return;
  if (reason.length > REASON_MAX) {
    window.alert('사유는 ' + REASON_MAX + '자까지 적을 수 있어요.');
    return;
  }
  btn.setAttribute('data-busy', '1');
  btn.disabled = true;
  try {
    await postUndo(orderId, uid, reason);
    window.location.reload();
  } catch (err) {
    const message = err instanceof Error ? err.message : '';
    window.alert(String(message || err || '시공 끝 표시를 되돌리지 못했습니다.'));
    btn.removeAttribute('data-busy');
    btn.disabled = false;
  }
}

function onClick(event: MouseEvent): void {
  const target = event.target;
  const btn = target instanceof Element ? target.closest<HTMLButtonElement>(UNDO_SEL) : null;
  if (!btn) return;
  event.preventDefault();
  const host = btn.closest(HOST_SEL);
  const cfg = host ? readConfig(host) : null;
  const uid = btn.getAttribute('data-uid') || '';
  if (!cfg || !cfg.can_undo || !cfg.order_id || !uid) return;
  const orderId = cfg.order_id;
  askReason(btn.getAttribute('data-name') || '', (reason) => {
    void sendUndo(btn, orderId, uid, reason);
  });
}

/**
 * 지금 화면의 #erp-items 를 찾아 글을 달고 지켜본다. 화면을 갈아 끼울 때마다 다시 부른다.
 * 앞 지켜보기를 끊을 수 있게 window 에 하나만 둔다. 옛 스크립트가 걸어 둔 것도 함께 끊긴다.
 */
function start(): void {
  if (window.__fomsItemDoneObserver) { // noqa: FOMS1 — 옛 스크립트와 함께 쓰는 지켜보기 자리
    window.__fomsItemDoneObserver.disconnect(); // noqa: FOMS1 — 옛 스크립트와 함께 쓰는 지켜보기 자리
    window.__fomsItemDoneObserver = null; // noqa: FOMS1 — 옛 스크립트와 함께 쓰는 지켜보기 자리
  }
  const host = document.querySelector(HOST_SEL);
  if (!host) return;
  decorate(host);
  if (typeof MutationObserver === 'function') {
    const observer = new MutationObserver(() => decorate(host));
    observer.observe(host, { childList: true, subtree: true });
    window.__fomsItemDoneObserver = observer; // noqa: FOMS1 — 옛 스크립트와 함께 쓰는 지켜보기 자리
  }
}

export function startConstructionDone(): void {
  offer('FomsItemConstructionDone', { start }, { forOldScripts: true });

  if (!window.__FOMS_ITEM_DONE_BOUND) { // noqa: FOMS1 — 옛 스크립트와 함께 보는 '한 번만 묶기' 표시
    window.__FOMS_ITEM_DONE_BOUND = true; // noqa: FOMS1 — 옛 스크립트와 함께 보는 '한 번만 묶기' 표시
    document.addEventListener('click', onClick); // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다
    document.addEventListener('foms:main-content-swapped', () => start()); // perf-ok: 창에 남긴 표시로 탭마다 한 번만 묶는다
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start); // perf-ok: 문서를 읽는 중일 때만 걸고, 문서마다 한 번만 울린다
  } else {
    start();
  }
}
