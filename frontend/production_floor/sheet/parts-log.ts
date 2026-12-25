/** 작업 시트의 [바뀐 기록 보기]. 공정과 도면마다 한 줄로 묶는다. PC 도면 목록 창도 같은 글로 그린다. */

import { reasonText } from '../../shell/api';
import { el, safeJsonParse } from '../lib/dom';
import type { LogItem } from '../lib/sheet-links';
import { raw, T } from '../lib/words';
import { OFFLINE } from '../lib/write';
import { isEnglish, koreanTime, logLine } from './parts-log-line';
import { PART_NAMES, PART_ORDER } from './parts-steps';

const FAILED = '기록을 못 불러왔어요. 다시 눌러 주세요.';

interface LogAnswer {
  success?: boolean;
  error?: string;
  data?: { items?: LogItem[] } | null;
}

interface Group {
  part: string;
  drawing: string;
  items: LogItem[];
}

function groupsOf(items: LogItem[], keys: string[]): Group[] {
  const groups = new Map<string, Group>();
  for (const item of items) {
    const part = item.part || '';
    const drawing = item.drawing_key || '';
    const group = groups.get(`${part}|${drawing}`) ?? { part, drawing, items: [] };
    group.items.push(item);
    groups.set(`${part}|${drawing}`, group);
  }
  return Array.from(groups.values()).sort((a, b) => (
    PART_ORDER.indexOf(a.part) - PART_ORDER.indexOf(b.part) || keys.indexOf(a.drawing) - keys.indexOf(b.drawing)));
}

function placeText(drawing: string, keys: string[], gone: string[]): string {
  if (!drawing) return isEnglish() ? T('공정 칸') : '칸';
  if (drawing === '@order') return T('도면 없음');
  const index = keys.indexOf(drawing);
  if (index >= 0) return T('도면 {no}/{n}', { no: index + 1, n: keys.length });
  return T(gone.includes(drawing) ? '취소된 도면' : '옛 도면');
}

function groupRow({ part, drawing, items }: Group, keys: string[], gone: string[]): HTMLLIElement {
  let before: Date | null = null;
  const lines = items.map((item) => {
    const text = logLine(item, before);
    before = koreanTime(item.at) ?? before;
    return text;
  });
  const row = el('li');
  const head = [T(PART_NAMES[part] ?? part), placeText(drawing, keys, gone)].join(isEnglish() ? ' · ' : ' ');
  row.append(el('b', null, head), `: ${lines.join(' → ')}`);
  return raw(row);
}

export function renderLog(list: Element, items: LogItem[], keys: string[], gone: string[] = []): void {
  list.textContent = '';
  const groups = groupsOf(items, keys);
  for (const group of groups) list.appendChild(groupRow(group, keys, gone));
  if (!groups.length) list.appendChild(el('li', null, T('아직 기록이 없어요.')));
}

async function loadLog(list: Element, orderId: string): Promise<void> {
  const note = el('li', null, T('불러오는 중…'));
  list.textContent = '';
  list.appendChild(note);
  const drawings = safeJsonParse<{ keys?: string[]; cancel_keys?: string[] }>(list.getAttribute('data-foms-sheet-log-keys'), {});
  try {
    const response = await fetch(`/api/production/part-history?order_id=${encodeURIComponent(orderId)}`, {
      credentials: 'same-origin', headers: { Accept: 'application/json' },
    });
    const body = await response.json().catch(() => null) as LogAnswer | null;
    if (body?.success !== true) {
      note.textContent = reasonText(body?.error) || T(FAILED);
      return;
    }
    list.setAttribute('data-loaded', '1');
    renderLog(list, body.data?.items ?? [], drawings.keys ?? [], drawings.cancel_keys ?? []);
  } catch {
    note.textContent = T(OFFLINE);
  }
}

/** 처음 펼칠 때 한 번만 받아 온다. */
export function toggleLog(page: Element, button: Element): void {
  const list = page.querySelector<HTMLElement>('[data-foms-sheet-log]');
  if (!list) return;
  list.hidden = !list.hidden;
  button.setAttribute('aria-expanded', String(!list.hidden));
  if (!list.hidden && list.getAttribute('data-loaded') !== '1') void loadLog(list, page.getAttribute('data-order-id') ?? '');
}
