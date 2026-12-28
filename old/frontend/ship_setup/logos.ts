/** 발주사 로고 탭. 더하기 · 이름 바꾸기 · 그림 바꾸기 · 지우기는 누르는 즉시 저장한다. */
import { reasonText } from '../shell/api';
import { need } from './need';

interface Logo {
  id: string;
  name: string;
  src: string;
}

interface LogoList {
  items?: Logo[];
}

let root: HTMLElement;
let list: HTMLElement;
let statusEl: HTMLElement;
let canEdit = false;
const API = '/api/erp/orderer-logos';

function say(text: string, bad?: boolean): void {
  statusEl.textContent = text || '';
  statusEl.classList.toggle('text-danger', !!bad);
  statusEl.classList.toggle('text-muted', !bad);
}

function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (cls) { node.className = cls; }
  if (text != null) { node.textContent = text; }
  return node;
}

/** 서버에 묻고 답을 돌려준다. 안 되면 까닭을 화면에 적고 null 을 준다. */
async function call(url: string, options: RequestInit): Promise<LogoList | null> {
  try {
    const res = await fetch(url, options);
    const data = await res.json();
    if (!res.ok || !data.success) { say(reasonText(data.error) || data.message || '처리하지 못했습니다.', true); return null; }
    return data.data;
  } catch {
    say('네트워크 오류로 처리하지 못했습니다. 잠시 뒤 다시 해 주세요.', true);
    return null;
  }
}

function send(url: string, method: string, form?: FormData): Promise<LogoList | null> {
  return call(url, { method: method, body: form || null, headers: { 'X-Requested-With': 'XMLHttpRequest' }, credentials: 'same-origin' });
}

function fileButton(label: string, onPick: (file: File) => void): HTMLElement {
  const wrap = el('label', 'btn btn-sm btn-outline-secondary mb-0', label);
  const input = el('input');
  input.type = 'file';
  input.accept = '.png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp';
  input.hidden = true;
  input.addEventListener('change', function () {
    if (input.files && input.files[0]) { onPick(input.files[0]); }
    input.value = '';
  });
  wrap.appendChild(input);
  return wrap;
}

function renderRow(item: Logo): HTMLElement {
  const row = el('li', 'list-group-item d-flex gap-2 align-items-center px-0 orderer-logo-row');
  row.setAttribute('data-ol-id', item.id);
  const img = el('img', 'orderer-logo-thumb');
  img.alt = item.name + ' 로고';
  img.src = item.src;
  row.appendChild(img);
  const name = el('input', 'form-control form-control-sm orderer-logo-name');
  name.type = 'text';
  name.value = item.name;
  name.maxLength = 40;
  name.disabled = !canEdit;
  name.setAttribute('aria-label', '발주사 이름');
  name.addEventListener('change', function () { rename(item, name); });
  row.appendChild(name);
  if (canEdit) {
    row.appendChild(fileButton('그림 바꾸기', function (file) { swapImage(item, file); }));
    const del = el('button', 'btn btn-sm btn-outline-danger', '지우기');
    del.type = 'button';
    del.addEventListener('click', function () { remove(item); });
    row.appendChild(del);
  }
  return row;
}

function render(items: Logo[]): void {
  list.textContent = '';
  if (!items.length) { list.appendChild(el('li', 'list-group-item text-muted px-0', '등록된 발주사가 없습니다.')); }
  items.forEach(function (item) { list.appendChild(renderRow(item)); });
}

/** 답에 목록이 들어 있으면 그것으로, 없으면 서버에서 새로 받아 그린다. */
async function refresh(data?: LogoList | null): Promise<void> {
  if (data) { render(data.items || []); return; }
  const loaded = await call(API, { credentials: 'same-origin' });
  if (loaded) { render(loaded.items || []); }
}

async function rename(item: Logo, input: HTMLInputElement): Promise<void> {
  const form = new FormData();
  form.append('name', input.value);
  const data = await send(API + '/' + encodeURIComponent(item.id), 'POST', form);
  if (data) { say('이름을 바꿨습니다.'); }
  refresh(data);
}

async function swapImage(item: Logo, file: File): Promise<void> {
  const form = new FormData();
  form.append('file', file);
  const data = await send(API + '/' + encodeURIComponent(item.id), 'POST', form);
  if (data) { say('그림을 바꿨습니다.'); }
  refresh(data);
}

async function remove(item: Logo): Promise<void> {
  if (!window.confirm("'" + item.name + "' 로고를 지울까요?")) { return; }
  const data = await send(API + '/' + encodeURIComponent(item.id), 'DELETE');
  if (data) { say('지웠습니다.'); }
  refresh(data);
}

function bindAdd(): void {
  const form = root.querySelector<HTMLFormElement>('[data-ol-add]');
  if (!form) { return; }
  form.addEventListener('submit', async function (e) {
    e.preventDefault();
    const body = new FormData(form);
    const data = await send(API, 'POST', body);
    if (data) { form.reset(); say('추가했습니다.'); render(data.items || []); }
  });
}

/** 로고 탭을 켠다. 목록은 열자마자 서버에서 받는다. */
export function startLogos(screen: HTMLElement): void {
  root = need(screen, '#orderer-logos-root');
  list = need(root, '[data-ol-list]');
  statusEl = need(root, '[data-ol-status]');
  canEdit = root.getAttribute('data-can-edit') === '1';
  bindAdd();
  refresh();
}
