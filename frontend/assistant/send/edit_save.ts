/** '왜 고쳤나요' 칸의 이유와 사진을 저장한다. 보내기를 막지 않고, 보냄이 굳은 뒤에 이유, 사진 한 장씩 차례로 올린다. */

import { ask } from './screen';
import type { Kind, Result } from './screen';

/** 붙인 사진 한 장. `gone` 은 직원이 뺀 사진이고, `seq` 는 서버가 저장하며 준 번호다. */
export interface Photo {
  blob: Blob;
  type: string;
  url: string;
  noPersonal: boolean;
  state: 'ready' | 'saving' | 'saved' | 'failed' | 'gone';
  seq: number | null;
}

interface Saved {
  message?: string;
  seq?: number;
}

/** 사진 한 장 multipart 칸 — no_personal 은 '1' · '0'. */
export function photoBody(item: Pick<Photo, 'type' | 'noPersonal'>): { field: string; name: string; no_personal: string } {
  return { field: 'photo', name: item.type === 'image/png' ? 'photo.png' : 'photo.jpg', no_personal: item.noPersonal ? '1' : '0' };
}

// 이 칸은 수정하기 화면에만, 그것도 스위치가 켜졌을 때만 있다. 없으면 startDetail 이 아래 함수를 하나도 부르지 않는다.
export const root = document.querySelector<HTMLDetailsElement>('[data-cs-detail]')!;
export const screen = document.querySelector<HTMLElement>('[data-cs-send]')!;

export function safeJsonParse<T>(value: string | null, fallback: T | null): T | null {
  try { return JSON.parse(value!); } catch (err) { return fallback; }
}

export const text = document.querySelector<HTMLTextAreaElement>('[data-cs-detail-text]');
const list = document.querySelector('[data-cs-detail-photos]');
export const again = document.querySelector('[data-cs-detail-save]');
export const items: Photo[] = [];
export let sent = false;
let saving = false;
let savedText: string | null = null;

export function status(kind: Kind, words?: string): void {
  const line = screen.querySelector('[data-cs-detail-status]');
  if (!line) return;
  line.className = 'small cs-detail__status cs-detail__status--' + kind;
  line.textContent = words as string | null;
}

export function alive(): Photo[] {
  return items.filter(function (item) { return item.state !== 'gone'; });
}

export function render(): void {
  if (!list) return;
  while (list.firstChild) list.removeChild(list.firstChild);
  alive().forEach(function (item) {
    const li = document.createElement('li');
    li.className = 'cs-detail__photo';
    const img = document.createElement('img');
    img.className = 'cs-detail__thumb';
    img.alt = '붙인 사진 미리보기';
    img.src = item.url;
    const label = document.createElement('label');
    label.className = 'small cs-detail__check';
    const box = document.createElement('input');
    box.type = 'checkbox';
    box.className = 'form-check-input me-1';
    box.checked = item.noPersonal;
    box.disabled = item.state === 'saved' || item.state === 'saving';
    box.addEventListener('change', function () { item.noPersonal = box.checked; });
    label.appendChild(box);
    label.appendChild(document.createTextNode('손님 얼굴 · 이름 · 전화 · 주소가 안 보여요'));
    const state = document.createElement('span');
    state.className = 'small text-muted';
    state.textContent = ({ ready: '', saving: '올리는 중…', saved: '저장함', failed: '실패(다시 저장)' } as Partial<Record<Photo['state'], string>>)[item.state] || '';
    const drop = document.createElement('button');
    drop.type = 'button';
    drop.className = 'btn btn-outline-danger btn-sm';
    drop.textContent = '빼기';
    drop.disabled = item.state === 'saving';
    drop.addEventListener('click', function () { remove(item); });
    [img, label, state, drop].forEach(function (el) { li.appendChild(el); });
    list.appendChild(li);
  });
}

function call(url: string, init: RequestInit): Promise<Result<Saved>> {
  return ask(url, Object.assign({ credentials: 'same-origin', headers: { 'Accept': 'application/json' } }, init), '응답을 읽지 못했어요.');
}

async function remove(item: Photo): Promise<void> {
  if (item.seq) {
    const res = await call(root.getAttribute('data-photo-url') + '/' + item.seq, { method: 'DELETE' });
    if (!res.ok) { status('warning', (res.data && res.data.message) || res.error || '사진을 지우지 못했어요.'); return; }
    status('secondary', res.data!.message);
  }
  item.state = 'gone';
  URL.revokeObjectURL(item.url);
  render();
}

async function saveText(): Promise<boolean> {
  const value = text ? text.value : '';
  if (value === (savedText === null ? '' : savedText)) return true;
  status('info', '이유 저장 중…');
  const res = await call(root.getAttribute('data-detail-url')!, {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
    body: JSON.stringify({ detail: value })
  });
  if (!res.ok) { status('warning', (res.data && res.data.message) || res.error || '이유를 저장하지 못했어요.'); return false; }
  savedText = value;
  return true;
}

async function savePhoto(item: Photo): Promise<Result<Saved>> {
  const form = new FormData();
  const part = photoBody(item);
  form.append(part.field, item.blob, part.name);
  form.append('no_personal', part.no_personal);
  item.state = 'saving';
  render();
  const res = await call(root.getAttribute('data-photo-url')!, { method: 'POST', body: form });
  item.state = res.ok ? 'saved' : 'failed';
  if (res.ok) item.seq = res.data!.seq!;
  render();
  return res;
}

/** 한 장씩 차례로 올린다. 한 장이 안 돼도 나머지는 올리고, 몇 장이 왜 안 됐는지 돌려준다. */
async function savePhotos(todo: readonly Photo[]): Promise<{ failed: number; last: string }> {
  let failed = 0;
  let last = '';
  for (const item of todo) {
    const res = await savePhoto(item);
    if (!res.ok) { failed += 1; last = (res.data && res.data.message) || res.error; }
  }
  return { failed, last };
}

export async function saveAll(): Promise<void> {
  if (saving) return;
  saving = true;
  const textOk = await saveText();
  const todo = alive().filter(function (item) { return item.state === 'ready' || item.state === 'failed'; });
  const { failed, last } = await savePhotos(todo);
  saving = false;
  const bad = !textOk || failed > 0;
  if (failed) status('warning', '사진 ' + failed + '장 실패(다시 저장) — ' + last);
  else if (textOk && (savedText || todo.length)) status('success', '저장했어요.');
  if (again) again.classList.toggle('d-none', !bad && sent && !dirty());
}

export function dirty(): boolean | null {
  return text && text.value !== (savedText === null ? '' : savedText);
}

export function onSent(): void {
  sent = true;
  saveAll();
}
