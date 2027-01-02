/** 품목 줄을 단가와 자수로 고치는 칸. 여럿이 나눈 품목은 나누기 전 자수와 사람 수를 적는다. */

import { add, make } from '../dom';
import { field, fieldHelp, numberInput } from '../fields';
import type { DayLine } from '../line-types';
import { readDecimal, readWon, unitsExact, won } from '../words';
import type { Amount } from '../words';

/** 자수를 둘째 자리까지만 주고받아 생기는 차이. */
const CLOSE = 0.02;

interface Split {
  whole: Amount;
  people: number;
}

/** 창을 열 때 채울 값. 함께 고친 자수는 고친 뒤의 것으로 채운다. 혼자 고친 자수는 사람 수를 곱해 품목 자수가 될 때만 나눈 것으로 본다. */
export function splitOf(line: DayLine): Split {
  const whole = Number(line.item_units);
  const share = Number(line.share);
  const units = Number(line.units);
  const shared = Number(line.shared_units);
  const mates = Number(line.shared_people);
  if (mates > 1 && Math.abs(shared / mates - units) < 0.01) return { whole: shared, people: mates };
  if (!(whole > 0) || !(units >= 0)) return { whole: line.units, people: 1 };
  const makesWhole = (people: number): boolean => people >= 1 && Math.abs(units * people - whole) < CLOSE;
  const byShare = share > 0 ? Math.max(1, Math.round(whole / share)) : 1;
  if (makesWhole(byShare)) return { whole, people: byShare };
  const byUnits = units > 0 ? Math.round(whole / units) : 0;
  return makesWhole(byUnits) ? { whole, people: byUnits } : { whole: units, people: 1 };
}

export class UnitsFields {
  private readonly rate: HTMLInputElement;
  private readonly units: HTMLInputElement;
  private readonly people: HTMLInputElement;
  private readonly formula = fieldHelp();
  readonly box: HTMLElement;

  constructor(line: DayLine) {
    const { whole, people } = splitOf(line);
    this.rate = numberInput(line.unit_price);
    this.units = numberInput(whole);
    this.people = numberInput(people);
    const columns = add(
      make('div', 's-ip-fld-cols'),
      field('1자 단가 (원)', this.rate),
      field('자수 (나누기 전)', this.units),
      field('나눌 사람 수', this.people),
    );
    this.box = add(make('div', 's-ip-fld s-ip-fld--pair'), columns, this.formula);
  }

  get rateText(): string {
    return this.rate.value;
  }

  /** 한 사람 몫의 자수. 서버가 받는 둘째 자리까지 센다. 칸이 틀렸으면 NaN 이다. */
  perPerson(): number {
    const units = readDecimal(this.units.value);
    const people = Number(readDecimal(this.people.value) ?? NaN);
    if (units === null || Math.floor(people) !== people || people < 1) return NaN;
    return Math.round(Number(units) / people * 100) / 100;
  }

  /** 미리 보는 금액. 칸이 틀렸으면 NaN 이다. */
  amount(): number {
    return Math.round(this.perPerson() * (readWon(this.rate.value) ?? NaN));
  }

  /** 계산 글. 끝에는 창이 지금 보여 주는 새 금액을 적는다. */
  showFormula(amount: number): void {
    const units = this.perPerson();
    const people = this.people.value.trim() || '1';
    const divided = people === '1' ? '' : ` ÷ ${people}명 = ${isFinite(units) ? `${unitsExact(units)}자` : '—'}`;
    this.formula.textContent = `${this.units.value.trim() || '0'}자${divided} × ${won(readWon(this.rate.value) || 0)}원 = `
      + (isFinite(amount) ? `${won(amount)}원` : '—');
  }
}
