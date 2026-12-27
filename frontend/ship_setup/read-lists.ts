/** 화면에 적힌 목록을 읽어 저장할 꼴로 만든다. */
import { parseOffDates } from './off-days';

export interface Settings {
  construction_time: string[];
  drawing_managers: { name: string; english_name: string; phone: string }[];
  measurement_managers: { name: string; phone: string; sort_order: number }[];
  site_extra: string[];
  construction_workers?: { name: string; capacity: number | null; off_dates: string[]; phone: string }[];
  as_technicians?: string[];
  orderer_options?: string[];
  separate_installers?: { name: string; kind: string }[];
}

/** 차례를 적지 않은 실측담당자는 맨 뒤로 보낸다. */
const LAST = 999;

function listOf(key: string): HTMLElement | null {
  return document.getElementById(`list-${key}`);
}

function typed(row: Element, selector: string): string {
  return row.querySelector<HTMLInputElement>(selector)?.value.trim() ?? '';
}

function texts(key: string): string[] {
  const inputs = listOf(key)?.querySelectorAll<HTMLInputElement>('input.setting-input') ?? [];
  return Array.from(inputs, (input) => input.value.trim()).filter(Boolean);
}

function textsOnce(key: string): string[] {
  return [...new Set(texts(key))];
}

/** 이름을 적은 줄만 읽는다. 이름이 빈 줄은 저장하지 않는다. */
function people<T>(key: string, nameSelector: string, read: (row: Element, name: string) => T): T[] {
  return Array.from(listOf(key)?.querySelectorAll('li') ?? []).flatMap((row) => {
    const name = typed(row, nameSelector);
    return name ? [read(row, name)] : [];
  });
}

function drawingManagers(): Settings['drawing_managers'] {
  return people('drawing_manager', '.setting-dm-name', (row, name) => ({
    name,
    english_name: typed(row, '.setting-dm-en'),
    phone: typed(row, '.setting-dm-phone'),
  }));
}

function measurementManagers(): Settings['measurement_managers'] {
  return people('measurement_manager', '.setting-mm-name', (row, name) => ({
    name,
    phone: typed(row, '.setting-mm-phone'),
    sort_order: parseInt(typed(row, '.setting-mm-sort'), 10) || LAST,
  }));
}

/** 자수를 비우면 null 로 보낸다. 서버가 기본 자수를 넣는다. */
function capacityOf(row: Element): number | null {
  const capacity = parseInt(typed(row, '.setting-worker-capacity'), 10);
  return Number.isNaN(capacity) ? null : capacity;
}

function constructionWorkers(): Settings['construction_workers'] {
  return people('construction_workers', '.setting-worker-name', (row, name) => ({
    name,
    capacity: capacityOf(row),
    off_dates: parseOffDates(typed(row, '.setting-worker-off-dates')),
    phone: typed(row, '.setting-worker-phone'),
  }));
}

function separateInstallers(): Settings['separate_installers'] {
  return people('separate_installers', '.setting-sep-name', (row, name) => ({
    name,
    kind: row.querySelector<HTMLInputElement>('input[type="radio"]:checked')?.value ?? '',
  }));
}

/**
 * 저장할 목록을 모두 모은다.
 *
 * 화면에 없는 목록은 아예 보내지 않는다. 서버는 빈 목록을 받으면 모두 지우고, 목록이 오지 않으면 그대로 둔다.
 */
export function collectSettings(): Settings {
  const out: Settings = {
    construction_time: texts('construction_time'),
    drawing_managers: drawingManagers(),
    measurement_managers: measurementManagers(),
    site_extra: texts('site_extra'),
  };
  if (listOf('construction_workers')) out.construction_workers = constructionWorkers();
  if (listOf('as_technicians')) out.as_technicians = textsOnce('as_technicians');
  if (listOf('orderer_options')) out.orderer_options = textsOnce('orderer_options');
  if (listOf('separate_installers')) out.separate_installers = separateInstallers();
  return out;
}
