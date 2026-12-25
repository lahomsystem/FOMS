/**
 * AS 도면 카드에 다른 프로그램으로 그린 도면을 올리고 뺀다. 도면이라 줄이지 않고 원본 그대로 올린다.
 * 올린 파일은 카드의 [AS 도면 보내기]를 눌러야 나간다.
 */
import { base, card, lock, reloadSoon, setStatus } from './as-card';
import { askServer, refusalOf } from './server';

const MAX_FILES = 20;
/** 서버가 한 번에 받는 크기와 같다. */
const MAX_TOTAL = 50 * 1024 * 1024;
const NAME_OK = /\.(png|jpe?g|gif|webp|pdf)$/i;

let isBusy = false;
/** 끊겨서 같은 파일을 다시 올릴 때 같은 열쇠를 써서 두 번 저장되지 않게 한다. */
let lastTry = { sign: '', key: '' };

function newKey(): string {
  if (typeof window.crypto?.randomUUID === 'function') return window.crypto.randomUUID();
  return `asf-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
}

/** 카드를 잠그고 부탁한다. 서버가 받아들이지 않으면 까닭을 적고 잠금을 푼다. 받아들였으면 참이고 카드는 잠긴 채다. */
async function sendLocked(path: string, key: string, options: RequestInit): Promise<boolean> {
  const answer = await askServer(`${base()}/drawing/as/files${path}`, {
    ...options,
    headers: { Accept: 'application/json', 'Idempotency-Key': key },
  });
  const refused = refusalOf(answer, '인터넷 연결을 확인하고 다시 해 주세요.', '저장하지 못했습니다. 잠시 뒤 다시 해 주세요.');
  if (!refused) return true;
  isBusy = false;
  lock(false);
  setStatus(refused, false);
  return false;
}

/** 올리기 전에 화면에서 먼저 거른다. 서버가 내용까지 다시 본다. 문제가 없으면 빈 글이다. */
function problem(files: File[]): string {
  if (files.length > MAX_FILES) return `한 번에 ${MAX_FILES}개까지 올릴 수 있습니다.`;
  for (const { name, size } of files) {
    if (!NAME_OK.test(name)) return `‘${name}’ 파일은 올릴 수 없습니다. 그림과 PDF만 올려 주세요.`;
    if (!size) return `‘${name}’ 파일은 내용이 비어 있습니다.`;
  }
  const total = files.reduce((sum, { size }) => sum + size, 0);
  return total > MAX_TOTAL ? '한 번에 50MB까지 올릴 수 있습니다. 나누어 올려 주세요.' : '';
}

async function upload(files: File[]): Promise<void> {
  const bad = problem(files);
  if (bad) {
    setStatus(bad, false);
    return;
  }
  const sign = files.map(({ name, size, lastModified }) => [name, size, lastModified].join('|')).join('/');
  if (lastTry.sign !== sign) lastTry = { sign, key: newKey() };
  const form = new FormData();
  files.forEach((file) => form.append('file', file, file.name));
  isBusy = true;
  lock(true);
  setStatus(`파일 ${files.length}개를 올리고 있습니다…`, true);
  if (!await sendLocked('', lastTry.key, { method: 'POST', body: form })) return;
  // 새 그림은 서버가 그린 목록으로 보여 준다. 새로 읽을 때까지 단추는 잠가 둔다.
  setStatus('파일을 올렸습니다.', true);
  reloadSoon(300);
}

function showCount(shown: Element, count: number): void {
  shown.querySelectorAll('[data-dw-as-send-count]').forEach((place) => { place.textContent = String(count); });
  shown.querySelector('[data-dw-as-act="transfer"]')?.setAttribute('data-count', String(count));
}

async function drop(button: Element): Promise<void> {
  const item = button.closest('li');
  const list = item?.parentElement;
  isBusy = true;
  lock(true);
  const id = button.getAttribute('data-dw-as-file-drop') || '';
  if (!await sendLocked(`/${encodeURIComponent(id)}`, newKey(), { method: 'DELETE' })) return;
  item?.remove();
  const shown = card();
  // 카드가 없는 화면으로 옮겼으면 여기서 멈춘다. 화면을 새로 읽을 때까지 이 카드의 파일은 다시 올리거나 뺄 수 없다.
  if (!shown || !list) return;
  const left = list.querySelectorAll('li').length;
  showCount(shown, left);
  setStatus('', true);
  if (!left) {
    // 보낼 것이 없으면 단추와 안내가 달라지므로 서버가 그린 화면으로 맞춘다.
    reloadSoon(1);
    return;
  }
  isBusy = false;
  lock(false);
}

function onClick(event: Event): void {
  const target = event.target instanceof Element ? event.target : null;
  const shown = target?.closest('#dw-as-card');
  if (!target || !shown || isBusy) return;
  if (target.closest('[data-dw-as-file-pick]')) {
    shown.querySelector<HTMLInputElement>('[data-dw-as-file-input]')?.click();
    return;
  }
  const button = target.closest('[data-dw-as-file-drop]');
  if (button) void drop(button);
}

function onChange({ target }: Event): void {
  if (!(target instanceof HTMLInputElement) || !target.matches('[data-dw-as-file-input]')) return;
  const files = Array.from(target.files ?? []);
  // 같은 파일을 다시 골라도 바뀐 것으로 알게 한다.
  target.value = '';
  if (files.length && !isBusy) void upload(files);
}

export function startAsFiles(): void {
  document.addEventListener('click', onClick);
  document.addEventListener('change', onChange);
}
