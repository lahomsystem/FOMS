/** 시공비 고치기 창의 칸. 새 금액과 차이는 미리 보기이고, 저장할 금액은 서버가 계산한다. */

import { add, make } from '../dom';
import { checkedIn, field, fieldHelp, numberInput, radio, textArea } from '../fields';
import type { DayLine } from '../line-types';
import type { Person } from '../types';
import { readWon, signed, unitsExact, won } from '../words';
import type { Amount } from '../words';
import { UnitsFields } from './fix-units';
import { lockedNames, mateNotes, namesOf } from './mate-notes';
import type { CoWorker, OverrideMode } from './types';

interface FixBase {
  person: Person;
  day: string;
  /** 고치기 전에 자동으로 계산한 금액. */
  auto: Amount;
  /** 지금 금액. */
  current: Amount;
  /** 이미 고쳤으면 그 기록의 번호. */
  entryId?: number | null;
  mode?: OverrideMode | null;
}
interface ItemFix extends FixBase {
  target: 'ITEM';
  line: DayLine;
}
interface DayFix extends FixBase {
  target: 'FREIGHT' | 'FILL';
  line?: undefined;
  /** 자동 계산한 과정을 적은 글. */
  autoNote?: string;
  /** 같은 집을 함께 시공해 운임도 같이 고칠 분들. */
  mates?: readonly CoWorker[];
  /** 같은 집을 함께 시공했지만 운임은 따로 계산하는 분들. */
  apart?: readonly string[];
}
/** 고칠 금액 하나. 운임과 채움은 하루에 하나라 줄이 없다. */
export type Fix = ItemFix | DayFix;

/** 함께 시공한 분의 줄도 고칠지. FIRST 는 아무도 고치지 않아 묻지 않고 함께 고치는 것이다. */
type Together = 'FIRST' | 'ALL' | 'ONE' | '';

const NEED_REASON = '고친 까닭을 한 줄 적어 주세요. 까닭이 있어야 저장할 수 있습니다.';
const BAD_UNITS = '1자 단가와 자수는 0 이상, 나눌 사람 수는 1 이상의 정수로 넣어 주세요.';
const BAD_AMOUNT = '금액을 0원 이상으로 넣어 주세요.';
const SAME_AS_AUTO = '원래 금액과 같습니다. 바꿀 금액을 넣어 주세요.';
const SAME_AS_AUTO_FIXED = '원래 금액과 같습니다. 자동 계산으로 돌리려면 [자동으로 되돌리기]를 누르세요.';

/** 자동 계산한 과정. 이미 고친 줄은 단가가 바뀌었을 수 있어 과정을 적지 않는다. */
function autoText(fix: Fix): string {
  if (fix.target !== 'ITEM') return fix.autoNote ?? '';
  const { overridden, units, unit_price } = fix.line;
  if (overridden || units == null || unit_price == null) return '';
  return `${unitsExact(units)}자 × ${won(unit_price)}원 =`;
}

function modeRadios(chosen: Fix['mode']): HTMLDivElement {
  const byAmount = chosen === 'AMOUNT';
  return add(
    make('div', 's-ip-modes'),
    radio('ip-ov-mode', 'RATE_UNITS', '단가 · 자수 바꾸기', !byAmount),
    radio('ip-ov-mode', 'AMOUNT', '금액 직접 넣기', byAmount),
  );
}

export class FixForm {
  private readonly coWorkers: readonly CoWorker[];
  /** 함께 고치는 것을 부르는 말. */
  private readonly what: '줄' | '운임';
  /** 함께 시공한 줄 가운데 이미 고쳤거나 잠긴 것이 있어, 어디까지 고칠지 물어야 한다. */
  private readonly asksTogether: boolean;
  private readonly hasAuto: boolean;
  /** 자수가 0 인 줄은 금액으로 고칠 수 없다. */
  private readonly zeroUnits: boolean;
  private readonly units: UnitsFields | null;
  private readonly modes: HTMLDivElement;
  private readonly togethers = add(
    make('div', 's-ip-modes'),
    radio('ip-ov-together', 'ALL', '같이 시공한 사람도 똑같이'),
    radio('ip-ov-together', 'ONE', '이 사람만'),
  );
  private readonly amount: HTMLInputElement;
  private readonly amountRow: HTMLDivElement;
  private readonly reasonBox = textArea('', '예) 계단이 좁아 2시간 더 걸림 — 기사님과 통화 확인');
  private readonly blockedNote = fieldHelp('', true);
  private readonly newAmount = make('span', 's-ip-amtbox-a', '—');
  private readonly difference = make('b', '', '—');

  constructor(private readonly fix: Fix) {
    const { line, auto, current, entryId, mode } = fix;
    this.coWorkers = (fix.target === 'ITEM' ? fix.line.co_workers : fix.mates) ?? [];
    this.what = fix.target === 'ITEM' ? '줄' : '운임';
    this.asksTogether = this.coWorkers.length > 0 && (!!entryId || this.coWorkers.some((worker) => !!worker.override_entry_id || !!worker.locked));
    this.hasAuto = auto !== null && auto !== undefined && auto !== '';
    this.zeroUnits = !!line && Number(line.units) === 0;
    this.units = line ? new UnitsFields(line) : null;
    this.modes = modeRadios(mode);
    this.amount = numberInput(current);
    this.amountRow = field('금액 (원)', this.amount);
  }

  draw(body: HTMLElement): void {
    const reasonRow = add(field('고친 까닭 (꼭 적어야 저장됩니다)', this.reasonBox), this.blockedNote);
    add(body, this.autoBox(), ...this.itemRows(), this.togetherRow(), ...this.mateRows(), this.amountRow, reasonRow, ...this.resultRows());
  }

  private get autoWon(): string {
    return this.hasAuto ? `${won(this.fix.auto)}원` : '없음';
  }

  private autoBox(): HTMLElement {
    return add(
      make('div', 's-ip-autobox'),
      make('b', '', '자동 계산'),
      make('span', 's-ip-autobox-t', autoText(this.fix)),
      make('span', 's-ip-autobox-a', this.autoWon),
    );
  }

  private itemRows(): HTMLElement[] {
    if (!this.units) return [];
    const how = this.zeroUnits
      ? make('p', 's-ip-hint', '자수가 0이라 금액으로 바로 고칠 수 없습니다. 1자 단가와 자수를 적어 주세요.')
      : field('고치는 방법', this.modes);
    return [how, this.units.box];
  }

  private togetherRow(): HTMLElement | null {
    if (!this.coWorkers.length) return null;
    const names = namesOf(this.coWorkers);
    if (this.asksTogether) return field(`같이 시공한 ${names} 님 ${this.what}`, this.togethers);
    return make('p', 's-ip-hint', `같이 시공한 ${names} 님 ${this.what}도 똑같이 바뀝니다.`);
  }

  private mateRows(): HTMLElement[] {
    if (this.fix.target !== 'FREIGHT') return [];
    const { person: { worker }, apart = [], entryId } = this.fix;
    return mateNotes({ worker, mates: this.coWorkers, apart, fixed: !!entryId }).map((text) => make('p', 's-ip-hint', text));
  }

  private resultRows(): HTMLElement[] {
    return [
      add(make('div', 's-ip-amtbox'), make('span', 's-ip-amtbox-l', '새 금액'), this.newAmount),
      add(make('div', 's-ip-difrow'), '원래 금액 ', make('b', '', this.autoWon), ' · 차이 ', this.difference),
      add(
        make('div', 's-ip-logbox'),
        this.fix.entryId ? make('p', '', '이미 고친 줄입니다. 새로 저장하면 앞에 고친 것을 바꿉니다.') : null,
        make('p', '', '고친 금액은 이 줄에 \'직접 고침\'으로 남고, 원래 금액도 같이 보입니다.'),
      ),
    ];
  }

  get reason(): string {
    return this.reasonBox.value.trim();
  }

  together(): Together {
    if (!this.coWorkers.length) return '';
    return this.asksTogether ? checkedIn(this.togethers) as Together : 'FIRST';
  }

  mode(): OverrideMode {
    if (!this.units) return 'AMOUNT';
    return !this.zeroUnits && checkedIn(this.modes) === 'AMOUNT' ? 'AMOUNT' : 'RATE_UNITS';
  }

  /** 미리 보기를 고치고, 저장을 막을 까닭을 준다. 막을 것이 없으면 빈 글이다. */
  refresh(): string {
    const byUnits = this.mode() === 'RATE_UNITS';
    const amount = byUnits && this.units ? this.units.amount() : readWon(this.amount.value) ?? NaN;
    const known = isFinite(amount);
    if (this.units) this.units.box.hidden = !byUnits;
    this.amountRow.hidden = byUnits;
    this.units?.showFormula(amount);
    this.newAmount.textContent = known ? `${won(amount)}원` : '—';
    this.difference.textContent = known && this.hasAuto ? `${signed(amount - Number(this.fix.auto))}원` : '—';
    const blocked = this.blockedBy(amount);
    this.blockedNote.textContent = blocked;
    return blocked;
  }

  private blockedBy(amount: number): string {
    const byAmount = this.mode() === 'AMOUNT';
    if (this.asksTogether && !this.together()) return `같이 시공한 분 ${this.what}도 똑같이 넣을지, 이 사람만 고칠지 먼저 골라 주세요.`;
    const locked = lockedNames(this.coWorkers);
    if (locked && this.together() === 'ALL') return `${locked} 님 줄이 잠겨 있어 같이 고칠 수 없습니다. [확인 풀기]를 먼저 누르거나 '이 사람만'을 골라 주세요.`;
    if (!this.reason) return NEED_REASON;
    if (!isFinite(amount)) return byAmount ? BAD_AMOUNT : BAD_UNITS;
    if (!byAmount || !this.hasAuto || amount !== Number(this.fix.auto)) return '';
    return this.fix.entryId ? SAME_AS_AUTO_FIXED : SAME_AS_AUTO;
  }

  /** 서버에 보낼 금액. 창이 틀린 칸을 막은 뒤에만 부른다. */
  amountValues(): object {
    if (this.mode() === 'RATE_UNITS' && this.units) {
      return { override_units: this.units.perPerson(), override_rate: readWon(this.units.rateText) };
    }
    return { amount: readWon(this.amount.value) };
  }
}
