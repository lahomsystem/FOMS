/** 스크립트가 그린 글 한 조각을 영어로 바꾼다. 서버의 lang.tr_text 와 답이 같아야 한다. */

import type { Values } from '../lib/words';
import { hasKorean, load, table, translate } from './lang-table';

/** 사람이 적은 글이 들어가는 자리. 이름이 '취소' 여도 바꾸지 않는다. */
const HUMAN = ['name', 'who', 'names', 'item', 'reason', 'at', 'no'];
/** 이름을 모를 때 이름 대신 넣는 글. */
const PLACEHOLDER = ['다른 사람', '그 사람', '기록 없음'];

/** 이름 줄 끝의 '외 2명' 을 '+2' 로 바꾼다. */
export const shortenRest = (names: string): string => names.replace(/ 외[ \u00a0](\d+)명?$/, ' +$1');

/** `재단(홍길동) 2장` 꼴의 공정 하나. */
function partItem(item: string): string {
  const match = /^(재단|엣지|조립|검수)(?:\(([^()]*)\))?(?: (\d+)장)?$/.exec(item);
  if (!match) return item;
  const [, part = '', who, count] = match;
  return translate(part) + (who ? ` (${find(who, false) ?? who})` : '') + (count ? ` ${count}` : '');
}

function slotValue(slot: string, value: string): string | number {
  if (slot === 'n' && /^\d+$/.test(value)) return Number(value);
  if (slot === 'day') return find(value, false) ?? value;
  if (slot === 'parts') return value.split(' · ').map(partItem).join(' · ');
  const short = shortenRest(value);
  if (HUMAN.includes(slot)) return PLACEHOLDER.includes(short) ? translate(short) : short;
  const buttons = short.replace(/\[([^\[\]]+)\]/g, (_whole, name: string) => `[${find(name, false) ?? name}]`);
  return find(buttons, true) ?? buttons;
}

function byPattern(core: string): string | null {
  for (const { key, shape, slots, needle } of table.patterns) {
    const match = core.includes(needle) ? shape.exec(core) : null;
    if (!match) continue;
    const values: Values = {};
    slots.forEach((slot, index) => { values[slot] = slotValue(slot, match[index + 1] ?? ''); });
    return translate(key, values);
  }
  return null;
}

/** 문장마다, 그래도 없으면 가운뎃점 조각마다 찾는다. 표에 없는 조각은 그대로 둔다. */
function byPieces(core: string): string | null {
  const sentences = core.replace(/([.?!])\s+/g, '$1\n').split('\n');
  for (const [pieces, glue] of [[sentences, ' '], [core.split(' · '), ' · ']] as const) {
    if (pieces.length < 2) continue;
    const found = pieces.map((piece) => find(piece, glue === ' '));
    if (found.some((piece) => piece !== null)) return found.map((piece, index) => piece ?? pieces[index]).join(glue);
  }
  return null;
}

function find(core: string, split: boolean): string | null {
  if (table.words?.has(core)) return translate(core);
  return byPattern(core) ?? (split ? byPieces(core) : null);
}

/** 앞뒤 빈칸은 그대로 두고 글만 바꾼다. 표에 없으면 받은 글 그대로다. */
export function translateText(text: string): string {
  const { words, found } = load();
  const trimmed = String(text || '').trim();
  const core = trimmed.replace(/\u00a0/g, ' ');
  if (!words || !hasKorean(core)) return text;
  if (!found.has(core)) found.set(core, find(core, true));
  const english = found.get(core) ?? null;
  return english === null ? text : String(text).replace(trimmed, english);
}
