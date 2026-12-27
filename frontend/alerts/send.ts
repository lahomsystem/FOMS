/** 관리자가 알림을 보낸다. 모두에게, 한 팀에, 고른 사람에게 보낼 수 있다. */
import { html, setHtml } from '../shell/html';

interface User { id: number; name: string; team?: string | null; role?: string }

type Page = Window & { FOMSNotificationWrite?: { fetch: (url: string, options: RequestInit) => Promise<Response> } };

const find = <T extends HTMLElement>(id: string): T => document.getElementById(id) as T;

const form = find<HTMLFormElement>('notifSendForm');
const teamWrap = find('team-select-wrap');
const userWrap = find('user-select-wrap');
const userSelect = find<HTMLSelectElement>('noti-users');
const resultDiv = find('send-result');
const sendBtn = find<HTMLButtonElement>('send-btn');
let usersLoaded = false;

function userOption({ id, name, team, role }: User): HTMLOptionElement {
  const option = document.createElement('option');
  option.value = String(id);
  option.textContent = name + (team ? ` (${team})` : '') + (role === 'ADMIN' ? ' [관리자]' : '');
  return option;
}

/** 못 받으면 아무 말 없이 두고, '사용자' 를 다시 고를 때 또 받는다. */
async function loadUsers(): Promise<void> {
  try {
    const data = await (await fetch('/admin/api/users')).json() as { success?: boolean; users: User[] };
    if (!data.success) return;
    userSelect.innerHTML = '';
    data.users.forEach((user) => userSelect.appendChild(userOption(user)));
    usersLoaded = true;
  } catch { /* 고를 사람이 없으면 보낼 때 고르라고 알린다. */ }
}

function onTargetChange(this: HTMLInputElement): void {
  teamWrap.classList.toggle('d-none', this.value !== 'TEAM');
  userWrap.classList.toggle('d-none', this.value !== 'USER');
  if (this.value === 'USER' && !usersLoaded) void loadUsers();
}

/** 칸에 적힌 값. 대상을 바꿔도 앞서 고른 팀과 사람이 그대로 실린다. */
function readForm() {
  const users = Array.from(userSelect.selectedOptions, (option) => parseInt(option.value, 10));
  return {
    title: find<HTMLInputElement>('noti-title').value.trim(),
    message: find<HTMLTextAreaElement>('noti-message').value.trim(),
    is_urgent: find<HTMLInputElement>('noti-urgent').checked,
    target_type: document.querySelector<HTMLInputElement>('input[name="target_type"]:checked')!.value,
    target_team: find<HTMLSelectElement>('noti-team').value || null,
    target_user_ids: users.length > 0 ? users : null,
  };
}

function missing({ title, target_type, target_team, target_user_ids }: ReturnType<typeof readForm>): string {
  if (!title) return '제목을 입력해주세요.';
  if (target_type === 'TEAM' && !target_team) return '팀을 선택해주세요.';
  if (target_type === 'USER' && !target_user_ids) return '사용자를 선택해주세요.';
  return '';
}

function showResult(success: boolean | undefined, message: string | undefined): void {
  resultDiv.className = `mt-3 alert alert-${success ? 'success' : 'danger'}`;
  setHtml(resultDiv, html`<i class="fas fa-${success ? 'check' : 'times'}-circle me-1"></i> ${message || ''}`);
}

async function showAnswer(sent: Promise<Response>): Promise<void> {
  try {
    const data = await (await sent).json() as { success?: boolean; message?: string };
    showResult(data.success, data.message);
    if (data.success) {
      form.reset();
      teamWrap.classList.add('d-none');
      userWrap.classList.add('d-none');
    }
  } catch {
    resultDiv.className = 'mt-3 alert alert-danger';
    resultDiv.textContent = '발송 중 오류가 발생했습니다.';
  } finally {
    sendBtn.disabled = false;
    setHtml(sendBtn, html`<i class="fas fa-paper-plane me-1"></i> 알림 발송`);
  }
}

function onSubmit(e: Event): void {
  e.preventDefault();
  const body = readForm();
  const lack = missing(body);
  if (lack) {
    window.alert(lack);
    return;
  }
  sendBtn.disabled = true;
  setHtml(sendBtn, html`<i class="fas fa-spinner fa-spin me-1"></i> 발송 중...`);
  resultDiv.classList.add('d-none');
  void showAnswer((window as Page).FOMSNotificationWrite!.fetch('/erp/api/notifications/send', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }));
}

export function startSend(): void {
  document.querySelectorAll<HTMLInputElement>('input[name="target_type"]').forEach((radio) => {
    radio.addEventListener('change', onTargetChange);
  });
  form.addEventListener('submit', onSubmit);
}
