/** 확인 필요 카드의 오른쪽 칸. 종류마다 그 자리에서 고치는 단추를 둔다. */

import { askReason } from '../dialog';
import { add, make, slot } from '../dom';
import { dayFixButton, lineFixButton } from '../entries/override';
import { request } from '../server';
import { shortDay } from '../words';
import { dismissButton, fillUnits, fixVisit } from './amounts';
import { fixDistance } from './distance';
import { findDay, findLine } from './find';
import { cardButton, fixRow, picker, saveOnce } from './fix-kit';
import { decideAsPay, pickCategory, pickWorker } from './pickers';
import { changeSettings, keptSettings } from './settings-cache';
import type { Cell } from './types';

/** 설정에 없는 이름을 설정에 있는 기사님의 옛 이름으로 적어 둔다. */
function renameWorker({ tab, issue, side, done }: Cell): void {
  const names = (keptSettings(tab)?.workers ?? []).map(({ name }) => ({ value: name, text: name }));
  const box = picker('설정에 있는 이름 고르기', '누구로 바꿀까요', names);
  const save = async (): Promise<void> => {
    if (!box.value) throw new Error('누구로 바꿀지 골라 주세요.');
    await changeSettings(tab, (settings) => {
      const worker = settings.workers?.find((one) => one.name === box.value);
      if (!worker) throw new Error('설정에서 그 기사님을 찾지 못했습니다. 화면을 새로 고친 뒤 다시 해 주세요.');
      const old = issue.worker ?? '';
      worker.aliases ||= [];
      if (!worker.aliases.includes(old)) worker.aliases.push(old);
    });
    done(`${box.value} 님 이름으로 바꿨습니다 · 합계에 들어갑니다`);
  };
  add(side, fixRow(box, cardButton('이름 바꾸기', 'main', () => void saveOnce(side, save))));
}

/** 품목이 바뀌어 맞지 않게 된 고침을 지운다. */
function clearOverride({ tab, issue, side, done }: Cell): void {
  if (!issue.entry_id) return;
  add(side, fixRow(cardButton('고친 것 지우기', 'plain', () => askReason(tab, {
    title: '짝 잃은 고침 지우기',
    context: [`${shortDay(issue.day)} · ${issue.item_name || ''}`],
    okText: '지우기',
    hint: '품목이 바뀌어 맞지 않는 고침입니다. 지워도 기록은 남습니다.',
    run: async (reason) => {
      await request('POST', `${tab.urls.entries}/${issue.entry_id}/void`, { reason });
      done('고친 것을 지웠습니다', { reloads: true });
    },
  }))));
}

/** 지급 방식은 설정에서 정한다. 설정을 못 여는 사람에게는 단추가 없다. */
function chooseTaxType({ tab, side }: Cell): void {
  const settings = tab.root.querySelector<HTMLElement>(slot('settings-open'));
  if (!settings) return;
  add(side, fixRow(cardButton('지급 방식 정하기', 'plain', () => {
    tab.parts.issues.hide();
    settings.click();
  })));
}

function fixLine({ tab, issue, side }: Cell): void {
  const found = findLine(tab, issue);
  if (found) add(side, fixRow(lineFixButton(tab, found.person, found.day.day, found.line)));
}

function fixDay(target: 'FREIGHT' | 'FILL') {
  return ({ tab, issue, side }: Cell): void => {
    const found = findDay(tab, issue);
    if (found) add(side, fixRow(dayFixButton(tab, found.person, found.day, target)));
  };
}

/** 거점 주소는 설정의 그 지사 카드에서 넣는다. */
function enterOrigin({ tab, issue, side }: Cell): void {
  add(side, fixRow(cardButton('거점 주소 넣기', 'main', () => {
    tab.parts.issues.hide();
    tab.parts.settings.open(issue.worker ?? '');
  })));
}

/** 거리는 그 지사의 내역에서 집마다 고친다. */
function fixInBranchPanel({ tab, issue, side }: Cell): void {
  add(side, fixRow(cardButton('내역에서 고치기', 'main', () => {
    const person = (tab.state.data?.people ?? []).find((one) => one.worker === issue.worker);
    if (!person) return;
    tab.parts.issues.hide();
    tab.parts.detail.open(person.worker_key);
  })));
}

const FIXES: Readonly<Record<string, (cell: Cell) => void>> = {
  NO_CATEGORY: pickCategory,
  NO_DISTANCE: fixDistance,
  NO_BRANCH_ORIGIN: enterOrigin,
  NO_BRANCH_DISTANCE: fixInBranchPanel,
  BRANCH_MOVED: fixInBranchPanel,
  NO_WORKER: (cell) => {
    pickWorker(cell);
    add(cell.side, fixRow(dismissButton(cell)));
  },
  WORKERS_CHANGED: (cell) => { if (!cell.issue.worker) pickWorker(cell); },
  AS_PAY_DECIDE: decideAsPay,
  UNKNOWN_NAME: renameWorker,
  AS_CHECK: fixVisit,
  ZERO_UNITS: fillUnits,
  ORPHAN_OVERRIDE: clearOverride,
  NO_TAX_TYPE: chooseTaxType,
  NO_RATE: fixLine,
  NOT_INSTALL: fixLine,
  FILL_HELD: fixDay('FILL'),
  FREIGHT_HELD: fixDay('FREIGHT'),
  // 주소가 없어 지역을 모르는 날도 그날 운임을 직접 넣어 푼다.
  NO_REGION: fixDay('FREIGHT'),
};

/** 칸을 채운다. 여기서 못 고치면 어떻게 푸는지 적는다. 카드에 이미 적힌 글(`why`)은 되풀이하지 않는다. */
export function fillFixCell(cell: Cell, why: string): void {
  const { kind, side } = cell;
  FIXES[kind.code]?.(cell);
  if (!side.querySelector('button') && kind.how && kind.how !== why) add(side, make('p', 's-ipi-how', kind.how));
}
