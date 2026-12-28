/** 공지 확인 현황. 받는 쪽마다 누가 확인했는지 보인다. */
import { ask, el, need, shortTime, showMessage } from './parts';

type Side = 'staff' | 'partner';

interface Person {
  user_id?: number;
  name?: string;
  org_name?: string;
  team_label?: string;
  acked_at?: string | null;
  read_at?: string | null;
}

interface Part {
  total?: number;
  acked?: number;
  people?: Person[];
}

interface Status extends Partial<Record<Side, Part | null>> {
  total?: number;
  acked?: number;
}

const SIDES: readonly Side[] = ['staff', 'partner'];

function num(value: unknown): number {
  const n = Number(value);
  return Number.isFinite(n) ? n : 0;
}

/** 확인했는지, 읽기만 했는지, 아직 안 봤는지. */
function stateOf(person: Person): { key: string; text: string } {
  if (person.acked_at) return { key: 'acked', text: `확인 ${shortTime(person.acked_at)}` };
  if (person.read_at) return { key: 'read', text: `읽기만 ${shortTime(person.read_at)}` };
  return { key: 'pending', text: '아직 안 봄' };
}

function drawPerson(person: Person, side: Side): HTMLElement {
  const row = el('li', 'foms-notice-person');
  const who = el('div', 'foms-notice-person__who');
  who.appendChild(el('span', 'foms-notice-person__name', person.name || `사용자 ${person.user_id}`));
  const group = side === 'partner' ? person.org_name : person.team_label;
  if (group) who.appendChild(el('span', `foms-notice-tag foms-notice-tag--${side}`, group));
  row.appendChild(who);
  const state = stateOf(person);
  row.appendChild(el('span', `foms-notice-person__state foms-notice-person__state--${state.key}`, state.text));
  return row;
}

/** 보일 사람이 없을 때의 글. */
function emptyText(side: Side, people: readonly Person[]): string {
  if (people.length) return '모두 확인했어요.';
  return side === 'staff' ? '본사 받는 사람이 없어요.' : '협력사 받는 사람이 없어요.';
}

class StatusScreen {
  private readonly people: HTMLElement;
  private readonly onlyPending: HTMLInputElement | null;
  private readonly refresh: HTMLButtonElement | null;
  private tab: Side = 'staff';
  private status: Status | null = null;

  constructor(private readonly root: HTMLElement) {
    this.people = need(root, '[data-status-people]');
    this.onlyPending = root.querySelector('[data-status-only-pending]');
    this.refresh = root.querySelector('[data-status-refresh]');
  }

  start(): void {
    this.root.addEventListener('click', (event) => {
      const tab = (event.target as Element).closest('[data-status-tab]');
      if (tab) this.selectTab(tab.getAttribute('data-status-tab') as Side);
    });
    this.onlyPending?.addEventListener('change', () => this.drawPeople());
    this.refresh?.addEventListener('click', () => void this.load());
    void this.load();
  }

  private write(selector: string, text: string): void {
    need(this.root, selector).textContent = text;
  }

  private hideMessage(): void {
    const box = this.root.querySelector('[data-notice-message]');
    if (box) box.className = 'alert d-none foms-notice-admin__message';
  }

  private drawSummary(status: Status): void {
    const total = num(status.total);
    const acked = num(status.acked);
    const percent = `${total ? Math.round((acked / total) * 100) : 0}%`;
    this.write('[data-status-summary]', `받는 사람 ${total}명 중 ${acked}명 확인 · ${total - acked}명 아직`);
    this.write('[data-status-pct]', percent);
    const bar = need<HTMLProgressElement>(this.root, '[data-status-progress]');
    bar.max = total || 1;
    bar.value = acked;
    bar.textContent = percent;
    SIDES.forEach((side) => {
      const part = status[side];
      this.write(`[data-status-tab-count="${side}"]`, `${num(part?.acked)} / ${num(part?.total)}`);
    });
  }

  private drawPeople(): void {
    this.people.textContent = '';
    if (!this.status) return;
    const listed = this.status[this.tab]?.people;
    const people = Array.isArray(listed) ? listed : [];
    const shown = this.onlyPending?.checked ? people.filter((person) => !person.acked_at) : people;
    if (!shown.length) this.people.appendChild(el('li', 'foms-notice-empty', emptyText(this.tab, people)));
    shown.forEach((person) => this.people.appendChild(drawPerson(person, this.tab)));
  }

  private selectTab(side: Side): void {
    this.tab = side;
    this.root.querySelectorAll('[data-status-tab]').forEach((tab) => {
      tab.setAttribute('aria-selected', String(tab.getAttribute('data-status-tab') === side));
    });
    this.drawPeople();
  }

  /** 현황을 받아 온다. 본사에 받는 사람이 없고 협력사에만 있으면 협력사 탭을 연다. */
  private async load(): Promise<void> {
    if (this.refresh) this.refresh.disabled = true;
    const answer = await ask(this.root.getAttribute('data-status-url') ?? '', 'GET', '불러오지 못했습니다');
    if (this.refresh) this.refresh.disabled = false;
    if (!answer.ok) {
      this.write('[data-status-summary]', '확인 현황을 불러오지 못했어요.');
      showMessage(this.root, 'danger', answer.error);
      return;
    }
    this.hideMessage();
    const status = (answer.data || {}) as Status;
    this.status = status;
    this.drawSummary(status);
    const onlyPartners = !num(status.staff?.total) && num(status.partner?.total) > 0;
    this.selectTab(this.tab === 'staff' && onlyPartners ? 'partner' : this.tab);
  }
}

export function startStatus(root: HTMLElement): void {
  new StatusScreen(root).start();
}
