/** 화면에 심어 둔 영어 표를 읽고, 자리가 있는 열쇠를 견줄 꼴로 만든다. 서버의 lang.py 와 규칙이 같다. */

import type { Values } from '../lib/words';

/** 값이 [하나일 때, 여럿일 때]면 자리 n 으로 고른다. */
type English = string | string[];

interface Pattern {
  key: string;
  /** 글 전체와 견주는 꼴. 자리마다 묶음이 하나다. */
  shape: RegExp;
  slots: string[];
  /** 열쇠에서 가장 긴 고정 글. 이 글이 없으면 꼴을 견줄 것도 없다. */
  needle: string;
}

interface Table {
  source: string | null;
  /** 한글 화면에는 표가 없어 null 이다. */
  words: Map<string, English> | null;
  patterns: Pattern[];
  /** 이미 찾아본 글. */
  found: Map<string, string | null>;
}

const SLOT = /\{\w+\}/g;
// 영어 카드에서 읽은 공정 이름도 받는다.
const PART = '(?:재단|엣지|조립|검수|Cutting|Edging|Assembly|Inspection|Cut|Edge|Asm|Insp)';
const PART_ITEM = `${PART}(?:\\([^()]*\\))?(?: \\d+장)?`;
/** 받는 글이 정해진 자리. */
const SHAPES: Record<string, string> = {
  part: '재단|엣지|조립|검수', n: '\\d+', x: '\\d+', md: '\\d{1,2}/\\d{1,2}', wd: '[월화수목금토일]', f: '[12]',
  parts: `${PART_ITEM}(?: · ${PART_ITEM})*`, day: '(?:\\S+ )?\\d{1,2}/\\d{1,2} \\([^()]+\\)', since: '\\S+부터', nums: '\\d+(?: · \\d+)*', hm: '\\d{1,2}:\\d{2}',
};
/** 아무 글이나 받는 자리. 문장 끝은 넘지 않는다. */
const ANY = '(?:(?![.?!]\\s).)+?';

export const hasKorean = (text: string): boolean => /[가-힣]/.test(text);
export const wordsBody = (): HTMLElement | null => document.querySelector<HTMLElement>('[data-foms-prod-words]');

export let table: Table = { source: null, words: null, patterns: [], found: new Map() };

const fixedText = (key: string): string => key.replace(SLOT, '');
const slotsIn = (key: string): string[] => (key.match(SLOT) ?? []).map((slot) => slot.slice(1, -1));
const openSlots = (key: string): number => slotsIn(key).filter((slot) => !SHAPES[slot]).length;

/** 아무 글 자리만 있는 열쇠는 어느 글에나 맞으므로 뺀다. */
const canMatch = (key: string): boolean => slotsIn(key).length > 0 && (hasKorean(fixedText(key)) || openSlots(key) < slotsIn(key).length);

/** 고정 글이 긴 것을 먼저, 같으면 받는 글이 정해진 것을 먼저 견준다. */
const closerFirst = (a: string, b: string): number => fixedText(b).length - fixedText(a).length || openSlots(a) - openSlots(b);

function patternOf(key: string): Pattern {
  const slots: string[] = [];
  const shape = key.replace(/[.*+?^$()|[\]\\]/g, '\\$&').replace(/\{(\w+)\}/g, (_whole, slot: string) => {
    // 같은 자리가 또 나오면 앞에서 받은 글과 같아야 한다.
    if (slots.includes(slot)) return `\\${slots.indexOf(slot) + 1}`;
    slots.push(slot);
    return `(${SHAPES[slot] ?? ANY})`;
  });
  const needle = key.split(SLOT).sort((a, b) => b.length - a.length)[0] ?? '';
  return { key, shape: new RegExp(`^${shape}$`), slots, needle };
}

function parse(source: string): Table['words'] {
  try {
    const words = JSON.parse(source || 'null') as Record<string, English> | null;
    return words ? new Map(Object.entries(words)) : null;
  } catch {
    return null;
  }
}

/** 지금 화면의 표. 셸이 화면을 갈아 끼우면 표도 바뀌므로 쓸 때마다 부른다. 글이 같으면 다시 풀지 않는다. */
export function load(): Table {
  const source = wordsBody()?.getAttribute('data-foms-prod-words') ?? '';
  if (source === table.source) return table;
  const words = parse(source);
  const keys = Array.from(words?.keys() ?? []).filter(canMatch).sort(closerFirst);
  table = { source, words, patterns: keys.map(patternOf), found: new Map() };
  return table;
}

export const isEnglish = (): boolean => load().words !== null;

/** 표에 있는 글을 바꾸고 자리를 채운다. 한글 화면이면 자리만 채운다. */
export function translate(text: string, values?: Values): string {
  const found = load().words?.get(text) ?? text;
  const picked = Array.isArray(found) ? found[values?.n === 1 ? 0 : 1] : found;
  return String(picked).replace(/\{(\w+)\}/g, (whole, slot: string) => (values?.[slot] != null ? String(values[slot]) : whole));
}
