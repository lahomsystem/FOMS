/** 공지를 받는 쪽 고르기. 본사와 협력사를 함께 고를 수 있다. */
import { el, need } from './parts';

export interface Picked {
  staff_all: boolean;
  staff_teams: string[];
  partner_all: boolean;
  partner_org_ids: number[];
}

/** 고른 쪽. 미리보기의 색과 머리글이 이것을 따른다. */
export type Side = 'staff' | 'partner' | 'both' | 'none';

type Numbers = Record<string, unknown>;

interface Counts {
  staff_all?: unknown;
  by_team?: Numbers | null;
  partner_all?: unknown;
  by_org?: Numbers | null;
}

export interface Options {
  teams?: { code: string; label?: string }[] | null;
  partners?: { id: number; name?: string }[] | null;
  counts?: Counts | null;
}

/** 한쪽에서 고른 것. 전체를 고르면 하나씩 고른 것은 비운다. */
interface Choice {
  all: boolean;
  /** 고른 부서나 협력사의 이름표가 열쇠다. */
  some: Record<string, true>;
}

function drawChip(side: 'staff' | 'partner', kind: 'team' | 'org', value: unknown, label: string): HTMLButtonElement {
  const button = el('button', `foms-notice-chip foms-notice-chip--${side}`, label);
  button.type = 'button';
  button.setAttribute('data-audience-chip', kind);
  button.setAttribute('data-value', String(value));
  button.setAttribute('aria-pressed', 'false');
  return button;
}

function countOf(choice: Choice, all: unknown, each: Numbers | null | undefined): number {
  if (choice.all) return Number(all) || 0;
  return Object.keys(choice.some).reduce((total, key) => total + (Number(each?.[key]) || 0), 0);
}

const isEmpty = (choice: Choice): boolean => !choice.all && !Object.keys(choice.some).length;

export class Audience {
  private readonly staff: Choice = { all: false, some: {} };
  private readonly partner: Choice = { all: false, some: {} };
  private readonly countBox: HTMLElement;
  private counts: Counts = {};

  constructor(private readonly root: HTMLElement) {
    this.countBox = need(root, '[data-audience-count]');
  }

  /** 저장된 공지가 고른 쪽으로 맞춘다. */
  fill(picked: Partial<Picked>): void {
    this.staff.all = Boolean(picked.staff_all);
    this.partner.all = Boolean(picked.partner_all);
    (picked.staff_teams || []).forEach((code) => { this.staff.some[String(code)] = true; });
    (picked.partner_org_ids || []).forEach((id) => { this.partner.some[String(id)] = true; });
  }

  /** 서버가 준 부서와 협력사를 단추로 더한다. */
  addOptions({ teams, partners, counts }: Options): void {
    const staffBox = need(this.root, '[data-audience-chips="staff"]');
    const partnerBox = need(this.root, '[data-audience-chips="partner"]');
    (teams || []).forEach((team) => staffBox.appendChild(drawChip('staff', 'team', team.code, team.label || team.code)));
    (partners || []).forEach((org) => partnerBox.appendChild(drawChip('partner', 'org', org.id, org.name || `협력사 ${org.id}`)));
    if (!partners?.length) partnerBox.appendChild(el('span', 'foms-notice-help', '등록된 협력사가 없어요.'));
    if (counts) this.counts = counts;
  }

  toggle(chip: Element): void {
    const { choice, value } = this.read(chip);
    if (value === null) {
      choice.all = !choice.all;
      if (choice.all) choice.some = {};
      return;
    }
    choice.all = false;
    if (choice.some[value]) delete choice.some[value];
    else choice.some[value] = true;
  }

  /** 단추의 눌린 표시와 받는 사람 수를 고른 것에 맞춘다. */
  draw(): void {
    this.root.querySelectorAll('[data-audience-chip]').forEach((chip) => {
      const { choice, value } = this.read(chip);
      const isPressed = value === null ? choice.all : Boolean(choice.some[value]);
      chip.setAttribute('aria-pressed', String(isPressed));
    });
    this.countBox.textContent = this.countText();
  }

  side(): Side {
    if (isEmpty(this.staff)) return isEmpty(this.partner) ? 'none' : 'partner';
    return isEmpty(this.partner) ? 'staff' : 'both';
  }

  picked(): Picked {
    return {
      staff_all: this.staff.all,
      staff_teams: Object.keys(this.staff.some),
      partner_all: this.partner.all,
      partner_org_ids: Object.keys(this.partner.some).map(Number),
    };
  }

  /** 단추가 어느 쪽의 무엇인지. '전체' 단추면 `value` 가 null 이다. */
  private read(chip: Element): { choice: Choice; value: string | null } {
    const kind = chip.getAttribute('data-audience-chip');
    const choice = kind === 'staff-all' || kind === 'team' ? this.staff : this.partner;
    return { choice, value: chip.getAttribute('data-value') };
  }

  private countText(): string {
    if (this.side() === 'none') return '받는 쪽을 골라 주세요.';
    const staff = countOf(this.staff, this.counts.staff_all, this.counts.by_team);
    const partner = countOf(this.partner, this.counts.partner_all, this.counts.by_org);
    return `받는 사람 ${staff + partner}명 · 본사 ${staff}명 · 협력사 ${partner}명`;
  }
}
