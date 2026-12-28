/** 보낸 수정 요청을 고치는 창. 남길 파일을 고르고 새 파일을 더할 수 있다. */
import { type Refusal, attr, q, readJson, reasonOf, sendJson, setDisabled, show, startOnce, targetOf, typed } from './dom';

interface RevisionFile {
  key: string;
  filename: string;
}

/** 서버가 창에 실어 둔 지금 요청. */
interface Revision {
  files: Partial<RevisionFile>[];
  note: string;
  target_file_keys: string[];
  target_drawing_keys: string[];
}

declare global {
  interface Window {
    /** 상세 화면이 내놓는다. 파일을 올리고 올린 결과를 돌려준다. */
    fomsDrawingUploadRevisionFiles?: (files: File[]) => Promise<unknown>;
  }
}

/** 보낼 값. `error` 가 있으면 보내지 않고 그 글을 보인다. */
type Draft = { error: string } | { note: string; targets: string[]; kept: RevisionFile[]; added: File[] };

const MODAL_ID = 'dwRevisionEditModal';
// 서버의 한도와 같은 값이다(남길 파일 + 새 파일).
const MAX_REVISION_FILES = 20;
let prefill: Partial<Revision> = {};
let busy = false;

function list<T>(value: unknown): T[] {
  return Array.isArray(value) ? value as T[] : [];
}

function fileRow(file: Partial<RevisionFile>, index: number): HTMLElement {
  const wrap = document.createElement('div');
  wrap.className = 'form-check';
  const input = document.createElement('input');
  input.type = 'checkbox';
  input.className = 'form-check-input';
  input.id = `dw-edit-keep-${index}`;
  input.checked = true;
  input.setAttribute('data-edit-keep-index', String(index));
  const label = document.createElement('label');
  label.className = 'form-check-label';
  label.htmlFor = input.id;
  label.textContent = String(file.filename || file.key);
  wrap.append(input, label);
  return wrap;
}

/** 지금 붙어 있는 파일 목록. 이름은 사람이 적은 글이라 textContent 로만 넣는다. */
function renderFiles(root: Element): void {
  const box = q(root, '[data-edit-files]');
  if (!box) return;
  box.textContent = '';
  const files = list<Partial<RevisionFile> | null>(prefill.files);
  if (!files.length) box.textContent = '붙어 있는 파일이 없어요.';
  files.forEach((file, index) => {
    if (file?.key) box.appendChild(fileRow(file, index));
  });
}

function reset(root: Element): void {
  busy = false;
  prefill = readJson<Revision>(attr(root, 'data-edit-revision')) ?? {};
  const fileKeys = list<string>(prefill.target_file_keys);
  const targets = fileKeys.length ? fileKeys : list<string>(prefill.target_drawing_keys);
  root.querySelectorAll<HTMLInputElement>('input[name="dw-edit-target"]').forEach((input) => {
    input.checked = targets.includes(input.value);
  });
  const note = q<HTMLTextAreaElement>(root, '#dw-edit-note');
  if (note) note.value = String(prefill.note || '');
  const newFiles = q<HTMLInputElement>(root, '#dw-edit-new-files');
  if (newFiles) newFiles.value = '';
  setDisabled(q<HTMLButtonElement>(root, '[data-edit-submit]'), false);
  show(q(root, '[data-edit-error]'), '');
  renderFiles(root);
}

function keptFiles(root: Element): RevisionFile[] {
  const files = list<Partial<RevisionFile>>(prefill.files);
  return [...root.querySelectorAll<HTMLInputElement>('[data-edit-keep-index]')].filter((input) => input.checked)
    .map((input) => files[Number(attr(input, 'data-edit-keep-index'))])
    .flatMap((file) => file?.key ? [{ key: file.key, filename: file.filename || '' }] : []);
}

function readDraft(root: Element): Draft {
  const note = typed(root, '#dw-edit-note');
  if (!note) return { error: '요청 내용을 적어 주세요.' };
  const targets = [...root.querySelectorAll<HTMLInputElement>('input[name="dw-edit-target"]:checked')].map((input) => input.value);
  if (Number(attr(root, 'data-drawing-count')) > 1 && !targets.length) return { error: '도면이 2장 이상이면 어느 도면인지 꼭 골라요.' };
  const added = [...(q<HTMLInputElement>(root, '#dw-edit-new-files')?.files ?? [])];
  const kept = keptFiles(root);
  if (kept.length + added.length > MAX_REVISION_FILES) return { error: `사진·파일은 ${MAX_REVISION_FILES}개까지 붙일 수 있어요. 줄여 주세요.` };
  if (added.length && typeof window.fomsDrawingUploadRevisionFiles !== 'function') {
    return { error: '파일을 올릴 수 없어요 — 화면을 새로고침한 뒤 다시 해 주세요.' };
  }
  return { note, targets, kept, added };
}

/** 새 파일을 올린다. 하나라도 못 올리면 던진다. */
async function upload(root: Element, added: File[]): Promise<unknown[]> {
  const statusLine = q(root, '[data-edit-status]');
  show(statusLine, added.length ? `사진·파일 ${added.length}개 올리는 중이에요…` : '');
  try {
    const uploaded = added.length ? list(await window.fomsDrawingUploadRevisionFiles?.(added)) : [];
    if (uploaded.length !== added.length) throw new Error('일부 파일을 올리지 못했어요. 다시 해 주세요.');
    return uploaded;
  } finally {
    show(statusLine, '');
  }
}

/** 고친 요청을 보낸다. 끊기면 브라우저가 준 글이 보이도록 그대로 던진다. */
async function save(orderId: string, body: object): Promise<void> {
  const answer = await sendJson<Refusal>(`/api/orders/${encodeURIComponent(orderId)}/request-revision/edit`, body);
  if (!answer.data?.success) throw new Error(`고치지 못했어요 — ${reasonOf(answer)}`);
}

async function submit(root: Element | null): Promise<void> {
  if (busy || !root) return;
  const errorLine = q(root, '[data-edit-error]');
  const button = q<HTMLButtonElement>(root, '[data-edit-submit]');
  const draft = readDraft(root);
  if ('error' in draft) {
    show(errorLine, draft.error);
    return;
  }
  busy = true;
  setDisabled(button, true);
  show(errorLine, '');
  try {
    const orderId = attr(root, 'data-order-id');
    const files = [...draft.kept, ...await upload(root, draft.added)];
    await save(orderId, { note: draft.note, files, ...(draft.targets.length ? { target_file_keys: draft.targets } : {}) });
    window.location.href = `/erp/drawing-workbench/${encodeURIComponent(orderId)}?tab=requests`;
  } catch (error) {
    show(errorLine, (error as Error | null)?.message || '고치는 중 오류가 났어요. 잠시 뒤 다시 해 주세요.');
    busy = false;
    setDisabled(button, false);
  }
}

function onOpen(event: Event): void {
  const root = targetOf(event);
  if (root?.id === MODAL_ID) reset(root);
}

function onClick(event: Event): void {
  if (!targetOf(event)?.closest('[data-edit-submit]')) return;
  event.preventDefault();
  void submit(document.getElementById(MODAL_ID));
}

export function startRevisionEdit(): void {
  startOnce('__FOMS_DRAWING_REVISION_EDIT_BOUND', () => {
    document.addEventListener('show.bs.modal', onOpen);
    document.addEventListener('click', onClick);
  });
}
