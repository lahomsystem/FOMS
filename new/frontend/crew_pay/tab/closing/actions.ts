/** 확인 끝 · 마감 · 마감 풀기 · 돈 드림 · 되돌리기를 서버에 보낸다. */

import type { Envelope } from '../../../shell/api';
import { askReason, openDialog } from '../dialog';
import { add, make } from '../dom';
import { askIfUnanswered } from '../inquiry-list';
import { reload } from '../load';
import { request } from '../server';
import type { RequestFailed } from '../server';
import { personOf, sayClosing } from '../state';
import type { Tab } from '../state';
import { saveStatements } from '../statement/save';
import { toast } from '../toast';
import type { Closing, MonthSummary, Person } from '../types';
import { monthLabel, netPay, won } from '../words';
import { ACT, CHECK, KEY } from './buttons';
import { closeDay, reopenDay } from './day-close';
import { downloadExcel } from './excel';
import { blockText } from './notices';
import { unpaidPeople } from './paid';

const hint = (text: string): HTMLElement => make('p', 's-ip-hint', text);

/** 거절 답에 함께 온 자료. */
function refusedData<T>(error: unknown): T | null | undefined {
  return ((error as RequestFailed).body as Envelope<T> | null | undefined)?.data;
}

/** 보는 사이 내용이 바뀌었으면 서버가 새 지문을 함께 준다. */
function hasChanged(error: unknown): boolean {
  return (error as RequestFailed).status === 409 && !!refusedData<{ fingerprint?: string }>(error)?.fingerprint;
}

async function saveCheck(tab: Tab, person: Person, box: HTMLInputElement, checked: boolean): Promise<void> {
  const { state, urls } = tab;
  box.disabled = true;
  try {
    await request('PUT', urls.checks, {
      month: state.month, worker_key: person.worker_key, checked, fingerprint: person.fingerprint || '',
    });
    sayClosing(tab, '');
  } catch (error) {
    const changed = hasChanged(error) ? `${person.worker} 님 내용이 바뀌었습니다. 다시 보고 확인해 주세요.` : '';
    sayClosing(tab, changed || (error as Error).message, true);
    if (changed) toast(tab.root, changed);
  }
  await reload(tab);
}

/** 확인 끝을 켜거나 끈다. 답하지 않은 문의가 있으면 켜기 전에 한 번 더 묻는다. */
async function toggleCheck(tab: Tab, box: HTMLInputElement): Promise<void> {
  const key = box.getAttribute(CHECK) ?? '';
  const { checked } = box;
  const person = personOf(tab, key);
  if (!person) return;
  // 묻는 동안 자료를 새로 받았을 수 있어 사람을 다시 찾는다.
  const saveLatest = async (): Promise<void> => {
    const latest = personOf(tab, key);
    if (latest) await saveCheck(tab, latest, box, checked);
  };
  if (checked && await askIfUnanswered(tab, person, box, saveLatest)) return;
  await saveCheck(tab, person, box, checked);
}

/** 마감이 막힌 까닭. 서버가 까닭을 나눠 주지 않았으면 빈 글이다. */
function blockedText(error: unknown, summary: MonthSummary | undefined): string {
  const closing = refusedData<{ closing?: Closing }>(error)?.closing;
  return (closing?.blocked ?? []).map((block) => blockText(block, closing, summary)).join(' ');
}

/** 묻지 않고 바로 마감한다. */
async function closeMonth(tab: Tab, button: HTMLButtonElement): Promise<void> {
  const { month, data } = tab.state;
  button.disabled = true;
  try {
    await request('POST', tab.urls.closings, { month });
    sayClosing(tab, '');
    toast(tab.root, `${monthLabel(month)}을 마감했습니다. 이 달 숫자가 굳고, 기사님 폰에도 '마감'으로 보입니다.`);
  } catch (error) {
    sayClosing(tab, blockedText(error, data?.summary) || (error as Error).message, true);
  }
  await reload(tab);
}

function askReopen(tab: Tab): void {
  const { month } = tab.state;
  askReason(tab, {
    title: `${monthLabel(month)} 마감 풀기`,
    okText: '마감 풀기',
    hint: '마감을 풀면 금액을 다시 고칠 수 있습니다. 고친 사람의 확인 끝은 다시 받아야 하고, 다 고친 뒤 다시 마감해 주세요.',
    run: async (reason) => {
      await request('POST', `${tab.urls.closings}/${encodeURIComponent(month)}/reopen`, { reason });
      sayClosing(tab, '');
      toast(tab.root, '마감을 풀었습니다. 고친 뒤 다시 마감해 주세요.');
    },
  });
}

async function sendPaid(tab: Tab, person: Person): Promise<void> {
  await request('POST', `${tab.urls.statements}/${person.statement_id}/paid`);
}

function askPaid(tab: Tab, person: Person): void {
  openDialog(tab, {
    title: `${person.worker} 님 돈 드림`,
    okText: '돈 드림으로 표시',
    context: [`실지급액 ${won(netPay(person))}원`],
    build: (body) => { add(body, hint('돈을 보낸 뒤에 눌러 주세요. 잘못 누르면 관리자만 되돌릴 수 있습니다.')); },
    onOk: async () => {
      await sendPaid(tab, person);
      sayClosing(tab, '');
      toast(tab.root, `${person.worker} 님을 돈 드림으로 표시했습니다.`);
    },
  });
}

/** 한 사람씩 차례로 보낸다. 일부만 되면 안 된 사람을 알리고, 모두 안 되면 창에 까닭을 남긴다. */
async function sendPaidAll(tab: Tab, people: readonly Person[]): Promise<void> {
  const failed: string[] = [];
  let lastError = new Error();
  for (const person of people) {
    try {
      await sendPaid(tab, person);
    } catch (error) {
      failed.push(person.worker);
      lastError = error as Error;
    }
  }
  if (failed.length === people.length) throw lastError;
  if (failed.length) {
    sayClosing(tab, `${failed.join(' · ')} 님은 표시하지 못했습니다. ${lastError.message}`, true);
    return;
  }
  sayClosing(tab, '');
  toast(tab.root, '돈 드림으로 표시했습니다. 이제 마감을 풀 수 없습니다.');
}

function askPaidAll(tab: Tab): void {
  const people = unpaidPeople(tab);
  if (!people.length) {
    toast(tab.root, '돈을 드리지 않은 기사님이 없습니다.');
    return;
  }
  const total = people.reduce((sum, person) => sum + (Number(netPay(person)) || 0), 0);
  openDialog(tab, {
    title: `${monthLabel(tab.state.month)} 돈 드림 표시`,
    okText: `${people.length}명 모두 돈 드림으로 표시`,
    context: [`${people.length}명 · 실지급액 합계 ${won(total)}원`],
    build: (body) => {
      add(body, hint('아직 돈 드림 표시를 하지 않은 기사님 모두를 돈 드림으로 표시합니다. 돈을 다 보낸 뒤에 눌러 주세요.'),
        hint(people.map((person) => `${person.worker} ${won(netPay(person))}원`).join(' · ')),
        hint('돈을 드린 기사님이 한 명이라도 있으면 마감을 풀 수 없습니다. 잘못 누르면 관리자만 되돌릴 수 있습니다.'));
    },
    onOk: () => sendPaidAll(tab, people),
  });
}

function askPaidUndo(tab: Tab, person: Person): void {
  askReason(tab, {
    title: `${person.worker} 님 돈 드림 되돌리기`,
    okText: '되돌리기',
    hint: '돈 드림 표시를 지웁니다. 실제로 보낸 돈은 따로 확인해 주세요.',
    run: async (reason) => {
      await request('POST', `${tab.urls.statements}/${person.statement_id}/paid/undo`, { reason });
      sayClosing(tab, '');
      toast(tab.root, `${person.worker} 님 돈 드림 표시를 지웠습니다.`);
    },
  });
}

type Act = (tab: Tab, button: HTMLButtonElement) => void;

/** 단추가 가리키는 기사님에게 하는 일. 그사이 표에서 사라졌으면 아무 일도 하지 않는다. */
const forPerson = (run: (tab: Tab, person: Person) => void): Act => (tab, button) => {
  const person = personOf(tab, button.getAttribute(KEY) ?? '');
  if (person) run(tab, person);
};

const ACTS: Readonly<Record<string, Act>> = {
  close: (tab, button) => { void closeMonth(tab, button); },
  reopen: askReopen,
  'close-day': (tab, button) => { void closeDay(tab, button); },
  'reopen-day': (tab, button) => { void reopenDay(tab, button); },
  'paid-all': askPaidAll,
  paid: forPerson(askPaid),
  'paid-undo': forPerson(askPaidUndo),
  statements: (tab, button) => { void saveStatements(tab, button); },
  excel: (tab, button) => { void downloadExcel(tab, button.getAttribute('data-settlement-ip-for') ?? '', button); },
};

function runAct(tab: Tab, button: HTMLButtonElement): void {
  ACTS[button.getAttribute(ACT) ?? '']?.(tab, button);
}

/** 표 · 마감 띠 · 내역 창의 상자와 단추는 다시 그려지므로 탭 전체에서 듣는다. */
export function listenToClosing(tab: Tab): void {
  tab.root.addEventListener('change', (event) => {
    const box = (event.target as Element).closest<HTMLInputElement>(`[${CHECK}]`);
    if (box) void toggleCheck(tab, box);
  });
  tab.root.addEventListener('click', (event) => {
    const button = (event.target as Element).closest<HTMLButtonElement>(`[${ACT}]`);
    if (button && !button.disabled) runAct(tab, button);
  });
}
