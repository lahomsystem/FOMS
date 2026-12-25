/** AS 도면을 부탁하고 진행을 본다. */
import { erpFollowRecordVersion } from '../shared/order-id';

interface DrawingFile {
  view_url: string;
  key?: string | null;
  small_url?: string | null;
  name?: string | null;
}

/** 도면팀이 한 번 맡은 AS 도면. */
interface DrawingRound {
  no: number;
  status?: string;
  memo?: string;
  files?: DrawingFile[] | null;
}

interface DrawingData {
  rounds?: DrawingRound[];
  current?: DrawingRound | null;
  can_review?: boolean;
  workbench_url?: string;
  base_mutation_version?: number | null;
  mutation_version?: number | null;
}

interface Answer {
  success?: boolean;
  data?: DrawingData;
  error?: string;
  message?: string;
}

type Reply = { ok: true; data: DrawingData } | { ok: false; message: string };

const STATUS_LABELS: Record<string, string> = {
  WAITING: '도면팀 대기중', IN_PROGRESS: '도면팀 작업중', TRANSFERRED: '왔어요 · 확인해 주세요',
  RETURNED: '고쳐 달라고 함', CONFIRMED: '확인함', CANCELLED: '그만둠',
};

function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string | null, text?: string | null): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text != null) node.textContent = text;
  return node;
}

async function call(url: string, method?: string, body?: object): Promise<Reply> {
  let data: Answer | null = {};
  try {
    const res = await fetch(url, {
      method: method || 'GET',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: body ? JSON.stringify(body) : undefined,
    });
    // JSON 이 아닌 답(점검 화면 따위)은 내용이 없는 것으로 본다.
    try { data = await res.json() as Answer | null; } catch (_) { data = {}; }
  } catch (e) {
    data = { success: false, error: '인터넷 연결을 확인해 주세요.' };
  }
  if (!data || !data.success) {
    return { ok: false, message: (data && (data.error || data.message)) || '불러오지 못했어요.' };
  }
  return { ok: true, data: data.data || {} };
}

function filesList(files?: DrawingFile[] | null): HTMLUListElement {
  const ul = el('ul', 'dw-as-files list-unstyled mb-2');
  (files || []).forEach(function (f) {
    const li = el('li');
    const a = el('a');
    a.href = f.view_url;
    a.target = '_blank';
    a.rel = 'noopener';
    if (/\.pdf$/i.test(f.key || '')) {   // PDF 는 그림으로 못 그려 도면 작업실 카드처럼 'PDF' 글자를 둔다
      a.appendChild(el('b', 'dw-as-files__pdf', 'PDF'));
    } else {
      const img = el('img');
      img.loading = 'lazy';
      // 칸에는 작은 그림을 쓰고 누르면 원본을 연다. 작은 그림을 못 만든 파일은 원본 주소를 쓴다.
      img.src = f.small_url || f.view_url;
      img.alt = f.name || 'AS 도면';
      a.appendChild(img);
    }
    a.appendChild(el('span', null, f.name || 'AS 도면'));
    li.appendChild(a);
    ul.appendChild(li);
  });
  return ul;
}

function setStatus(panel: HTMLElement, text: string, ok: boolean): void {
  const s = panel.querySelector('[data-erp-as-status]');
  if (!s) return;
  s.textContent = text || '';
  s.classList.toggle('d-none', !text);
  s.classList.toggle('text-success', !!ok);
  s.classList.toggle('text-danger', !ok);
}

/** 머리 줄: 몇 차인지와 지금 어디까지 왔는지. */
function headRow(cur: DrawingRound): HTMLDivElement {
  const head = el('div', 'dw-as-head');
  head.appendChild(el('span', 'dw-as-badge', 'AS'));
  head.appendChild(el('strong', null, 'AS 도면 ' + cur.no + '차'));
  head.appendChild(el('span', 'dw-as-status is-' + String(cur.status || '').toLowerCase(),
    STATUS_LABELS[cur.status as string] || cur.status || ''));
  return head;
}

function actButton(cls: string, text: string, act: string): HTMLButtonElement {
  const button = el('button', cls, text);
  button.type = 'button';
  button.setAttribute('data-erp-as-act', act);
  return button;
}

/** 확인하는 사람이 누르는 단추와 도면 작업실 연결. */
function actionRow(data: DrawingData): HTMLDivElement {
  const actions = el('div', 'dw-as-actions');
  if (data.can_review) {
    actions.appendChild(actButton('btn btn-sm btn-success', '확인했어요', 'confirm'));
    actions.appendChild(actButton('btn btn-sm btn-outline-danger', '고쳐 주세요', 'revision-open'));
  }
  const link = el('a', 'btn btn-sm btn-outline-secondary', '도면 작업실에서 보기');
  link.href = data.workbench_url || '#';
  actions.appendChild(link);
  return actions;
}

/** '고쳐 주세요'를 누르면 펼치는 까닭 적는 칸. */
function revisionForm(): HTMLDivElement {
  const form = el('div', 'dw-as-revision-form d-none');
  form.setAttribute('data-erp-as-revision-form', '');
  const label = el('label', 'small fw-semibold', '무엇을 고쳐야 하나요');
  label.htmlFor = 'erp-as-revision-reason';
  const ta = el('textarea', 'form-control form-control-sm');
  ta.id = 'erp-as-revision-reason';
  ta.rows = 2;
  ta.maxLength = 500;
  form.appendChild(label);
  form.appendChild(ta);
  form.appendChild(actButton('btn btn-sm btn-danger mt-1', '고쳐 달라고 보내기', 'revision'));
  return form;
}

function statusLine(): HTMLDivElement {
  const status = el('div', 'small mt-2 d-none');
  status.setAttribute('data-erp-as-status', '');
  status.setAttribute('role', 'status');
  return status;
}

function render(panel: HTMLElement, data: DrawingData): void {
  const rounds = data.rounds || [];
  if (!rounds.length) { panel.classList.add('d-none'); return; }
  // 차수가 하나라도 있으면 마지막 차수는 늘 있다.
  const cur = data.current || rounds[rounds.length - 1]!;
  panel.textContent = '';
  panel.appendChild(headRow(cur));
  if (cur.memo) panel.appendChild(el('p', 'dw-as-memo mb-1', cur.memo));
  panel.appendChild(el('p', 'small text-muted mb-1', '원래 최종 도면은 아래 도면 칸 그대로예요.'));
  if ((cur.files || []).length) panel.appendChild(filesList(cur.files));
  panel.appendChild(actionRow(data));
  if (data.can_review) panel.appendChild(revisionForm());
  panel.appendChild(statusLine());
  panel.classList.remove('d-none');
}

async function load(panel: HTMLElement): Promise<void> {
  const id = panel.getAttribute('data-order-id') || '';
  if (!id) return;
  const r = await call('/api/orders/' + encodeURIComponent(id) + '/drawing/as');
  if (!r.ok) return;   // 볼 수 없는 주문이나 오류는 조용히 숨긴다. 원래 도면 칸은 그대로다.
  render(panel, r.data);
}

function openRevisionForm(panel: HTMLElement): void {
  const f = panel.querySelector('[data-erp-as-revision-form]');
  if (!f) return;
  f.classList.remove('d-none');
  const t = f.querySelector('textarea');
  if (t) t.focus();
}

/** 누른 단추대로 서버에 보낸다. 보내지 않기로 했으면 null 이다. */
async function send(panel: HTMLElement, name: string, btn: HTMLButtonElement, base: string): Promise<Reply | null> {
  if (name === 'confirm') {
    if (!window.confirm('이 AS 도면을 확인했어요. 도면팀에 알려요.')) return null;
    btn.disabled = true;
    return call(base + 'confirm', 'POST', {});
  }
  if (name !== 'revision') return null;
  const ta = panel.querySelector<HTMLTextAreaElement>('#erp-as-revision-reason');
  const reason = ta ? ta.value.trim() : '';
  if (!reason) { setStatus(panel, '무엇을 고쳐야 하는지 적어 주세요.', false); if (ta) ta.focus(); return null; }
  btn.disabled = true;
  return call(base + 'request-revision', 'POST', { reason: reason });
}

async function act(panel: HTMLElement, name: string, btn: HTMLButtonElement): Promise<void> {
  const id = panel.getAttribute('data-order-id') || '';
  if (name === 'revision-open') { openRevisionForm(panel); return; }
  const r = await send(panel, name, btn, '/api/orders/' + encodeURIComponent(id) + '/drawing/as/');
  if (!r) return;
  if (!r.ok) { btn.disabled = false; setStatus(panel, r.message, false); return; }
  erpFollowRecordVersion(id, r.data);
  await load(panel);
  setStatus(panel, name === 'confirm' ? '확인했어요.' : '고쳐 달라고 보냈어요.', true);
}

function init(): void {
  const panel = document.getElementById('erp-as-drawing-panel');
  if (!panel) return;
  panel.addEventListener('click', function (ev) {
    const target = ev.target as Element | null;
    const btn = target && target.closest ? target.closest<HTMLButtonElement>('[data-erp-as-act]') : null;
    if (!btn) return;
    ev.preventDefault();
    // 위 선택자로 찾은 단추라 속성이 늘 있다.
    act(panel, btn.getAttribute('data-erp-as-act')!, btn);
  });
  load(panel);
}

declare global {
  interface Window {
    __FOMS_ERP_AS_DRAWING_PANEL_BOUND?: boolean;
  }
}

export function startAsDrawing(): void {
  if (window.__FOMS_ERP_AS_DRAWING_PANEL_BOUND) return;
  window.__FOMS_ERP_AS_DRAWING_PANEL_BOUND = true; // noqa: FOMS1 — 옛 스크립트와 함께 보는 '한 번만 묶기' 표시

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init, { once: true });
  } else {
    init();
  }
}
