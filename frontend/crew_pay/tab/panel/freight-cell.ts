/** 하루의 첫 줄에 붙는 운임 칸. */

import { add, make } from '../dom';
import { keptFreight } from '../entries/mate-notes';
import { dayFixButton } from '../entries/override';
import { keptSettings, settingsOf } from '../issues/settings-cache';
import type { Tab } from '../state';
import type { Day, Person, PriceVersion } from '../types';
import { moneyChip, moneyText, overriddenBox } from './money-cells';
import { smallText } from './small-table';

/** 단가표에 운임 없는 거리가 적혀 있지 않을 때 쓰는 값. */
const FREE_KM = 80;
/** 운임 없는 거리를 알려고 설정을 이미 청한 탭. 실패해도 다시 청하지 않는다. */
const asked = new WeakSet<Tab>();

/** 그날 간 현장이 모두 같은 시 · 군이면 그 이름. 주소를 모르는 현장이 있으면 없다. */
function onlyPlace({ lines = [], as_lines: visits = [], remake_lines: remakes = [], sites = [] }: Day): string | undefined {
  const rows = [...lines, ...visits, ...remakes];
  const places = sites.map((site) => {
    const orderId = site && typeof site === 'object' ? site.order_id : site;
    const words = rows.find((row) => row.order_id === orderId && row.address)?.address?.trim().split(/\s+/);
    return words?.[1] ?? words?.[0];
  });
  return new Set(places).size === 1 ? places[0] : undefined;
}

/** 첫 단가표보다 이른 시작일의 단가표는 고르지 않는다. */
function priceOn(day: string, versions: readonly PriceVersion[]): PriceVersion | undefined {
  let found = versions[0];
  for (const version of versions) {
    const start = (version.effective_date || '').slice(0, 10);
    if (found && start && start <= day && start >= found.effective_date) found = version;
  }
  return found;
}

/** 운임이 없는 거리. 설정을 아직 받지 않았으면 0 이다. */
function freeKm(tab: Tab, day: string): number {
  const settings = keptSettings(tab);
  if (!settings) return 0;
  return priceOn(day, settings.price_versions ?? [])?.freight?.free_km ?? FREE_KM;
}

/** 처음 한 번만 설정을 받아 와 창을 다시 그린다. */
function askSettingsOnce(tab: Tab): void {
  if (keptSettings(tab) || asked.has(tab)) return;
  asked.add(tab);
  settingsOf(tab).then(() => { if (tab.state.panelKey) tab.parts.detail.draw(); }, () => {});
}

function distanceNote(tab: Tab, day: Day): HTMLSpanElement {
  askSettingsOnce(tab);
  if (day.freight_region) return smallText(`지역표 · ${day.freight_region}`);
  const place = onlyPlace(day);
  const free = freeKm(tab, day.day);
  const isFree = free && Number(day.freight) === 0 && !day.freight_overridden && !day.freight_held;
  return smallText(`${day.far_km}km${place === undefined ? '' : ` · ${place}`}${isFree ? ` · ${free}km 미만` : ''}`);
}

function freightMoney(tab: Tab, person: Person, day: Day): HTMLElement {
  const fixButton = () => dayFixButton(tab, person, day, 'FREIGHT');
  const { freight, freight_held: held } = day;
  if (!held) return moneyText(tab, day.day, freight, '운임 직접 고치기', fixButton);
  return moneyChip(tab, day.day, '운임 보류', `${typeof held === 'string' ? `${held} ` : ''}눌러서 운임을 직접 넣습니다.`, fixButton);
}

export function freightCell(tab: Tab, person: Person, day: Day): HTMLTableCellElement {
  const { far_km: far, freight_auto: auto, freight_entry_id: entryId, freight_overridden: isFixed, freight_override_record: record } = day;
  const undoNote = keptFreight(day.freight_with);
  const hasNote = (far !== null && far !== undefined) || !!day.freight_region;
  return add(make('td', 's-ipp-num'),
    freightMoney(tab, person, day),
    hasNote && distanceNote(tab, day),
    !!isFixed && overriddenBox(tab, person, day.day, { auto, entryId, what: '하루 운임', record, verb: '운임 고침', undoNote }));
}
