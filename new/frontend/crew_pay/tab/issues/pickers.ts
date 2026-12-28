/** 고치기 칸에서 시공자와 분류를 고르고, 유상 AS 의 시공비를 드릴지 정한다. */

import { add, make } from '../dom';
import { request } from '../server';
import { toast } from '../toast';
import type { WorkerSetting } from '../types';
import { readWon, won } from '../words';
import { asLines } from './find';
import { cardButton, finish, fixRow, picker, saveOnce, snapshotOf, textBox, visitEntry } from './fix-kit';
import { categoriesFor, changeSettings, keptSettings } from './settings-cache';
import { hasUnits } from './types';
import type { Cell, Issue } from './types';

/** 서버도 여섯 명까지만 받는다. */
const WORKERS_MAX = 6;

function pickEntry(kind: 'WORKER' | 'CATEGORY', issue: Issue, picked: object): object {
  return {
    kind,
    work_date: issue.day,
    order_id: issue.order_id,
    item_ref: issue.item_ref,
    snapshot: snapshotOf(issue),
    ...picked,
    ...(issue.entry_id ? { replaces: issue.entry_id } : {}),
  };
}

function checkbox(className = ''): HTMLInputElement {
  const box = make('input', className);
  box.type = 'checkbox';
  return box;
}

/** 기사님마다 하나씩 놓은 체크 칸. */
class WorkerChecks {
  readonly group = make('div', 's-ipi-who');
  /** 여럿을 골랐을 때의 안내. */
  readonly split = make('p', 's-ipi-split');
  private readonly boxes: HTMLInputElement[];

  constructor(names: readonly string[]) {
    this.group.setAttribute('role', 'group');
    this.group.setAttribute('aria-label', '시공자 고르기');
    this.group.title = '시공자 고르기 · 여러 명을 고르면 똑같이 나눕니다';
    this.boxes = names.map((name) => this.addName(name));
    if (!names.length) add(this.group, make('span', 's-ipi-who-none', '설정에 기사님이 없습니다. 설정에서 먼저 넣어 주세요.'));
    this.split.hidden = true;
    this.group.addEventListener('change', () => this.tellSplit());
  }

  chosen(): string[] {
    return this.boxes.filter((box) => box.checked).map((box) => box.value);
  }

  private addName(name: string): HTMLInputElement {
    const box = checkbox('s-ipi-who-box');
    box.value = name;
    add(this.group, add(make('label', 's-ipi-who-name'), box, make('span', '', name)));
    return box;
  }

  private tellSplit(): void {
    const count = this.chosen().length;
    this.split.textContent = count > 1 ? `자수 · 시공비를 ${count}명이 똑같이 나눕니다` : '';
    this.split.hidden = count < 2;
  }
}

/** 시공자가 비어 있는 품목을 고른 사람의 몫으로 한다. */
export function pickWorker(cell: Cell): void {
  const { tab, issue, side } = cell;
  // 옛 설정에는 빈 줄이 섞여 있을 수 있다.
  const saved: readonly (WorkerSetting | null)[] = keptSettings(tab)?.workers ?? [];
  const names = saved.map((worker) => worker?.name ?? '').filter(Boolean);
  const checks = new WorkerChecks(names);
  const save = async (): Promise<void> => {
    const workers = checks.chosen();
    if (!workers.length) throw new Error('시공자를 한 명 이상 골라 주세요.');
    if (workers.length > WORKERS_MAX) throw new Error(`시공자는 ${WORKERS_MAX}명까지 고를 수 있습니다.`);
    await request('POST', tab.urls.entries, pickEntry('WORKER', issue, { workers }));
    finish(cell, `${workers.join(' · ')} 님으로 정했습니다 · 합계에 들어갑니다`);
  };
  const button = cardButton('시공자 정하기', 'main', () => void saveOnce(side, save));
  if (!hasUnits(issue) || !names.length) {
    button.disabled = true;
    button.title = names.length ? '자수를 알 수 없어 지금은 정할 수 없습니다.' : '설정에 기사님이 없습니다.';
  }
  add(side, fixRow(checks.group, button), checks.split);
}

/** 분류를 정한다. '다음부터 자동 처리'를 켜 두면 품목 이름의 첫 낱말로 설정에 규칙을 더하고, 끄면 이 한 건만 정한다. */
export function pickCategory(cell: Cell): void {
  const { tab, issue, side } = cell;
  const word = String(issue.item_name || '').trim().split(/\s+/)[0] ?? '';
  const box = picker('분류 고르기', '분류 고르기', categoriesFor(tab, issue.day).map((name) => ({ value: name, text: name })));
  const always = checkbox();
  always.checked = true;

  const addRule = async (category: string): Promise<void> => {
    if (!word) throw new Error('품목 이름이 비어 규칙을 만들 수 없습니다. "다음부터 자동 처리"를 끄고 이 한 건만 정해 주세요.');
    await changeSettings(tab, (settings) => { (settings.category_rules ??= []).push({ contains: word, category }); });
    finish(cell, `"${category}" 분류로 정했습니다 · 합계에 들어갑니다`);
  };
  const decideOne = async (category: string): Promise<void> => {
    if (!hasUnits(issue)) throw new Error('자수를 알 수 없어 이 한 건만 정할 수는 없습니다. "다음부터 자동 처리"를 켜 주세요.');
    await request('POST', tab.urls.entries, pickEntry('CATEGORY', issue, { category }));
    finish(cell, `이 한 건만 "${category}" 분류로 정했습니다 · 합계에 들어갑니다`);
  };
  const button = cardButton('분류 정하기', 'main', () => void saveOnce(side, async () => {
    if (!box.value) throw new Error('분류를 골라 주세요.');
    await (always.checked ? addRule(box.value) : decideOne(box.value));
  }));
  add(side, fixRow(box, button), add(make('label', 's-ipi-rule'), always, `다음부터 "${word}"는 이 분류로 자동 처리`));
}

/** 월급 받는 AS 기사님이 다녀온 유상 AS 에 시공비를 따로 드릴지 정한다. */
export function decideAsPay(cell: Cell): void {
  const { tab, issue, side } = cell;
  const line = asLines(tab, issue)[0];
  const box = textBox('드릴 시공비', '드릴 시공비(원)', 'numeric');
  const slot = line?.slot_worker || issue.worker || '';
  const save = (amount: number, text: string): void => void saveOnce(side, async () => {
    const visit = { day: issue.day, orderId: issue.order_id, worker: issue.worker, slot, entryId: issue.entry_id };
    await request('POST', tab.urls.entries, visitEntry(visit, { amount }));
    finish(cell, text);
  });
  const give = cardButton('시공비 드림', 'main', () => {
    const amount = readWon(box.value);
    if (!amount) toast(tab.root, '드릴 시공비를 0보다 큰 숫자로 적어 주세요.');
    else save(amount, `시공비 ${won(amount)}원을 드리기로 했습니다 · 합계에 들어갑니다`);
  });
  const close = cardButton('0원으로 닫기', 'plain', () => save(0, '시공비 없이 0원으로 닫았습니다'));
  if (line?.customer_amount) add(side, make('p', 's-ipi-how', `고객에게 받는 금액 ${won(line.customer_amount)}원`));
  add(side, fixRow(box, give, close));
}
