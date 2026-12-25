/** 변경 로그 화면. 내가 고친 내역을 받아 카드로 늘어놓는다. */
import { html } from '../../shell/html';
import { need } from '../need';
import { cardOf, elementOf } from './card';
import type { ChangeEvent } from './card';
import { openRevert, revert } from './revert';

const MY_CHANGES = '/api/me/change-events?limit=200';

interface Answer {
  success?: boolean;
  message?: string;
  total: number;
  events: ChangeEvent[];
}

type Tone = { kind: 'danger' | 'info'; icon: string };

const FAILED: Tone = { kind: 'danger', icon: 'fa-exclamation-circle' };
const TOLD: Tone = { kind: 'info', icon: 'fa-info-circle' };

export function startChanges(list: HTMLElement): void {
  let picked: ChangeEvent | null = null;
  const pick = (event: ChangeEvent): void => {
    picked = event;
    openRevert(event);
  };
  const load = (): void => { void showChanges(list, pick); };

  need(document, '#btn-refresh-events').addEventListener('click', load);
  need(document, '#btn-confirm-revert').addEventListener('click', () => {
    if (picked) void revert(picked, load);
  });
  load();
}

async function showChanges(list: HTMLElement, onRevert: (event: ChangeEvent) => void): Promise<void> {
  const loading = need(document, '#loading');
  loading.hidden = false;
  list.textContent = '';
  try {
    const answer = await (await fetch(MY_CHANGES)).json() as Answer;
    loading.hidden = true;
    addChanges(list, answer, onRevert);
  } catch (error) {
    loading.hidden = true;
    addNote(list, FAILED, `네트워크 오류: ${(error as Error).message || ''}`);
    console.error('로그 로딩 오류:', error);
  }
}

function addChanges(list: HTMLElement, answer: Answer, onRevert: (event: ChangeEvent) => void): void {
  if (!answer.success) {
    addNote(list, FAILED, `로그를 불러오는데 실패했습니다: ${answer.message || ''}`);
    return;
  }
  if (answer.events.length === 0) {
    addNote(list, TOLD, '아직 변경 이력이 없습니다.');
    return;
  }
  list.append(elementOf(html`<div class="mb-3"><strong>총 ${answer.total}건의 변경 이력</strong></div>`));
  for (const event of answer.events) list.append(cardOf(event, onRevert));
}

function addNote(list: HTMLElement, { kind, icon }: Tone, text: string): void {
  list.append(elementOf(html`<div class="alert alert-${kind}"><i class="fas ${icon}"></i> ${text}</div>`));
}
