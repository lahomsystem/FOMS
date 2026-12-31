/** 설정의 기사님별 지급 방식: 로그인 계정, 세금 처리, 지역 운임표. */

import type { BranchSetting } from '../branch/types';
import { add, chip, make } from '../dom';
import type { CrewAccount, Settings, TaxType, WorkerSetting } from '../types';
import { TAX_LABELS, TAX_NOTES } from '../words';
import { accountPick, pickedAccount } from './account-pick';
import { collectBranches } from './branch/collect';
import { cell, settingBox, settingTable } from './kit';
import { collectRegions, regionRow } from './regions';

type PayChoice = Exclude<TaxType, 'UNSET'> | '';

const PAY_CHOICES: readonly PayChoice[] = ['WITHHOLD_3_3', 'VAT_10', 'NONE', ''];
const LEAD = '기사님 이름은 출고 설정에서 가져옵니다. 여기서는 로그인 계정, 지급 방식, 지역 운임표를 정합니다. '
  + '계정을 이은 기사님만 폰에서 내 시공비를 볼 수 있습니다. 출고 설정에 없는 이름은 확인 필요로 나옵니다.';

/** 라디오 묶음의 이름이 겹치지 않게 센다. */
let groupCount = 0;

function payNote(choice: string): string {
  const note = TAX_NOTES[choice as TaxType];
  if (note) return note;
  return choice === 'NONE' ? '세금을 떼지도 더하지도 않고 합계를 그대로 지급합니다.' : '지급 방식을 고르면 계산 방법이 여기 나옵니다.';
}

function payRadios(chosen: string): HTMLSpanElement {
  groupCount += 1;
  const radios = PAY_CHOICES.map((choice) => {
    const radio = make('input');
    radio.type = 'radio';
    radio.value = choice;
    radio.name = `foms-settle-ip-pay-${groupCount}`;
    radio.checked = choice === chosen;
    return add(make('label'), radio, choice ? TAX_LABELS[choice] : '정하지 않음');
  });
  return add(make('span', 's-ip-set-radios'), ...radios);
}

function workerRow(worker: WorkerSetting, saved: boolean, account: HTMLElement): HTMLTableRowElement {
  const chosen = worker.tax_type || '';
  const row = make('tr');
  row.setAttribute('data-ip-worker', worker.name);
  if (saved) row.setAttribute('data-ip-known', '1');
  const linked = worker.user_id == null ? null : chip('계정 연결됨', 'ok');
  const note = cell('s-ip-set-note', payNote(chosen));
  note.setAttribute('data-ip-pay-note', '1');
  return add(row, cell('nm', make('b', '', worker.name), linked, account), cell('', payRadios(chosen)), note);
}

/** 저장한 기사님이 먼저이고, 출고 설정에만 있는 이름이 뒤에 온다. */
export function workersBox(saved: readonly WorkerSetting[], names: readonly string[], accounts: readonly CrewAccount[]): HTMLElement {
  const { table, body } = settingTable(['기사님 · 로그인 계정', '지급 방식', '계산'], 'data-ip-workers');
  const used = new Set(saved.flatMap((worker) => worker.user_id ?? []));
  const savedNames = new Set(saved.map((worker) => worker.name));
  const put = (worker: WorkerSetting, isSaved: boolean): void => {
    add(body, workerRow(worker, isSaved, accountPick(worker, accounts, used)), regionRow(worker));
  };
  for (const worker of saved) put(worker, true);
  for (const name of names) if (!savedNames.has(name)) put({ name }, false);
  if (!body.children.length) {
    const note = cell('s-ip-set-muted', '기사님 이름이 아직 없습니다. 출고 설정에서 기사님을 넣어 주세요.');
    note.colSpan = 3;
    add(body, add(make('tr'), note));
  }
  return add(settingBox('기사님별 지급 방식', LEAD, 's-ip-set-box--wide'), table);
}

/** 지급 방식을 바꾸면 계산 설명도 바꾼다. */
export function showPayNote(changed: Element): void {
  const radio = changed.closest<HTMLInputElement>('[data-ip-workers] input[type=radio]');
  const note = radio?.closest('tr')?.querySelector('[data-ip-pay-note]');
  if (radio && note) note.textContent = payNote(radio.value);
}

/** 화면의 지급 방식 줄에서 읽는 칸. 지사 설정은 지사 상자에서 읽는다. */
type RowValues = Required<Omit<WorkerSetting, 'branch'>>;

function workerOf(row: Element, aliases: string[]): RowValues {
  const choice = row.querySelector<HTMLInputElement>('input[type=radio]:checked')?.value;
  return {
    name: row.getAttribute('data-ip-worker') ?? '',
    aliases,
    tax_type: choice ? choice as TaxType : null,
    user_id: pickedAccount(row),
    freight_regions: collectRegions(row),
  };
}

function isBlank({ aliases, tax_type, user_id, freight_regions }: RowValues): boolean {
  return !tax_type && user_id === null && !aliases.length && !freight_regions.length;
}

/** 지사 상자가 없으면 저장돼 있던 지사 설정을 그대로 다시 보내 잃지 않는다. */
function branchesOf(form: ParentNode, saved: readonly WorkerSetting[]): Map<string, BranchSetting> {
  return collectBranches(form) ?? new Map(saved.flatMap(({ name, branch }) => branch ? [[name, branch] as const] : []));
}

/** 옛 이름은 화면에 칸이 없어 저장된 그대로 다시 보낸다. 손대지 않은 새 이름은 보내지 않는다. */
export function collectWorkers(form: ParentNode, { workers: saved = [] }: Settings): WorkerSetting[] {
  const aliases = new Map(saved.map((worker) => [worker.name, worker.aliases ?? []]));
  const branches = branchesOf(form, saved);
  const rows = [...form.querySelectorAll('[data-ip-worker]')];
  return rows.flatMap((row) => {
    const worker = workerOf(row, [...aliases.get(row.getAttribute('data-ip-worker') ?? '') ?? []]);
    const branch = branches.get(worker.name);
    if (branch) return [{ ...worker, branch }];
    return !row.hasAttribute('data-ip-known') && isBlank(worker) ? [] : [worker];
  });
}
