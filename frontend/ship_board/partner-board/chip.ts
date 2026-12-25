/** 협력사 희망 판의 주문 단추와 날짜 칸을 읽는다. */

const DAYS = '일월화수목금토';

/** 끌거나 누른 주문 단추에 적힌 값. */
export interface Hope {
  id: string;
  name: string;
  /** 협력사가 바란 날. 없으면 빈 글이다. */
  hope: string;
  time: string;
  units: number;
  product: string;
  address: string;
  partner: string;
}

export const board = (): HTMLElement | null => document.querySelector('[data-prb]');

export const canSet = (): boolean => board()?.getAttribute('data-can-set') === '1';

export const cellOf = (day: string): Element | null => (day ? document.querySelector(`[data-prb-cell="${day}"]`) : null);

/** `연-월-일` 글을 이 기기의 그날 0시로 읽는다. */
const dateOf = (day: string): Date => new Date(`${day}T00:00:00`);

export const weekdayOf = (day: string): string => DAYS.charAt(dateOf(day).getDay());

/** `12-16 (수)` */
export function mdDow(day: string): string {
  return day ? `${day.slice(5)} (${weekdayOf(day)})` : '';
}

/** 쉬는 날인지 본다. 판에 없는 날은 토 · 일이면 쉬는 날로 친다. */
export function isOff(day: string): boolean {
  const cell = cellOf(day);
  return cell ? cell.classList.contains('is-off') : '일토'.includes(weekdayOf(day));
}

/** 받침에 맞춰 '로' 나 '으로' 를 붙인다. 끝의 괄호는 건너뛰고 본다. */
export function ro(text: string): string {
  const code = text.replace(/[)\s]+$/, '').slice(-1).charCodeAt(0) - 0xAC00;
  if (!(code >= 0 && code <= 11171)) return `${text}로`;
  const last = code % 28;
  // 받침이 없거나 ㄹ(8번째)이면 '로' 다.
  return `${text}${last === 0 || last === 8 ? '로' : '으로'}`;
}

export function chipData(chip: Element): Hope {
  const read = (name: string): string => chip.getAttribute(`data-${name}`) ?? '';
  return {
    id: read('prb-chip'),
    name: read('name'),
    hope: read('hope'),
    time: read('time'),
    units: parseFloat(read('units')) || 0,
    product: read('product'),
    address: read('address'),
    partner: read('partner') || board()?.getAttribute('data-partner') || '협력사',
  };
}
