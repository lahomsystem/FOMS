/** 달력의 칸 색 기준을 고치는 시트. 관리자와 팀장이 고치고 모든 직원이 같은 색을 본다. */

import { oldScriptRan } from '../../shell/hub';

interface Colors {
  yellow_from?: number | null;
  pink_from?: number | null;
  enabled?: boolean;
}

interface ColorsAnswer {
  success?: boolean;
  data?: { version: number; colors?: Colors } | null;
  error?: string;
}

interface ColorsForm extends HTMLFormElement {
  readonly elements: HTMLFormControlsCollection & {
    yellow_from: HTMLInputElement;
    pink_from: HTMLInputElement;
    enabled: HTMLInputElement;
  };
}

/** 만원 단위. null 은 그 색을 쓰지 않는다는 뜻이고, undefined 는 숫자가 아니라는 뜻이다. */
interface Limits {
  yellow: number | null | undefined;
  pink: number | null | undefined;
}

declare global {
  interface Window {
    fomsCsrfToken?: () => string;
  }
}

/** `version` 은 마지막으로 읽은 기준의 번호. 그사이 다른 사람이 바꿨는지 서버가 이 번호로 안다. */
const state: { version: number; opener: HTMLElement | null } = { version: 0, opener: null };

function sheetEl(): HTMLElement | null {
  return document.querySelector<HTMLElement>('[data-foms-colors-sheet]');
}

function formOf(sheet: HTMLElement): ColorsForm {
  return sheet.querySelector<ColorsForm>('[data-foms-colors-form]')!;
}

function showError(sheet: HTMLElement, message: string): void {
  const box = sheet.querySelector<HTMLElement>('[data-foms-colors-error]');
  if (!box) {
    return;
  }
  box.textContent = message || '';
  box.hidden = !message;
}

function fill(sheet: HTMLElement, colors: Colors): void {
  const form = formOf(sheet);
  form.elements.yellow_from.value = colors.yellow_from == null ? '' : String(colors.yellow_from);
  form.elements.pink_from.value = colors.pink_from == null ? '' : String(colors.pink_from);
  form.elements.enabled.checked = !!colors.enabled;
}

function endpoint(sheet: HTMLElement): string {
  return sheet.getAttribute('data-foms-colors-endpoint') || '/erp/dashboard/calendar-colors';
}

async function load(sheet: HTMLElement): Promise<void> {
  try {
    const res = await fetch(endpoint(sheet), { headers: { 'X-Requested-With': 'fetch' }, credentials: 'same-origin' });
    const data = await res.json() as ColorsAnswer | null;
    if (!data || !data.success || !data.data) {
      throw new Error('load failed');
    }
    state.version = data.data.version || 0;
    fill(sheet, data.data.colors || {});
    showError(sheet, '');
  } catch {
    showError(sheet, '기준을 불러오지 못했어요. 잠시 뒤 다시 열어 주세요.');
  }
}

function open(opener: HTMLElement): void {
  const sheet = sheetEl();
  if (!sheet) {
    return;
  }
  state.opener = opener;
  sheet.hidden = false;
  document.body.classList.add('foms-tower-sheet-open');
  void load(sheet).then(function () {
    const first = sheet.querySelector<HTMLInputElement>('input[name="yellow_from"]');
    if (first) {
      first.focus();
    }
  });
}

function close(): void {
  const sheet = sheetEl();
  if (!sheet || sheet.hidden) {
    return;
  }
  sheet.hidden = true;
  document.body.classList.remove('foms-tower-sheet-open');
  if (state.opener && state.opener.isConnected) {
    state.opener.focus();
  }
}

/** 빈 칸이면 null, 숫자가 아니면 undefined 를 돌려준다. */
function readMan(value: string): number | null | undefined {
  const text = String(value || '').replace(/,/g, '').trim();
  if (!text) {
    return null;
  }
  return /^\d+$/.test(text) ? parseInt(text, 10) : undefined;
}

/** 저장하면 안 되는 까닭. 괜찮으면 빈 글이다. */
function problemOf({ yellow, pink }: Limits): string {
  if (yellow === undefined || pink === undefined) {
    return '기준은 0 이상의 숫자로 넣어 주세요.';
  }
  if (yellow != null && pink != null && pink <= yellow) {
    return '분홍 기준은 노랑 기준보다 커야 해요.';
  }
  return '';
}

function post(sheet: HTMLElement, { yellow, pink }: Limits): Promise<Response> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json', 'X-Requested-With': 'fetch' };
  if (typeof window.fomsCsrfToken === 'function') {
    headers['X-CSRF-Token'] = window.fomsCsrfToken();
  }
  return fetch(endpoint(sheet), {
    method: 'POST',
    credentials: 'same-origin',
    headers: headers,
    body: JSON.stringify({
      enabled: formOf(sheet).elements.enabled.checked,
      yellow_from: yellow,
      pink_from: pink,
      settings_version: state.version,
    }),
  });
}

async function takeAnswer(sheet: HTMLElement, res: Response): Promise<void> {
  const data = await res.json() as ColorsAnswer | null;
  if (res.status === 409) {
    await load(sheet);
    showError(sheet, data?.error || '다른 사람이 먼저 바꿨어요. 새로 불러왔어요.');
    return;
  }
  if (!data || !data.success) {
    showError(sheet, data?.error || '저장하지 못했어요.');
    return;
  }
  // 성공했다면서 내용이 비었으면 여기서 오류가 나고, 저장하지 못했다고 알린다.
  state.version = data.data!.version;
  close();
  reloadCalendar();
}

async function save(sheet: HTMLElement): Promise<void> {
  const form = formOf(sheet);
  const limits = { yellow: readMan(form.elements.yellow_from.value), pink: readMan(form.elements.pink_from.value) };
  const problem = problemOf(limits);
  if (problem) {
    showError(sheet, problem);
    return;
  }
  const button = form.querySelector<HTMLButtonElement>('[type="submit"]')!;
  button.disabled = true;
  try {
    await takeAnswer(sheet, await post(sheet, limits));
  } catch {
    showError(sheet, '저장하지 못했어요. 연결을 확인해 주세요.');
  } finally {
    button.disabled = false;
  }
}

function reloadCalendar(): void {
  const tower = document.querySelector('[data-foms-tower]');
  if (tower) {
    tower.dispatchEvent(new CustomEvent('foms:tower-calendar-reload'));
  }
}

function onClick(event: MouseEvent): void {
  const target = event.target as Element;
  const opener = target.closest<HTMLElement>('[data-foms-colors-open]');
  if (opener) {
    open(opener);
    return;
  }
  if (target.closest('[data-foms-colors-close]')) {
    close();
  }
}

function onSubmit(event: SubmitEvent): void {
  const form = (event.target as Element).closest('[data-foms-colors-form]');
  if (!form) {
    return;
  }
  event.preventDefault();
  void save(form.closest<HTMLElement>('[data-foms-colors-sheet]')!);
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape') {
    close();
  }
}

/** 옛 스크립트도 문서에서 듣는다. 둘 다 받으면 저장이 두 번 나가므로, 일이 생길 때마다 보고 물러난다. */
function listen<K extends keyof DocumentEventMap>(type: K, handler: (event: DocumentEventMap[K]) => void): void {
  document.addEventListener(type, (event) => {
    if (!oldScriptRan('__FOMS_TOWER_COLORS_BOUND')) handler(event);
  });
}

/** 톱니 단추는 달을 넘길 때마다 새로 생기므로 문서에서 듣는다. 화면을 여러 번 열어도 한 번만 건다. */
export function listenForColors(): void {
  const page = document.documentElement;
  if (page.dataset.towerColors) return;
  page.dataset.towerColors = 'listening';
  listen('click', onClick);
  listen('submit', onSubmit);
  listen('keydown', onKeydown);
}
