/** 프리랜서를 새로 넣거나 고치는 칸. 관리자의 화면에만 있다. */

import { make, need, refill } from '../lib/dom';
import { type Rate, readRates } from './rates';
import type { Freelancer, Settings } from './server';
import { taxLabel } from './tables';

function fill(select: HTMLElement, choices: readonly (readonly [string, string])[]): void {
  refill(select, choices.map(([value, label]) => {
    const option = make('option', '', label);
    option.value = value;
    return option;
  }));
}

export interface PersonPayload {
  user_id: number;
  match_name: string;
  start_month: string;
  tax_type: string;
  active: boolean;
  version: number;
  rate?: Rate & { effective_month?: string };
}

export class PersonForm {
  readonly form: HTMLFormElement;
  /** 지금 고치는 사람. 새로 넣는 중이면 null 이다. */
  private editing: number | null = null;

  constructor(private readonly root: HTMLElement) {
    this.form = need<HTMLFormElement>(root, '[data-sf-form]');
  }

  private field<T extends HTMLInputElement | HTMLSelectElement>(name: string): T {
    return need<T>(this.form, `[name="${name}"]`);
  }

  private showMode(title: string, isNew: boolean): void {
    need(this.root, '[data-sf-form-title]').textContent = title;
    need(this.root, '[data-sf-pick-wrap]').hidden = !isNew;
    need(this.root, '[data-sf-first-rate]').hidden = !isNew;
    need(this.root, '[data-sf-cancel]').hidden = isNew;
  }

  /** 칸을 비우고 새로 넣는 모양으로 되돌린다. */
  startNew({ candidates, tax_types: taxTypes }: Settings): void {
    this.editing = null;
    this.form.reset();
    this.showMode('프리랜서 추가', true);
    const first = candidates.length ? '계정을 골라 주세요' : '추가할 수 있는 영업팀 직원이 없어요';
    fill(this.field('user_id'), [['', first],
      ...candidates.map((one) => [String(one.user_id), `${one.name} (${one.username})`] as const)]);
    fill(this.field('tax_type'), [['', '골라 주세요'], ...taxTypes.map((type) => [type, taxLabel(type)] as const)]);
  }

  startEdit(person: Freelancer, settings: Settings): void {
    this.startNew(settings);
    this.editing = person.user_id;
    this.showMode(`${person.match_name} 고치기`, false);
    this.field('match_name').value = person.match_name;
    this.field('start_month').value = person.start_month;
    this.field('tax_type').value = person.tax_type;
    this.field<HTMLInputElement>('active').checked = person.active;
  }

  /** 저장할 내용을 읽는다. 덜 적었으면 직원에게 보일 글을 돌려준다. 요율은 새로 넣을 때만 함께 보낸다. */
  read(version: number): PersonPayload | string {
    const userId = this.editing ?? parseInt(this.field('user_id').value, 10);
    if (!userId) return '계정을 골라 주세요.';
    const startMonth = this.field('start_month').value;
    const profile: PersonPayload = {
      user_id: userId,
      match_name: this.field('match_name').value,
      start_month: startMonth,
      tax_type: this.field('tax_type').value,
      active: this.field<HTMLInputElement>('active').checked,
      version,
    };
    if (this.editing !== null) return profile;
    const rates = readRates(this.form);
    if (typeof rates === 'string') return rates;
    return { ...profile, rate: { ...rates, ...(startMonth ? { effective_month: startMonth } : {}) } };
  }
}
