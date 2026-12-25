/** 기사님마다 따로 정하는 지역 운임표. 현장 주소에 지역 이름이 들어 있으면 거리 대신 이 운임을 쓴다. */

import { add, make } from '../dom';
import { numberInput, textInput } from '../fields';
import type { RegionFreight, WorkerSetting } from '../types';
import { actions, button, cell, marked, markedRow, moneyOf, settingTable, valueOf } from './kit';

const LEAD = "현장 주소에 이 지역 이름이 들어 있으면 거리 대신 이 운임을 씁니다. 표에 없는 곳은 '확인 필요'에서 직접 넣습니다.";

function regionLine({ region, amount }: Partial<RegionFreight>, worker: string): HTMLTableRowElement {
  return add(
    markedRow('data-ip-region-line'),
    cell('', marked(textInput(region, '지역 이름 (예: 대구)'), 'data-ip-region', `${worker} 지역 이름`)),
    cell('num', marked(numberInput(amount, '원'), 'data-ip-region-amount', `${worker} 지역 운임`)),
    cell('', button('줄 빼기', 'data-ip-region-del', { tone: 'sm', edits: true })),
  );
}

function regionTable(regions: readonly RegionFreight[], worker: string): HTMLDetailsElement {
  const { table, body } = settingTable(['지역 이름', '#운임(원)', ''], 'data-ip-region-body');
  add(body, ...regions.map((region) => regionLine(region, worker)));
  const box = make('details', 's-ip-region');
  box.open = regions.length > 0;
  box.addEventListener('click', (event) => {
    const target = event.target as Element;
    if (target.closest('[data-ip-region-add]')) {
      const row = regionLine({}, worker);
      body.appendChild(row);
      row.querySelector<HTMLInputElement>('[data-ip-region]')?.focus();
    } else if (target.closest('[data-ip-region-del]')) {
      target.closest('tr')?.remove();
    }
  });
  return add(
    box,
    make('summary', '', `지역 운임표${regions.length ? ` · ${regions.length}곳` : ''}`),
    make('p', 's-ip-set-muted', LEAD),
    table,
    actions(button('지역 더하기', 'data-ip-region-add', { tone: 'sm', edits: true })),
  );
}

/** 기사님 줄 바로 아래에 끼우는 줄. */
export function regionRow({ name, freight_regions: regions }: WorkerSetting): HTMLTableRowElement {
  const row = make('tr', 's-ip-region-tr');
  row.setAttribute('data-ip-region-row', '1');
  const box = cell('', regionTable(regions ?? [], name));
  box.colSpan = 3;
  return add(row, box);
}

/** 빈 줄은 버린다. 한쪽만 채운 줄이 있으면 저장을 멈춘다. */
function regionOf(line: Element, worker: string): RegionFreight | null {
  const region = valueOf(line, 'data-ip-region');
  const text = valueOf(line, 'data-ip-region-amount');
  if (!region && !text) return null;
  if (!region) throw new Error(`'${worker}' 기사님 지역 운임표에 지역 이름을 적어 주세요.`);
  const amount = moneyOf(text, `'${worker}' 기사님 '${region}' 운임`);
  if (amount === null) throw new Error(`'${worker}' 기사님 '${region}' 운임 금액을 적어 주세요.`);
  return { region, amount };
}

/** 기사님 줄 아래의 지역 운임표를 모은다. 표가 없으면 빈 목록이다. */
export function collectRegions(workerRow: Element): RegionFreight[] {
  const row = workerRow.nextElementSibling;
  if (!row?.hasAttribute('data-ip-region-row')) return [];
  const worker = workerRow.getAttribute('data-ip-worker') ?? '';
  return Array.from(row.querySelectorAll('[data-ip-region-line]'), (line) => regionOf(line, worker))
    .filter((region) => region !== null);
}
