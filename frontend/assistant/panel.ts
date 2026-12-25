/** AI 상담팀원 관리 화면의 단추와 저장. 화면은 서버가 그리고, 여기서는 바꾼 값을 보낸 뒤 같은 탭으로 다시 읽는다. */

import { startScreen } from '../shell/start';

/** 저장한 뒤 서버가 돌려준 내용. `changed` 는 값이 정말 바뀌었는지, `fields` 는 받아들이지 않은 칸의 이름이다. */
interface Saved {
  changed?: boolean;
  fields?: unknown;
}

interface Answer {
  success?: boolean;
  data?: Saved | null;
  error?: string;
}

/** `status` 가 0 이면 서버에 닿지 못했다. */
type Result =
  | { ok: true; status: number; data: Saved; error: null }
  | { ok: false; status: number; data: Saved | null; error: string };

type Kind = 'success' | 'warning' | 'danger';
type SettingInput = HTMLInputElement | HTMLSelectElement;
type WithTabs = Window & { bootstrap?: { Tab?: { getOrCreateInstance(button: Element): { show(): void } } } };

// 이 화면이 없는 문서에서는 startScreen 이 아래 함수를 하나도 부르지 않는다.
const root = document.querySelector<HTMLElement>('[data-cs-agent-panel]')!;

let busy = false;
const FLASH_KEY = 'foms.csAgentPanel.flash';

function message(kind: Kind, text: string): void {
  const box = root.querySelector('[data-cs-message]');
  if (!box) return;
  box.className = 'alert cs-agent-message alert-' + kind;
  box.textContent = text;
  box.scrollIntoView({ block: 'nearest' });
}

function keepFlash(text: string): boolean {
  try {
    window.sessionStorage.setItem(FLASH_KEY, text);
    return true;
  } catch (err) {
    return false;  // 저장소를 못 쓰면(사생활 모드 등) 글 없이 다시 읽는다 — 화면은 그대로 맞다
  }
}

function showFlash(): void {
  let text: string | null = null;
  try {
    text = window.sessionStorage.getItem(FLASH_KEY);
    window.sessionStorage.removeItem(FLASH_KEY);
  } catch (err) {
    text = null;
  }
  if (text) message('success', text);
}

function reloadAt(tabId: string): void {
  if (tabId && window.history && window.history.replaceState) {
    window.history.replaceState(null, '', window.location.pathname + window.location.search + '#' + tabId);
  }
  window.location.reload();  // 다시 읽으면 같은 탭을 연다(showTabFromHash)
}

function setBusy(on: boolean): void {
  busy = on;
  root.querySelectorAll('button').forEach(function (btn) {
    if (on) {
      btn.setAttribute('data-cs-was-disabled', btn.disabled ? '1' : '0');
      btn.disabled = true;
    } else if (btn.getAttribute('data-cs-was-disabled') === '0') {
      btn.disabled = false;
    }
  });
}

async function postJson(url: string, body: object): Promise<Result> {
  let response: Response;
  let data: Answer | null = null;
  try {
    response = await fetch(url, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      body: JSON.stringify(body)
    });
  } catch (err) {
    return { ok: false, status: 0, data: null, error: '서버에 연결하지 못했어요. 네트워크를 확인해 주세요.' };
  }
  try {
    data = await response.json();
  } catch (err) {
    data = null;
  }
  if (!data || typeof data !== 'object') {
    return { ok: false, status: response.status, data: null, error: '응답을 읽지 못했어요(' + response.status + ').' };
  }
  if (!response.ok || !data.success) {
    return { ok: false, status: response.status, data: data.data || null,
      error: data.error || '저장하지 못했어요(' + response.status + ').' };
  }
  return { ok: true, status: response.status, data: data.data || {}, error: null };
}

async function send(url: string, body: object, tabId: string): Promise<Result | null> {
  if (busy) return null;
  setBusy(true);
  const result = await postJson(url, body);
  if (result.ok) {
    const done = result.data.changed === false ? '이미 그 값이에요.' : '저장했어요. 다음 차례부터 적용돼요.';
    message('success', done);
    keepFlash(done);
    reloadAt(tabId);
    return result;
  }
  setBusy(false);
  message(result.status === 409 ? 'warning' : 'danger', result.error);
  return result;
}

function onLoopClick(btn: Element): void {
  const turnOn = btn.getAttribute('data-cs-loop') === 'on';
  const question = turnOn
    ? '감시 루프를 다시 켤까요? 다음 바퀴부터 상태 맞추기 · 보고 · 초안(스위치대로)이 다시 돌아요.'
    : '감시 루프를 멈출까요? 다음 바퀴부터 상태 맞추기 · 아침 보고 · 경보 · 초안이 모두 쉬어요.';
  if (!window.confirm(question)) return;
  send(root.getAttribute('data-loop-url')!, { on: turnOn }, 'cs-tab-switch');
}

function onDraftClick(btn: Element): void {
  if (btn.getAttribute('aria-pressed') === 'true') return;
  const mode = btn.getAttribute('data-cs-draft')!;
  const questions: Record<string, string> = {
    off: '초안을 끌까요? 감시 · 보고는 그대로 돌아요.',
    learn: '초안을 "배우기만"으로 둘까요? 초안을 쓰지 않고 손님 질문 · 사진 · 직원 답만 모아 밤마다 배워요.',
    store: '초안을 "저장만"으로 둘까요? 채널톡엔 안 올려요.',
    memo: '초안을 채널톡 상담에 직원만 보는 메모로 올릴까요? 손님께는 안 가요.'
  };
  if (!window.confirm(questions[mode] || '초안 스위치를 바꿀까요?')) return;
  send(root.getAttribute('data-draft-url')!, { mode: mode }, 'cs-tab-switch');
}

function fieldValue(input: SettingInput): string | number | boolean | null {
  const kind = input.getAttribute('data-kind');
  const raw = input.value;
  if (kind === 'bool') return raw === 'true';
  if (kind === 'choice-number') return Number(raw);
  if (kind === 'money') return raw.trim() === '' ? null : raw.trim();
  if (kind === 'int') {
    const number = Number(raw);
    return raw.trim() !== '' && Number.isInteger(number) ? number : raw;  // 틀린 값은 그대로 — 서버가 칸 이름으로 거절한다
  }
  return raw;
}

function markInvalid(form: Element, fields: readonly string[]): void {
  form.querySelectorAll<SettingInput>('[data-setting]').forEach(function (input) {
    input.classList.toggle('is-invalid', fields.indexOf(input.getAttribute('data-setting')!) !== -1);
  });
}

async function onSettingsSubmit(form: Element): Promise<void> {
  const values: Record<string, unknown> = {};
  form.querySelectorAll<SettingInput>('[data-setting]').forEach(function (input) {
    if (input.disabled) return;  // 다음 단계 칸 — 보내지 않는다
    values[input.getAttribute('data-setting')!] = fieldValue(input);
  });
  markInvalid(form, []);
  const version = Number(form.getAttribute('data-version'));
  const result = await send(root.getAttribute('data-settings-url')!,
    { values: values, expected_version: version }, 'cs-tab-brain');
  if (!result || result.ok) return;
  if (result.status === 400 && result.data && Array.isArray(result.data.fields)) {
    markInvalid(form, result.data.fields);
  }
  if (result.status === 409 && window.confirm(result.error + '\n지금 값을 새로 불러올까요? 입력한 값은 사라져요.')) {
    reloadAt('cs-tab-brain');
  }
}

function showTabFromHash(): void {
  const id = (window.location.hash || '').replace('#', '');
  if (!id || !(window as WithTabs).bootstrap || !(window as WithTabs).bootstrap!.Tab) return;
  const button = root.querySelector('[data-bs-target="#' + id + '"]');
  if (button) (window as WithTabs).bootstrap!.Tab!.getOrCreateInstance(button).show();
}

function onClick(event: Event): void {
  const loopBtn = (event.target as Element).closest('[data-cs-loop]');
  if (loopBtn) { onLoopClick(loopBtn); return; }
  const draftBtn = (event.target as Element).closest('[data-cs-draft]');
  if (draftBtn) { onDraftClick(draftBtn); return; }
  if ((event.target as Element).closest('[data-cs-calc-check]')) {
    if (!window.confirm('스토어 가격과 계산기 값이 같나요? 오늘부터 14일 동안 AI 견적이 계산기 금액을 써요.')) return;
    send(root.getAttribute('data-calc-check-url')!, {}, 'cs-tab-switch');
    return;
  }
  if ((event.target as Element).closest('[data-cs-reload]')) reloadAt('cs-tab-records');
}

function onSubmit(event: Event): void {
  const form = (event.target as Element).closest('[data-cs-settings]');
  if (!form) return;
  event.preventDefault();
  onSettingsSubmit(form);
}

function onTabShown(event: Event): void {
  const target = ((event.target as Element).getAttribute('data-bs-target') || '').replace('#', '');
  if (target && window.history && window.history.replaceState) {
    window.history.replaceState(null, '', '#' + target);
  }
}

startScreen('[data-cs-agent-panel]', '__FOMS_CS_AGENT_PANEL_BOUND', () => {
  root.addEventListener('click', onClick);
  root.addEventListener('submit', onSubmit);
  root.addEventListener('shown.bs.tab', onTabShown);
  showTabFromHash();
  showFlash();
});
